# start_server.ps1 - Start ImageCounterAI with API key
Write-Host "🚀 Starting ImageCounterAI Server..." -ForegroundColor Green

# Set the API key
# Set the API key
$env:LLM_API_KEY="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"

# Navigate to project directory
Set-Location -Path $PSScriptRoot

# Start the server
Write-Host "🔑 API Key configured" -ForegroundColor Yellow
Write-Host "🌐 Starting server at http://localhost:8000" -ForegroundColor Cyan
Write-Host "📖 API Docs available at http://localhost:8000/docs" -ForegroundColor Cyan

.\venv\Scripts\python.exe app.py
