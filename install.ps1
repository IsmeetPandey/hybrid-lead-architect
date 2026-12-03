# Hybrid Lead Architect Windows PowerShell Installer
$ErrorActionPreference = "Stop"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "      Installing Hybrid Lead Architect v1.0.0     " -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Error "Python 3.10+ is required."
    exit 1
}

$antigravityPath = "$env:USERPROFILE\.gemini\config\skills"
if (Test-Path "$antigravityPath") {
    $targetDir = "$antigravityPath\hybrid-lead-architect"
    Write-Host "Detected Google Antigravity skills directory: $targetDir" -ForegroundColor Green
} else {
    $targetDir = "$env:USERPROFILE\.hybrid-lead-architect"
    Write-Host "Installing to user home: $targetDir" -ForegroundColor Yellow
}

New-Item -ItemType Directory -Force -Path "$targetDir\scripts" | Out-Null
New-Item -ItemType Directory -Force -Path "$targetDir\templates" | Out-Null

$scriptDir = $PSScriptRoot
Copy-Item -Path "$scriptDir\SKILL.md" -Destination "$targetDir\SKILL.md" -Force
Copy-Item -Path "$scriptDir\scripts\*" -Destination "$targetDir\scripts\" -Recurse -Force
Copy-Item -Path "$scriptDir\templates\*" -Destination "$targetDir\templates\" -Recurse -Force

Write-Host "Hybrid Lead Architect installed to $targetDir" -ForegroundColor Green
Write-Host "Optional Excel support: pip install openpyxl" -ForegroundColor Gray
Write-Host "Open Antigravity and say 'create' or paste your Google Sheet/Drive link!" -ForegroundColor Yellow
