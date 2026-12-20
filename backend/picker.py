import argparse
import json
import subprocess
import sys
import time
import tkinter as tk
import urllib.error
import urllib.request
from pathlib import Path
from tkinter import filedialog

import ollama

try:
    from config import MODEL_NAME, SERVER_HOST, SERVER_PORT
except ImportError:
    MODEL_NAME = "qwen2.5-coder:7b"
    SERVER_HOST = "127.0.0.1"
    SERVER_PORT = 8765

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESPONSE_FILE = DATA_DIR / "response.txt"
MODEL_FILE = DATA_DIR / "model.txt"
RAG_SCRIPT = BASE_DIR / "rag.py"


def notify_rainmeter(rainmeter_exe: str | None, config_name: str | None):
    if rainmeter_exe and config_name:
        subprocess.Popen(
            [rainmeter_exe, "!CommandMeasure", "MeasureToggle", "Refresh()", config_name]
        )


def write_response(text: str):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESPONSE_FILE.write_text(text, encoding="utf-8")


def get_current_model() -> str:
    if MODEL_FILE.exists():
        saved = MODEL_FILE.read_text(encoding="utf-8").strip()
        if saved:
            return saved
    return MODEL_NAME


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


def get_ollama_models() -> tuple[list[str], str | None]:
    if not ensure_ollama_running():
        return [], "Could not start Ollama."
    try:
        res = ollama.list()
        raw_models = getattr(res, "models", None)
        if raw_models is None and isinstance(res, dict):
            raw_models = res.get("models", [])
        names = []
        for m in raw_models or []:
            name = getattr(m, "model", None)
            if name is None and isinstance(m, dict):
                name = m.get("model") or m.get("name")
            if name:
                names.append(str(name))
        return names, None
    except Exception as e:
        return [], str(e)


def select_model(model_name: str, rainmeter_exe: str | None, config_name: str | None):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_FILE.write_text(model_name, encoding="utf-8")

    try:
        url = f"http://{SERVER_HOST}:{SERVER_PORT}/set_model"
        data = json.dumps({"model": model_name}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=2.0):
            pass
    except urllib.error.URLError:
        pass
    except Exception:
        pass

    write_response(f"Model: {model_name}")
    notify_rainmeter(rainmeter_exe, config_name)


def show_model_menu(root: tk.Tk, rainmeter_exe: str | None, config_name: str | None):
    models, err = get_ollama_models()
    current = get_current_model()

    menu = tk.Menu(
        root,
        tearoff=0,
        bg="#2d2d2d",
        fg="#ffffff",
        activebackground="#be005a",
        activeforeground="#ffffff",
        bd=1,
        relief="solid",
        font=("Segoe UI", 10),
    )

    if err:
        menu.add_command(label="Ollama is not running", state="disabled")
    elif not models:
        menu.add_command(label="No Ollama models found", state="disabled")
    else:
        for name in models:
            prefix = "* " if name == current else "  "
            menu.add_command(
                label=f"{prefix}{name}",
                command=lambda m=name: select_model(m, rainmeter_exe, config_name),
            )

    x, y = root.winfo_pointerxy()
    root.update_idletasks()
    try:
        menu.tk_popup(x, y)
    finally:
        menu.grab_release()
        root.after(50, root.destroy)
        root.mainloop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["pdf", "folder", "model"], required=True)
    parser.add_argument("--rainmeter", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    if args.mode == "model":
        show_model_menu(root, args.rainmeter, args.config)
        sys.exit(0)

    if args.mode == "pdf":
        selected = filedialog.askopenfilename(
            title="Select PDF Document",
            initialdir=str(DATA_DIR / "docs"),
            filetypes=[("PDF Files", "*.pdf")]
        )
        flag = "--add-pdf"
    else:
        selected = filedialog.askdirectory(
            title="Select Folder with PDFs",
            initialdir=str(DATA_DIR / "docs")
        )
        flag = "--add-folder"

    root.destroy()

    if not selected:
        write_response("Cancelled.")
        notify_rainmeter(args.rainmeter, args.config)
        sys.exit(0)

    write_response(f"Indexing {Path(selected).name}...")
    notify_rainmeter(args.rainmeter, args.config)

    cmd = [sys.executable, str(RAG_SCRIPT), flag, selected]
    if args.rainmeter and args.config:
        cmd.extend(["--rainmeter", args.rainmeter, "--config", args.config])

    subprocess.run(cmd)
