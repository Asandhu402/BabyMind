"""A lightweight GUI for comparing up to five locally hosted language models."""
from __future__ import annotations

import json
import queue
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import END, BOTH, LEFT, RIGHT, X, Y, filedialog, messagebox, ttk
import tkinter as tk

MAX_MODELS = 5
DEFAULT_PORTS = (39741, 39742, 39743, 39744, 39745)


@dataclass
class ModelSlot:
    name: str
    base_url: str
    model_id: str = "local-model"
    process: subprocess.Popen | None = field(default=None, repr=False)
    source: str = "endpoint"

    @property
    def chat_url(self) -> str:
        return self.base_url.rstrip("/") + "/v1/chat/completions"


def launch_gguf(model_path: str, server_binary: str, port: int, context: int = 2048) -> subprocess.Popen:
    model = Path(model_path).expanduser()
    if not model.is_file():
        raise FileNotFoundError(f"Model file not found: {model}")
    binary = shutil.which(server_binary) if not Path(server_binary).is_file() else server_binary
    if not binary:
        raise FileNotFoundError("llama-server was not found. Install llama.cpp or select its executable.")
    return subprocess.Popen(
        [str(binary), "-m", str(model), "--host", "127.0.0.1", "--port", str(port), "-c", str(context)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def ask_model(slot: ModelSlot, prompt: str, system_prompt: str = "", timeout: int = 600) -> str:
    messages = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})
    messages.append({"role": "user", "content": prompt})
    body = json.dumps({"model": slot.model_id, "messages": messages, "temperature": 0.7}).encode()
    request = urllib.request.Request(slot.chat_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return str(payload["choices"][0]["message"]["content"])
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unexpected model response: {exc}") from exc


class Playground(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BabyMind — Local AI Playground")
        self.geometry("1100x760")
        self.minsize(760, 560)
        self.slots: list[ModelSlot] = []
        self.events: queue.Queue = queue.Queue()
        self._build()
        self.after(100, self._drain_events)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill=BOTH, expand=True)
        ttk.Label(root, text="LOCAL AI PLAYGROUND", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(root, text="Connect up to five offline models. Give them a prompt and compare what each one does.").pack(anchor="w", pady=(2, 12))

        models = ttk.LabelFrame(root, text="Models (maximum 5)", padding=8)
        models.pack(fill=X)
        controls = ttk.Frame(models)
        controls.pack(fill=X)
        ttk.Button(controls, text="Add GGUF model…", command=self._add_gguf).pack(side=LEFT, padx=(0, 6))
        ttk.Button(controls, text="Add local endpoint…", command=self._add_endpoint).pack(side=LEFT)
        self.model_list = ttk.Treeview(models, columns=("name", "url", "source", "status"), show="headings", height=4)
        for col, label, width in (("name", "Model", 180), ("url", "Local address", 330), ("source", "Connection", 120), ("status", "Status", 120)):
            self.model_list.heading(col, text=label)
            self.model_list.column(col, width=width, anchor="w")
        self.model_list.pack(fill=X, pady=(8, 4))
        ttk.Button(models, text="Remove selected", command=self._remove_selected).pack(anchor="e")

        prompt_frame = ttk.LabelFrame(root, text="Try something", padding=8)
        prompt_frame.pack(fill=X, pady=10)
        self.system_var = tk.StringVar(value="You are a helpful AI assistant. Answer naturally and clearly.")
        ttk.Label(prompt_frame, text="Shared system instruction (optional)").pack(anchor="w")
        ttk.Entry(prompt_frame, textvariable=self.system_var).pack(fill=X, pady=(2, 6))
        ttk.Label(prompt_frame, text="Prompt / task").pack(anchor="w")
        self.prompt = tk.Text(prompt_frame, height=4, wrap="word")
        self.prompt.pack(fill=X, pady=(2, 6))
        actions = ttk.Frame(prompt_frame)
        actions.pack(fill=X)
        self.run_button = ttk.Button(actions, text="Run on all connected models", command=self._run_all)
        self.run_button.pack(side=LEFT)
        ttk.Button(actions, text="Clear results", command=self._clear_results).pack(side=LEFT, padx=6)
        self.status_var = tk.StringVar(value="Ready — add one or more local models.")
        ttk.Label(actions, textvariable=self.status_var).pack(side=RIGHT)

        results = ttk.LabelFrame(root, text="What the models did", padding=8)
        results.pack(fill=BOTH, expand=True)
        self.output = tk.Text(results, wrap="word", state="disabled", font=("Segoe UI", 10))
        scroll = ttk.Scrollbar(results, command=self.output.yview)
        self.output.configure(yscrollcommand=scroll.set)
        scroll.pack(side=RIGHT, fill=Y)
        self.output.pack(side=LEFT, fill=BOTH, expand=True)

    def _slot_added(self, slot: ModelSlot):
        if len(self.slots) >= MAX_MODELS:
            if slot.process:
                slot.process.terminate()
            messagebox.showwarning("Five-model limit", "You can connect a maximum of five models at once.")
            return
        self.slots.append(slot)
        self.model_list.insert("", END, iid=str(id(slot)), values=(slot.name, slot.base_url, slot.source, "Connected" if slot.source == "endpoint" else "Starting"))
        if slot.process:
            self.status_var.set(f"Started {slot.name}; first response may take a while while it loads.")

    def _add_gguf(self):
        if len(self.slots) >= MAX_MODELS:
            messagebox.showinfo("Five-model limit", "Remove a model before adding another.")
            return
        path = filedialog.askopenfilename(title="Choose a GGUF model", filetypes=[("GGUF models", "*.gguf"), ("All files", "*.*")])
        if not path:
            return
        binary = filedialog.askopenfilename(title="Choose llama-server executable (Cancel to use PATH)", filetypes=[("Executable", "llama-server*"), ("All files", "*")])
        binary = binary or "llama-server"
        name = Path(path).stem
        port = next((p for p in DEFAULT_PORTS if all(s.base_url != f"http://127.0.0.1:{p}" for s in self.slots)), None)
        if port is None:
            messagebox.showerror("No free port", "No free model slot is available.")
            return
        try:
            proc = launch_gguf(path, binary, port)
            self._slot_added(ModelSlot(name, f"http://127.0.0.1:{port}", process=proc, source="GGUF / llama.cpp"))
        except Exception as exc:
            messagebox.showerror("Could not start model", str(exc))

    def _add_endpoint(self):
        if len(self.slots) >= MAX_MODELS:
            messagebox.showinfo("Five-model limit", "Remove a model before adding another.")
            return
        dialog = tk.Toplevel(self)
        dialog.title("Add local model endpoint")
        dialog.transient(self)
        dialog.grab_set()
        frame = ttk.Frame(dialog, padding=12)
        frame.pack(fill=BOTH, expand=True)
        name = tk.StringVar(value=f"Local model {len(self.slots)+1}")
        url = tk.StringVar(value="http://127.0.0.1:39741")
        model_id = tk.StringVar(value="local-model")
        for label, var in (("Display name", name), ("Base URL", url), ("Model ID", model_id)):
            ttk.Label(frame, text=label).pack(anchor="w")
            ttk.Entry(frame, textvariable=var, width=48).pack(fill=X, pady=(0, 7))
        def add():
            base = url.get().strip().rstrip("/")
            if not base.startswith("http://127.0.0.1") and not base.startswith("http://localhost"):
                messagebox.showerror("Local only", "For offline safety, endpoints must use localhost / 127.0.0.1.", parent=dialog)
                return
            if not name.get().strip() or not model_id.get().strip():
                messagebox.showerror("Missing details", "Enter a name and model ID.", parent=dialog)
                return
            self._slot_added(ModelSlot(name.get().strip(), base, model_id.get().strip()))
            dialog.destroy()
        ttk.Button(frame, text="Connect", command=add).pack(anchor="e")

    def _remove_selected(self):
        selection = self.model_list.selection()
        if not selection:
            return
        target = selection[0]
        slot = next((s for s in self.slots if str(id(s)) == target), None)
        if slot:
            if slot.process and slot.process.poll() is None:
                slot.process.terminate()
            self.slots.remove(slot)
        self.model_list.delete(target)

    def _run_all(self):
        prompt = self.prompt.get("1.0", END).strip()
        if not prompt:
            messagebox.showinfo("Enter a prompt", "Write a prompt or task first.")
            return
        if not self.slots:
            messagebox.showinfo("No models", "Add at least one local model first.")
            return
        self.run_button.configure(state="disabled")
        self.status_var.set("Running models in parallel…")
        self._append(f"\n{'='*72}\nPROMPT\n{prompt}\n{'='*72}\n")
        system = self.system_var.get()
        self.pending = len(self.slots)
        for slot in list(self.slots):
            threading.Thread(target=self._worker, args=(slot, prompt, system), daemon=True).start()

    def _worker(self, slot, prompt, system):
        try:
            answer = ask_model(slot, prompt, system)
            self.events.put((slot.name, answer, None))
        except Exception as exc:
            self.events.put((slot.name, None, str(exc)))

    def _drain_events(self):
        while True:
            try:
                name, answer, error = self.events.get_nowait()
            except queue.Empty:
                break
            self._append(f"\n--- {name} ---\n{answer if error is None else 'ERROR: ' + error}\n")
            if getattr(self, "pending", 0):
                self.pending -= 1
                if self.pending == 0:
                    self.run_button.configure(state="normal")
                    self.status_var.set("Finished. Compare the responses above.")
        self.after(100, self._drain_events)

    def _append(self, value):
        self.output.configure(state="normal")
        self.output.insert(END, value)
        self.output.see(END)
        self.output.configure(state="disabled")

    def _clear_results(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", END)
        self.output.configure(state="disabled")

    def _close(self):
        for slot in self.slots:
            if slot.process and slot.process.poll() is None:
                slot.process.terminate()
        self.destroy()


def main():
    Playground().mainloop()


if __name__ == "__main__":
    main()
