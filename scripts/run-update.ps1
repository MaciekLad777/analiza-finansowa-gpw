param(
    [string]$Python = 'python',
    [ValidateRange(1, 16)][int]$Workers = 4,
    [ValidateRange(1, 100000)][int]$Limit = 500,
    [switch]$DataOnly,
    [switch]$RefreshOnly,
    [switch]$Scratch,
    [string]$EvidencePath = 'logs\validation',
    [string]$AnalysisServicesBin = $env:POWERBI_ANALYSIS_SERVICES_BIN,
    [string]$DaxStudioCli = $env:POWERBI_DAXSTUDIO_CLI
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$env:PYTHONUTF8 = '1'
if (Test-Path -LiteralPath '.venv\Scripts\python.exe') { $Python = (Resolve-Path '.venv\Scripts\python.exe').Path }
if ($DataOnly -and $RefreshOnly) { throw 'Choose only one mode.' }
if (-not $DataOnly -and (-not $AnalysisServicesBin -or -not (Test-Path -LiteralPath $AnalysisServicesBin))) {
    throw 'Set -AnalysisServicesBin or POWERBI_ANALYSIS_SERVICES_BIN, or use -DataOnly.'
}
New-Item -ItemType Directory -Force -Path 'data' | Out-Null
$lockPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'data\update.lock'
$lock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
try {
    if (-not $RefreshOnly) {
        & $Python -u src/pipeline.py update --workers $Workers --limit $Limit
        if ($LASTEXITCODE -ne 0) { throw 'Data update failed.' }
        $exportArgs = @('src/pipeline.py', 'export')
        if ($Scratch) { $exportArgs += '--scratch' }
        & $Python -u @exportArgs
        if ($LASTEXITCODE -ne 0) { throw 'Export or validation failed.' }
    }
    if (-not $DataOnly) {
        & "$PSScriptRoot\refresh-powerbi.ps1" -Python $Python -AnalysisServicesBin $AnalysisServicesBin -DaxStudioCli $DaxStudioCli -EvidencePath $EvidencePath
    }
} finally {
    $lock.Dispose()
}
