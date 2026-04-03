#!/bin/bash

echo 'Building BeatBuddy Backend Sidecar...'

# Get the target triple for Tauri naming convention
# On Linux/WSL it is usually x86_64-unknown-linux-gnu
TARGET_TRIPLE=$(rustc -vV | grep host | cut -d ' ' -f2)
if [ -z "$TARGET_TRIPLE" ]; then
    TARGET_TRIPLE='x86_64-unknown-linux-gnu'
fi

# Build the binary using PyInstaller
python3 -m PyInstaller --onefile \n    --name "beatbuddy-engine-$TARGET_TRIPLE" \n    --add-data "src/beatbuddy/configs:beatbuddy/configs" \n    --hidden-import "beatbuddy.api.main" \n    --collect-all "mt3_infer" \n    --collect-all "demucs" \n    src/beatbuddy/api/launcher.py

# Move to Tauri binaries folder
mkdir -p src-tauri/binaries
mv dist/beatbuddy-engine-$TARGET_TRIPLE src-tauri/binaries/

echo "Done! Binary moved to src-tauri/binaries/beatbuddy-engine-$TARGET_TRIPLE"
