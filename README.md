# BabyMind — Windows AI Simulator

BabyMind is a Windows desktop simulator with **four AI slots and four viewing boxes**. All connected models share one conversation. The user sends messages; the AIs take turns responding to the user and to one another.

## What the Windows installer includes

The release workflow builds one installer: `BabyMind-Setup.exe`.

It bundles:
- BabyMind desktop application.
- Python runtime through PyInstaller.
- CPU version of the llama.cpp `llama-server.exe` runtime and its build DLLs.

The installed app does not require the user to install Python, llama.cpp, or another launcher application.

## Add your models

The installer does not include AI model weights. GGUF model files are large and have different hardware/memory requirements, so choose up to four `.gguf` files you want to run. The app starts the bundled local runtime for each model.

Four models may exceed available RAM on some PCs. The number of models that can run smoothly depends on model size and the computer's memory.

## Build and download the installer

Every push to `main` that changes the app or installer files triggers the Windows build workflow. You can also start it manually from the repository's **Actions → Build Windows setup → Run workflow**.

When the workflow succeeds, download the `BabyMind-Windows-Setup` artifact. It contains only `BabyMind-Setup.exe`.

## Simulator behavior

- Four model slots maximum, each with its own viewing box.
- One shared conversation history across all models.
- The models take turns automatically; the user can send a new message at any time.
- Closing BabyMind stops model servers started by the app.
- Model replies are capped at 256 tokens per turn; the shared context retains the latest 32 messages.

BabyMind is a local multi-model conversation simulator, not a training system or a claim that models are conscious. The bundled runtime is CPU-based for broad Windows compatibility; GPU acceleration is not included in this installer build.
