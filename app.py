""""A Windows-only local AI room with four shared-conversation model views."""
from __future__ import annotations

import sys

if sys.platform != "win32":
    raise SystemExit("BabyMind is a Windows-only application. Run it on Windows 10 or 11.")

import json
import queue
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import END, BOTH, LEFT, RIGHT, X, Y, filedialog, messagebox, ttk
import tkinter as tk

MAX_MODELS = 4
DEFAULT_PORTS = (39741, 39742, 39743, 39744, 39745)
MAX_HISTORY_MESSAGES = 32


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


def ask_model(
    slot: ModelSlot,
    prompt: str = "",
    system_prompt: str = "",
    timeout: int = 600,
    history: list[dict[str, str]] | None = None,
) -> str:
    messages = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})
    if history is not None:
        messages.extend(history)
    else:
        messages.append({"role": "user", "content": prompt})
    body = json.dumps({
        "model": slot.model_id,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 256,
    }).encode()
    request = urllib.request.Request(
        slot.chat_url, data=body,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return str(payload["choices"][0]["message"]["content"]).strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Unexpected model response: {exc}") from exc


class Playground(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BabyMind — Local AI Room")
        self.geometry("1100x760")
        self.minsize(760, 560)
        self.slots: list[ModelSlot] = []
        self.events: queue.Queue = queue.Queue()
        self.conversation: list[dict[str, str]] = []
        self.conversation_lock = threading.Lock()
        self.wake_worker = threading.Event()
        self.shutdown = threading.Event()
        self.worker_started = False
        self._build()
        self.after(100, self._drain_events)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self):
        root = ttk.Frame(self, padding=12)
        root.pack(fill=BOTH, expand=True)
        ttk.Label(root, text="LOCAL AI ROOM", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(
            root,
            text="Connect up to four local models. They share one conversation and take turns automatically.",
        ).pack(anchor="w", pady=(2, 12))

        models = ttk.LabelFrame(root, text="Models (maximum 4)", padding=8)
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

        room = ttk.LabelFrame(root, text="Shared simulator — four model views", padding=8)
        room.pack(fill=BOTH, expand=True, pady=10)
        self.panels = {}
        self.panel_titles = {}
        for index in range(MAX_MODELS):
            panel = ttk.LabelFrame(room, text=f"AI {index + 1} — empty", padding=5)
            panel.grid(row=index // 2, column=index % 2, sticky="nsew", padx=4, pady=4)
            view = tk.Text(panel, wrap="word", state="disabled", font=("Segoe UI", 9), height=9)
            scroll = ttk.Scrollbar(panel, command=view.yview)
            view.configure(yscrollcommand=scroll.set)
            scroll.pack(side=RIGHT, fill=Y)
            view.pack(side=LEFT, fill=BOTH, expand=True)
            self.panels[index] = view
            self.panel_titles[index] = panel
            room.grid_columnconfigure(index % 2, weight=1)
            room.grid_rowconfigure(index // 2, weight=1)

        composer = ttk.LabelFrame(root, text="Your message", padding=8)
        composer.pack(fill=X)
        self.prompt = tk.Text(composer, height=3, wrap="word")
        self.prompt.pack(fill=X, pady=(0, 6))
        actions = ttk.Frame(composer)
        actions.pack(fill=X)
        self.send_button = ttk.Button(actions, text="Send message", command=self._send_message)
        self.send_button.pack(side=LEFT)
        self.status_var = tk.StringVar(value="Add models, then send a message to start the conversation.")
        ttk.Label(actions, textvariable=self.status_var).pack(side=RIGHT)

    def _slot_added(self, slot: ModelSlot):
        if len(self.slots) >= MAX_MODELS:
            if slot.process:
                slot.process.terminate()
            messagebox.showwarning("Four-model limit", "You can connect a maximum of four models at once.")
            return
        self.slots.append(slot)
        panel_index = len(self.slots) - 1
        self.panel_titles[panel_index].configure(text=f"{slot.name} — connected")
        self.model_list.insert("", END, iid=str(id(slot)), values=(
            slot.name, slot.base_url, slot.source,
            "Connected" if slot.source == "endpoint" else "Starting",
        ))
        if slot.process:
            self.status_var.set(f"Started {slot.name}; waiting for its local server to load.")

    def _add_gguf(self):
        if len(self.slots) >= MAX_MODELS:
            messagebox.showinfo("Four-model limit", "Remove a model before adding another.")
            return
        path = filedialog.askopenfilename(
            title="Choose a GGUF model",
            filetypes=[("GGUF models", "*.gguf"), ("All files", "*.*")],
        )
        if not path:
            return
        bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "llama_runtime" / "llama-server.exe"
        if not bundled.is_file():
            bundled = Path(__file__).resolve().parent / "llama_runtime" / "llama-server.exe"
        binary = str(bundled) if bundled.is_file() else shutil.which("llama-server.exe")
        if not binary:
            messagebox.showerror("Runtime missing", "The bundled llama-server runtime was not found. Please reinstall BabyMind.")
            return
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
            messagebox.showinfo("Four-model limit", "Remove a model before adding another.")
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
            from urllib.parse import urlparse
            base = url.get().strip().rstrip("/")
            parsed = urlparse(base)
            if parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1"):
                messagebox.showerror("Local only", "For offline safety, use an http localhost / 127.0.0.1 address.", parent=dialog)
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
            removed_index = self.slots.index(slot)
            self.slots.remove(slot)
            for i in range(removed_index, MAX_MODELS):
                view = self.panels[i]
                view.configure(state="normal")
                view.delete("1.0", END)
                view.configure(state="disabled")
                if i < len(self.slots):
                    self.panel_titles[i].configure(text=f"{self.slots[i].name} — connected")
                    old_view = self.panels[i + 1] if i + 1 < MAX_MODELS else None
                    if old_view is not None:
                        view.configure(state="normal")
                        view.insert("1.0", old_view.get("1.0", END))
                        view.configure(state="disabled")
                else:
                    self.panel_titles[i].configure(text=f"AI {i + 1} — empty")
        self.model_list.delete(target)

    def _send_message(self):
        message = self.prompt.get("1.0", END).strip()
        if not message:
            return
        if not self.slots:
            messagebox.showinfo("No models", "Add at least one local model first.")
            return
        self.prompt.delete("1.0", END)
        with self.conversation_lock:
            self.conversation.append({"role": "user", "content": message})
            self.conversation = self.conversation[-MAX_HISTORY_MESSAGES:]
        for panel_index in range(MAX_MODELS):
            self._append_to_panel(panel_index, f"\nYOU\n{message}\n")
        self.status_var.set("Models are talking…")
        self.wake_worker.set()
        if not self.worker_started:
            self.worker_started = True
            threading.Thread(target=self._conversation_loop, daemon=True).start()

    def _conversation_loop(self):
        index = 0
        while not self.shutdown.is_set():
            self.wake_worker.wait()
            if self.shutdown.is_set():
                break
            slots = list(self.slots)
            if not slots:
                self.wake_worker.clear()
                continue
            slot = slots[index % len(slots)]
            index += 1
            with self.conversation_lock:
                history = list(self.conversation)
            try:
                system = (
                    "You are one participant in a live conversation with other independent local AI models and a human. "
                    "Respond to the latest message in the shared conversation. Address the other models by their names "
                    "when useful, challenge or build on their ideas, ask questions, and keep the discussion moving. "
                    "Do not claim to be another model. Keep each turn focused and reasonably concise."
                )
                answer = ask_model(slot, system_prompt=system, history=history)
                if not answer:
                    answer = "(empty response)"
                with self.conversation_lock:
                    self.conversation.append({
                        "role": "assistant",
                        "content": f"[{slot.name}]: {answer}",
                    })
                    self.conversation = self.conversation[-MAX_HISTORY_MESSAGES:]
                self.events.put(("message", slot.name, answer))
            except Exception as exc:
                self.events.put(("error", slot.name, str(exc)))
                time.sleep(1.0)
            if not self.slots:
                self.wake_worker.clear()

    def _drain_events(self):
        while True:
            try:
                kind, name, value = self.events.get_nowait()
            except queue.Empty:
                break
            slot_index = next((i for i, slot in enumerate(self.slots) if slot.name == name), None)
            if slot_index is not None:
                if kind == "message":
                    self._append_to_panel(slot_index, f"\n{name}\n{value}\n")
                else:
                    self._append_to_panel(slot_index, f"\n{name} — ERROR\n{value}\n")
            self.status_var.set("Models are talking…" if self.slots else "Add a model to continue.")
        self.after(100, self._drain_events)

    def _append_to_panel(self, index, value):
        view = self.panels[index]
        view.configure(state="normal")
        view.insert(END, value)
        view.see(END)
        view.configure(state="disabled")

    def _close(self):
        self.shutdown.set()
        self.wake_worker.set()
        for slot in self.slots:
            if slot.process and slot.process.poll() is None:
                slot.process.terminate()
        self.destroy()


def main():
    Playground().mainloop()


if __name__ == "__main__":
    main()
