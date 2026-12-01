#Requires -Version 5.1
<#
.SYNOPSIS
    Wrapper CLI para document_generator en Windows PowerShell.
.DESCRIPTION
    Ejecuta plantillas/tareas.py usando el interprete Python aislado de .venv
    con codificacion UTF-8 habilitada.
#>
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$scriptTareas = Join-Path $PSScriptRoot "plantillas\tareas.py"

if (-not (Test-Path -Path $venvPython -PathType Leaf)) {
    Write-Host "[!] No se encontro el entorno virtual en .venv."
    Write-Host "[*] Ejecutando setup.ps1 para inicializar el entorno..."
    Push-Location
    try {
        & (Join-Path $PSScriptRoot "setup.ps1")
        $setupExit = $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
    if ($setupExit -ne 0) {
        exit $setupExit
    }
}

$ErrorActionPreference = "Continue"
& $venvPython $scriptTareas @args
exit $LASTEXITCODE
