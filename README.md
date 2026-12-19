# BabyMind — Windows AI Simulator

BabyMind is a Windows desktop simulator with **four AI slots and four viewing boxes**. All connected models share one conversation. The user sends messages; the AIs take turns responding to the user and to one another.

## What the one-file Windows installer includes

The release workflow creates one file: `BabyMind-Setup.exe`. It bundles:
- BabyMind desktop application.
- Python runtime and required Python/Tk components through PyInstaller.
- CPU version of llama.cpp `llama-server.exe` and its adjacent runtime DLLs.
- Microsoft Visual C++ x64 runtime installer, installed silently during setup.

The user does not need to install Python, llama.cpp, Visual C++, or another launcher application separately.

## PC requirements

- Windows 10 or Windows 11, 64-bit (x64).
- An x64 processor and enough RAM for the selected model files.
- Disk space for the installer and each model file.
- Internet is not required for local inference after setup and model files are available.

This build uses CPU inference for compatibility. Performance depends on the processor and model size. Running four models at once can require substantial memory; four large models may not fit even on a powerful PC. Start with smaller quantized GGUF models and add models according to available memory.

## Model files are separate

The installer includes the engine, not the AI brains/weights. Users must supply up to four compatible `.gguf` model files. Model weights are often several gigabytes each, and bundling arbitrary models would make the installer very large and unsuitable for many PCs. BabyMind does not download models automatically in this build.

## Install and run

1. Download `BabyMind-Setup.exe` from the successful GitHub Actions artifact.
2. Double-click it and follow the installer.
3. Launch BabyMind from the Start menu or desktop shortcut.
4. Choose up to four GGUF model files. The bundled llama.cpp runtime launches each model locally.

No Python, llama.cpp installation, Visual C++ manual setup, or terminal commands are required.

## Build and download

Every push to `main` that changes the app or installer files triggers the Windows build workflow. You can also start it manually from the repository's **Actions → Build Windows setup → Run workflow**.

When the workflow succeeds, download the `BabyMind-Windows-Setup` artifact. It contains only `BabyMind-Setup.exe`.

## Simulator behavior

- Four model slots maximum, each with its own viewing box.
- One shared conversation history across all models.
- The models take turns automatically; the user can send a new message at any time.
- Closing BabyMind stops model servers started by the app.
- Model replies are capped at 256 tokens per turn; the shared context retains the latest 32 messages.

BabyMind is a local multi-model conversation simulator, not a training system or a claim that models are conscious. GPU acceleration is not included in this installer build.
