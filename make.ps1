# Windows PowerShell equivalent of the Makefile:  .\make.ps1 setup ; .\make.ps1 all
param([Parameter(Position = 0)][string]$Target = "help")

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"
$VenvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

function Invoke-Step([string]$Exe, [string[]]$ArgList) {
    # Windows PowerShell 5.1 turns a native program's stderr into errors; judge success by exit code only.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { & $Exe @ArgList 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $prev }
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $Exe $($ArgList -join ' ')" }
}

function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 --version *> $null
        if ($LASTEXITCODE -eq 0) { return @("py", "-3.12") }
        & py -3.11 --version *> $null
        if ($LASTEXITCODE -eq 0) { return @("py", "-3.11") }
    }
    return @("python")
}

function Invoke-Web([string[]]$NpmArgs) {
    Push-Location (Join-Path $PSScriptRoot "web")
    try { Invoke-Step "npm.cmd" $NpmArgs } finally { Pop-Location }
}

switch ($Target) {
    "setup" {
        if (-not (Test-Path $VenvPy)) {
            $py = Find-Python
            $extra = @()
            if ($py.Length -gt 1) { $extra = $py[1..($py.Length - 1)] }
            Invoke-Step $py[0] ($extra + @("-m", "venv", ".venv"))
        }
        Invoke-Step $VenvPy @("-m", "pip", "install", "--upgrade", "pip")
        Invoke-Step $VenvPy @("-m", "pip", "install", "-r", "requirements.txt")
        if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
        Invoke-Step $VenvPy @("-m", "pipeline.dedupe_cluster")
        Invoke-Web @("install")
    }
    "run"      { Invoke-Step $VenvPy @("-m", "pipeline.run") }
    "offline"  { Invoke-Step $VenvPy @("-m", "pipeline.run", "--offline") }    "check"    { Invoke-Step $VenvPy @("-m", "pipeline.check_sources") }
    "cluster"  { Invoke-Step $VenvPy @("-m", "pipeline.run", "--skip-collect", "--until", "cluster", "--samples", "8") }
    "web"      { Invoke-Web @("run", "build"); Invoke-Web @("run", "start") }
    "dev"      { Invoke-Web @("run", "dev") }
    "all"      { Invoke-Step $VenvPy @("-m", "pipeline.run"); Invoke-Web @("run", "build"); Invoke-Web @("run", "start") }
    "schedule" { Invoke-Step $VenvPy @("-m", "pipeline.scheduler") }
    "test"     { Invoke-Step $VenvPy @("-m", "pytest", "-q", "pipeline/tests") }
    default {
        Write-Host "Targets: setup | all | run | offline | check | cluster | web | dev | schedule | test"
    }
}
