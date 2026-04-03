# BeatBuddy Windows Distribution Guide

Follow these steps on your Windows machine to build the Standalone Executable.

## Prerequisites
1.  **Rust & Cargo**: [Install here](https://rustup.rs/)
2.  **Node.js & NPM**: [Install here](https://nodejs.org/)
3.  **Python 3.12**: [Install here](https://www.python.org/)

## Build Process

### Step 1: Build the Python Engine (Sidecar)
Open PowerShell in the root directory and run:
```powershell
.\scriptsuild-backend.ps1
```
This will create `src-tauri/binaries/beatbuddy-engine-x86_64-pc-windows-msvc.exe`.

### Step 2: Install UI Dependencies
```bash
cd src/beatbuddy/ui
npm install
```

### Step 3: Compile the Native App
```bash
npm run tauri build
```

## Output
The final installer will be available at:
`src-tauri/target/release/bundle/msi/BeatBuddy_V3.msi`

## Notes
- Data is stored in `%LOCALAPPDATA%/BeatBuddyV3` to ensure persistence and safety.
- The app automatically detects CUDA/MPS for hardware acceleration.
