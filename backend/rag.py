import json
from pathlib import Path
import ollama
import faiss
import fitz  # PyMuPDF
import numpy as np
from sentence_transformers import SentenceTransformer


class RAG:
    def __init__(self):
        self.docs_path = Path(r"C:\Users\sangeen\Documents\Rainmeter\Skins\RainmeterAI\backend\data\docs\attack2.pdf")
        self.embedding_model = SentenceTransformer(
    "sentence-transformers/all-MiniLM-L6-v2"
)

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

    def chunk_text(self, pages, chunk_size=1000, overlap=200):

        chunks = []

        chunk_id = 0

        for page in pages:

            text = page["text"]

            start = 0

            while start < len(text):

                end = start + chunk_size

                chunks.append({

                    "id": chunk_id,

                    "page": page["page"],

                    "source": self.docs_path.name,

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

        question_embedding = self.embedding_model.encode(
            [question],
            convert_to_numpy=True
        )

        distances, indices = index.search(
            np.array(question_embedding, dtype=np.float32),
            k
        )

        results = []

        for idx, dist in zip(indices[0], distances[0]):

            chunk = chunks[idx].copy()

            chunk["distance"] = float(dist)

            results.append(chunk)

        return results

    def save_index(self,index,path=r"C:\Users\sangeen\Documents\Rainmeter\Skins\RainmeterAI\backend\data\vectorestore\index.faiss"):
        faiss.write_index(index,path)
        
        
    def load_index(self,path=r"C:\Users\sangeen\Documents\Rainmeter\Skins\RainmeterAI\backend\data\vectorestore\index.faiss"):
        return faiss.read_index(path)

    def save_chunks(self,chunks,path=r"C:\Users\sangeen\Documents\Rainmeter\Skins\RainmeterAI\backend\data\metadata\chunks.json"):
        
        with open(path,"w",encoding="utf-8") as f:
            
            json.dump(chunks,f,indent=4)
        
        
    def load_chunks(self,path=r"C:\Users\sangeen\Documents\Rainmeter\Skins\RainmeterAI\backend\data\metadata\chunks.json"):
        with open(path,"r",encoding="utf-8") as f:
            return json.load(f)



    def build_database(self):
        
        print(".....creating database......")
        text=self.extract_pdf(self.docs_path)
        
        chunks=self.chunk_text(text)
        
        embeddings = self.create_embeddings(chunks)
        
        index= self.build_index(embeddings)
        
        self.save_index(index)
        
        self.save_chunks(chunks)
        
        print(" ;) database sucessfully created")
     
    def ask(self,question,k=3):
        index = self.load_index()
        
        chunks=self.load_chunks()
        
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
        retrieved = self.ask(question)
        
        prompt= self.build_prompt(
            question,
            retrieved
        )
        print(prompt)
        response=ollama.chat(
            model="qwen2.5-coder:7b",
            messages= [ 
                      {
                          "role":"user",
                          "content":prompt
                      }]
        )
        
        return response["message"]["content"]

if __name__ == "__main__":
    rag =RAG()
    rag.build_database()
    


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