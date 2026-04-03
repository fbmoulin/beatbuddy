Write-Host 'Building BeatBuddy Backend for Windows...'

# Get target triple
$target = 'x86_64-pc-windows-msvc'

# Run PyInstaller
python -m PyInstaller --onefile `
    --name "beatbuddy-engine-$target" `
    --add-data "src/beatbuddy/configs;beatbuddy/configs" `
    --hidden-import "beatbuddy.api.main" `
    --collect-all "mt3_infer" `
    --collect-all "demucs" `
    src/beatbuddy/api/launcher.py

# Move to Tauri binaries
if (!(Test-Path src-tauri/binaries)) { New-Item -ItemType Directory -Path src-tauri/binaries }
Move-Item -Path "dist/beatbuddy-engine-$target.exe" -Destination "src-tauri/binaries/beatbuddy-engine-$target.exe" -Force

Write-Host 'Done! Windows binary created at src-tauri/binaries/beatbuddy-engine-$target.exe'
