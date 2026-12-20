import argparse
import json
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import ollama
import faiss
import fitz  # PyMuPDF
import numpy as np
from sentence_transformers import SentenceTransformer

try:
    from config import MODEL_NAME, SERVER_HOST, SERVER_PORT
except ImportError:
    MODEL_NAME = "qwen2.5-coder:7b"
    SERVER_HOST = "127.0.0.1"
    SERVER_PORT = 8765

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DOC_PATH = DATA_DIR / "docs" / "attack2.pdf"
DEFAULT_INDEX_PATH = DATA_DIR / "vectorestore" / "index.faiss"
DEFAULT_CHUNKS_PATH = DATA_DIR / "metadata" / "chunks.json"
QUESTION_FILE = DATA_DIR / "question.txt"
RESPONSE_FILE = DATA_DIR / "response.txt"
MODEL_FILE = DATA_DIR / "model.txt"


class RAG:
    def __init__(self):
        self.docs_path = DEFAULT_DOC_PATH
        self.model_name = self._load_model_name()
        self.embedding_model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)
        self.index = None
        self.chunks = []
        self._lock = threading.Lock()
        self._load_existing()

    def _load_model_name(self):
        if MODEL_FILE.exists():
            saved = MODEL_FILE.read_text(encoding="utf-8").strip()
            if saved:
                return saved
        return MODEL_NAME

    def set_model(self, model_name: str):
        name = model_name.strip()
        if not name:
            return
        with self._lock:
            self.model_name = name
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            MODEL_FILE.write_text(name, encoding="utf-8")

    def _load_existing(self):
        if DEFAULT_INDEX_PATH.exists() and DEFAULT_CHUNKS_PATH.exists():
            try:
                self.index = self.load_index()
                self.chunks = self.load_chunks()
            except Exception:
                self.index = None
                self.chunks = []

    def extract_pdf(self, pdf_path):
        doc = fitz.open(pdf_path)

        pages= []

        for page_num,page in enumerate(doc):
            pages.append({
                "page":page_num +1,
                "text": page.get_text()
                
            })
        doc.close()

        return pages

    def chunk_text(self, pages, chunk_size=1000, overlap=200, source_name=None, start_id=0):

        chunks = []

        chunk_id = start_id
        src = source_name or self.docs_path.name

        for page in pages:

            text = page["text"]

            start = 0

            while start < len(text):

                end = start + chunk_size

                chunks.append({

                    "id": chunk_id,

                    "page": page["page"],

                    "source": src,

                    "text": text[start:end]

                })

                chunk_id += 1

                start += chunk_size - overlap

        return chunks
    
    def create_embeddings(self, chunks):

        texts = [chunk["text"] for chunk in chunks]

        embeddings = self.embedding_model.encode(
            texts,
            convert_to_numpy=True
        )

        return embeddings
    
    def build_index(self, embeddings):

        dimension = embeddings.shape[1]

        index = faiss.IndexFlatL2(dimension)

        index.add(np.array(embeddings, dtype=np.float32))

        return index

    def retrieve_top_k(self, question, index, chunks, k=3):
        if not chunks or index is None or index.ntotal == 0:
            return []

        top_k = min(k, len(chunks), index.ntotal)

        question_embedding = self.embedding_model.encode(
            [question],
            convert_to_numpy=True
        )

        distances, indices = index.search(
            np.array(question_embedding, dtype=np.float32),
            top_k
        )

        results = []

        for idx, dist in zip(indices[0], distances[0]):
            if idx < 0 or idx >= len(chunks):
                continue

            chunk = chunks[idx].copy()

            chunk["distance"] = float(dist)

            results.append(chunk)

        return results

    def save_index(self,index,path=str(DEFAULT_INDEX_PATH)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index,path)
        
        
    def load_index(self,path=str(DEFAULT_INDEX_PATH)):
        return faiss.read_index(path)

    def save_chunks(self,chunks,path=str(DEFAULT_CHUNKS_PATH)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path,"w",encoding="utf-8") as f:
            
            json.dump(chunks,f,indent=4)
        
        
    def load_chunks(self,path=str(DEFAULT_CHUNKS_PATH)):
        with open(path,"r",encoding="utf-8") as f:
            return json.load(f)



    def add_pdf(self, pdf_path):
        pdf = Path(pdf_path)
        pages = self.extract_pdf(str(pdf))

        with self._lock:
            new_chunks = self.chunk_text(
                pages,
                source_name=pdf.name,
                start_id=len(self.chunks)
            )
            if not new_chunks:
                return 0

            embeddings = self.create_embeddings(new_chunks)
            vectors = np.array(embeddings, dtype=np.float32)

            if self.index is None:
                self.index = self.build_index(embeddings)
            else:
                self.index.add(vectors)

            self.chunks.extend(new_chunks)
            self.save_index(self.index)
            self.save_chunks(self.chunks)
            return len(new_chunks)

    def add_folder(self, folder_path):
        folder = Path(folder_path)
        pdf_files = sorted(folder.rglob("*.pdf"))
        total_files = 0
        total_chunks = 0

        for pdf in pdf_files:
            added = self.add_pdf(pdf)
            if added > 0:
                total_files += 1
                total_chunks += added

        return total_files, total_chunks

    def clear_database(self):
        with self._lock:
            self.index = None
            self.chunks = []
            for path in (DEFAULT_INDEX_PATH, DEFAULT_CHUNKS_PATH, QUESTION_FILE, RESPONSE_FILE):
                path.unlink(missing_ok=True)

    def build_database(self):
        
        print(".....creating database......")
        with self._lock:
            text=self.extract_pdf(self.docs_path)
            
            chunks=self.chunk_text(text)
            
            embeddings = self.create_embeddings(chunks)
            
            index= self.build_index(embeddings)
            
            self.index = index
            self.chunks = chunks
            self.save_index(index)
            
            self.save_chunks(chunks)
        
        print(" ;) database sucessfully created")
     
    def ask(self,question,k=3):
        with self._lock:
            index = self.index if self.index is not None else (self.load_index() if DEFAULT_INDEX_PATH.exists() else None)
            chunks = self.chunks if self.chunks else (self.load_chunks() if DEFAULT_CHUNKS_PATH.exists() else [])
            if index is None or not chunks:
                raise ValueError("No documents indexed. Add a PDF or folder first.")
            return self.retrieve_top_k(
                question,
                index,
                chunks,
                k
            )   
        
        
        
    def build_prompt(self, question, retrieved_chunks):

        context = "\n\n".join(
            chunk["text"] for chunk in retrieved_chunks
        )

        prompt = f"""
    You are a helpful AI assistant.

    Answer ONLY using the provided context.

    If the answer is not contained in the context,
    say "I couldn't find that information."

    ======================
    Context
    ======================

    {context}


    ======================
    Question
    ======================

    {question}

    ======================
    Answer
    ======================
    """

        return prompt
    
    def generate_answer(self,question):
        ensure_ollama_running()
        retrieved = self.ask(question)
        
        prompt= self.build_prompt(
            question,
            retrieved
        )
        print(prompt)
        response=ollama.chat(
            model=self.model_name,
            messages= [ 
                      {
                          "role":"user",
                          "content":prompt
                      }]
        )
        
        return response["message"]["content"]

def notify_rainmeter(rainmeter_exe: str | None, config_name: str | None):
    if rainmeter_exe and config_name:
        subprocess.Popen(
            [rainmeter_exe, "!CommandMeasure", "MeasureToggle", "Refresh()", config_name]
        )


def write_response(text: str):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESPONSE_FILE.write_text(text, encoding="utf-8")


def http_post(endpoint: str, payload: dict | None = None, timeout: float = 120.0) -> dict:
    url = f"http://{SERVER_HOST}:{SERVER_PORT}{endpoint}"
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ensure_ollama_running(timeout: float = 5.0) -> bool:
    try:
        ollama.list()
        return True
    except Exception:
        pass

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
    except FileNotFoundError:
        return False

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            ollama.list()
            return True
        except Exception:
            time.sleep(0.3)
    return False


def run_server(rainmeter_exe: str | None, config_name: str | None):
    ensure_ollama_running()
    rag = RAG()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send_json(self, code: int, body: dict):
            raw = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path == "/health":
                self._send_json(200, {"status": "ok"})
            else:
                self._send_json(404, {"error": "Not found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception:
                data = {}

            try:
                if self.path == "/ask":
                    question = (data.get("question") or "").strip()
                    if not question:
                        self._send_json(400, {"error": "Empty question."})
                        return
                    answer = rag.generate_answer(question)
                    self._send_json(200, {"answer": answer})
                elif self.path == "/add_pdf":
                    pdf_path = data.get("path", "")
                    added = rag.add_pdf(pdf_path)
                    name = Path(pdf_path).name
                    msg = f"Indexed {name} ({added} chunks)." if added else f"No text found in {name}."
                    self._send_json(200, {"chunks": added, "message": msg})
                elif self.path == "/add_folder":
                    folder_path = data.get("path", "")
                    files, chunks = rag.add_folder(folder_path)
                    msg = f"Indexed {files} PDF(s) ({chunks} chunks)." if files else "No PDFs with text found in folder."
                    self._send_json(200, {"files": files, "chunks": chunks, "message": msg})
                elif self.path == "/clear":
                    rag.clear_database()
                    self._send_json(200, {"message": "Database cleared."})
                elif self.path == "/set_model":
                    model_name = (data.get("model") or "").strip()
                    if not model_name:
                        self._send_json(400, {"error": "Empty model name."})
                        return
                    rag.set_model(model_name)
                    self._send_json(200, {"model": rag.model_name, "message": f"Model set to {rag.model_name}."})
                elif self.path == "/shutdown":
                    self._send_json(200, {"message": "Stopped."})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                else:
                    self._send_json(404, {"error": "Not found"})
            except Exception as e:
                self._send_json(500, {"error": str(e)})

    try:
        server = ThreadingHTTPServer((SERVER_HOST, SERVER_PORT), Handler)
    except OSError:
        # Server already running
        return

    write_response("Ready.")
    notify_rainmeter(rainmeter_exe, config_name)
    server.serve_forever()
    server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--shutdown", action="store_true")
    parser.add_argument("--ask", action="store_true")
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--add-pdf", dest="add_pdf", default=None)
    parser.add_argument("--add-folder", dest="add_folder", default=None)
    parser.add_argument("--set-model", dest="set_model", default=None)
    parser.add_argument("--clear", action="store_true")
    parser.add_argument("--rainmeter", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    if args.serve:
        run_server(args.rainmeter, args.config)
    elif args.shutdown:
        try:
            http_post("/shutdown", timeout=2.0)
        except Exception:
            pass
    elif args.ask:
        if not QUESTION_FILE.exists() or not QUESTION_FILE.read_text(encoding="utf-8").strip():
            write_response("Please enter a question first.")
        else:
            question = QUESTION_FILE.read_text(encoding="utf-8").strip()
            try:
                res = http_post("/ask", {"question": question})
                answer = res.get("answer") or res.get("error", "Unknown error.")
            except urllib.error.URLError:
                try:
                    answer = RAG().generate_answer(question)
                except Exception as e:
                    answer = f"Error: {e}"
            except Exception as e:
                answer = f"Error: {e}"
            write_response(answer)
        notify_rainmeter(args.rainmeter, args.config)
    elif args.add_pdf:
        try:
            res = http_post("/add_pdf", {"path": args.add_pdf}, timeout=300.0)
            msg = res.get("message") or res.get("error", "Done.")
        except urllib.error.URLError:
            try:
                added = RAG().add_pdf(args.add_pdf)
                name = Path(args.add_pdf).name
                msg = f"Indexed {name} ({added} chunks)." if added else f"No text found in {name}."
            except Exception as e:
                msg = f"Error: {e}"
        except Exception as e:
            msg = f"Error: {e}"
        write_response(msg)
        notify_rainmeter(args.rainmeter, args.config)
    elif args.add_folder:
        try:
            res = http_post("/add_folder", {"path": args.add_folder}, timeout=600.0)
            msg = res.get("message") or res.get("error", "Done.")
        except urllib.error.URLError:
            try:
                files, chunks = RAG().add_folder(args.add_folder)
                msg = f"Indexed {files} PDF(s) ({chunks} chunks)." if files else "No PDFs with text found in folder."
            except Exception as e:
                msg = f"Error: {e}"
        except Exception as e:
            msg = f"Error: {e}"
        write_response(msg)
        notify_rainmeter(args.rainmeter, args.config)
    elif args.set_model:
        try:
            res = http_post("/set_model", {"model": args.set_model}, timeout=5.0)
            msg = res.get("message") or res.get("error", f"Model set to {args.set_model}.")
        except urllib.error.URLError:
            RAG().set_model(args.set_model)
            msg = f"Model set to {args.set_model}."
        except Exception as e:
            msg = f"Error: {e}"
        write_response(msg)
        notify_rainmeter(args.rainmeter, args.config)
    elif args.clear:
        try:
            http_post("/clear", timeout=5.0)
        except urllib.error.URLError:
            RAG().clear_database()
        except Exception:
            RAG().clear_database()
        notify_rainmeter(args.rainmeter, args.config)
    elif args.build:
        rag = RAG()
        try:
            rag.build_database()
            msg = f"Indexed {rag.docs_path.name} successfully."
        except Exception as e:
            msg = f"Build error: {e}"
        write_response(msg)
        notify_rainmeter(args.rainmeter, args.config)
    else:
        RAG().build_database()
    


# if __name__ == "__main__":

#     rag = RAG()

#     question = input("Question: ")

#     answer = rag.generate_answer(question)
#     retrieved = rag.ask(question)

#     for i, chunk in enumerate(retrieved):

#         print("=" * 50)
#         print(f"Chunk {i+1}")
#         print("=" * 50)
#         print(chunk["text"][:300])
        
    
#     print("\n")
#     print("=" * 70)
#     print(answer)