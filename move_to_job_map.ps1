# -------------------------------------------------------------
# Move ESCO Talent Intelligence Platform to D:\job_map
# -------------------------------------------------------------
# 1️⃣  Define source (current workspace) and destination.
# 2️⃣  Copy everything recursively.
# 3️⃣  Create a .env file with the OPENAI_API_KEY placeholder.
# 4️⃣  Update the settings.yaml to use the new location.
# -------------------------------------------------------------

# ----------------------------------------------------------------
# Adjust these if your current workspace path changes.
# ----------------------------------------------------------------
$sourceRoot = "C:\Users\aliya\.gemini\antigravity-ide\brain\0d0b6ac9-e86f-46c5-a796-1f2c5a40ac6d"
$destRoot   = "D:\job_map"

Write-Host "Copying project from $sourceRoot to $destRoot ..."
# Ensure the destination folder exists
New-Item -ItemType Directory -Force -Path $destRoot | Out-Null

# Copy all files and directories (preserve timestamps, overwrite if needed)
Copy-Item -Path "$sourceRoot\*" -Destination $destRoot -Recurse -Force

# ----------------------------------------------------------------
# 1️⃣ Create .env (OpenAI key will be injected by you later)
# ----------------------------------------------------------------
$envFile = Join-Path $destRoot ".env"
@"
OPENAI_API_KEY=
"@ | Set-Content -Path $envFile -Encoding UTF8

Write-Host ".env created at $envFile (add your OpenAI key here)."

# ----------------------------------------------------------------
# 2️⃣ Update settings.yaml to reference the new ESCO dataset path.
#    (Assumes the ESCO CSV folder is located at
#     D:\job_map\ESCO dataset - v1.2.1 - classification - en - csv)
# ----------------------------------------------------------------
$settingsPath = Join-Path $destRoot "app\config\settings.yaml"

# Load current content
$settings = Get-Content -Path $settingsPath -Raw

# Replace (or add) the `esco_dataset_path` entry
$newLine = 'esco_dataset_path: "D:/ESCO dataset - v1.2.1 - classification - en - csv"'
if ($settings -match '^\s*esco_dataset_path:') {
    # Replace existing line
    $settings = $settings -replace '^\s*esco_dataset_path:.*$', $newLine
} else {
    # Append the line after graph_backend entry
    $settings = $settings -replace '(graph_backend:\s*".*")', "`$1`n$newLine"
}
# Write back
$settings | Set-Content -Path $settingsPath -Encoding UTF8

Write-Host "settings.yaml updated with new ESCO dataset path."

# ----------------------------------------------------------------
# 3️⃣ Final reminder
# ----------------------------------------------------------------
Write-Host "`nMigration complete!`n"
Write-Host "Next steps:"
Write-Host "  • Open the .env file at $envFile and paste your OpenAI API key."
Write-Host "  • Open a new terminal, cd to $destRoot, and run:"
Write-Host "      pip install -r requirements.txt"
Write-Host "      redis-server          # start Redis for Celery"
Write-Host "      celery -A tasks worker --loglevel=info"
Write-Host "      uvicorn app.main:app --host 0.0.0.0 --port 8000"
Write-Host "`nEnjoy the platform in its new location!"
