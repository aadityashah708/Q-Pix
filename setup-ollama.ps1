# Q-Pix Ollama Setup
# Checks if Ollama is installed, and pulls the default model.
# Run: powershell -ExecutionPolicy Bypass -File setup-ollama.ps1

$ErrorActionPreference = "Continue"
$ollamaModel = $env:QPIX_DEFAULT_MODEL
if (-not $ollamaModel) { $ollamaModel = "qwen3:4b" }

Write-Host "=== Q-Pix Ollama Setup ===" -ForegroundColor Cyan

# Check if ollama is available
$ollamaPath = Get-Command "ollama" -ErrorAction SilentlyContinue
if (-not $ollamaPath) {
    Write-Host "Ollama is not installed or not in PATH." -ForegroundColor Yellow
    Write-Host "Please download and install Ollama from: https://ollama.com" -ForegroundColor Yellow
    Write-Host "After installation, re-run this script." -ForegroundColor Yellow
    exit 1
}

Write-Host "Ollama found at: $($ollamaPath.Source)" -ForegroundColor Green

# Check if Ollama server is running
try {
    $tags = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 5
    Write-Host "Ollama server is running." -ForegroundColor Green
} catch {
    Write-Host "Ollama server is not running. Starting ollama serve..." -ForegroundColor Yellow
    Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
}

# Pull the default model
Write-Host "Pulling model: $ollamaModel (this may take a while)..." -ForegroundColor Cyan
& ollama pull $ollamaModel
if ($LASTEXITCODE -eq 0) {
    Write-Host "Model '$ollamaModel' is ready." -ForegroundColor Green
} else {
    Write-Host "Failed to pull model '$ollamaModel'." -ForegroundColor Red
    exit 1
}

Write-Host "=== Setup complete. Run start-web.bat or agent.bat to begin. ===" -ForegroundColor Green
