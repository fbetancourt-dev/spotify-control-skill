# Windows PowerShell Installer for spotify-control Agent Skill
$ErrorActionPreference = "Stop"

Write-Host "=== Spotify Agent Skill Windows PowerShell Installer ===" -ForegroundColor Green

$HomeDir = $env:USERPROFILE
$Targets = @(
    "$HomeDir\.gemini\config\skills\spotify-control",
    "$HomeDir\.codex\skills\spotify-control",
    "$HomeDir\.claude\skills\spotify-control",
    "$HomeDir\.agents\skills\spotify-control"
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

foreach ($Target in $Targets) {
    Write-Host "Installing to: $Target" -ForegroundColor Cyan
    if (!(Test-Path $Target)) {
        New-Item -ItemType Directory -Force -Path $Target | Out-Null
    }
    Copy-Item -Path "$ScriptDir\*" -Destination $Target -Recurse -Force
}

Write-Host "`n✅ Installation complete across all AI platforms on Windows!" -ForegroundColor Green
