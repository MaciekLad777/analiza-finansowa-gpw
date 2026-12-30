param([string]$Python = 'python', [string]$AuditCache = '', [int]$GpwWorkers = 6, [int]$OamWorkers = 2)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if (Test-Path -LiteralPath '.venv\Scripts\python.exe') { $Python = (Resolve-Path '.venv\Scripts\python.exe').Path }
New-Item -ItemType Directory -Force -Path 'logs','data' | Out-Null
$lockPath = Join-Path (Split-Path -Parent $PSScriptRoot) 'data\update.lock'
try { $lock = [System.IO.File]::Open($lockPath,[System.IO.FileMode]::OpenOrCreate,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::None) }
catch { Write-Output 'Inne ładowanie historyczne jest już uruchomione.'; exit 1 }
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUNBUFFERED = '1'
$stages = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
function Start-Stage([string]$Name,[string[]]$Arguments) {
    $stdout = Join-Path (Split-Path -Parent $PSScriptRoot) "logs\$Name.log"
    $stderr = Join-Path (Split-Path -Parent $PSScriptRoot) "logs\$Name.err.log"
    $p = Start-Process -FilePath $Python -ArgumentList (@('src/pipeline.py') + $Arguments) -WorkingDirectory (Split-Path -Parent $PSScriptRoot) -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    $stages.Add($p)
    "$(Get-Date -Format o) $Name PID=$($p.Id)" | Add-Content -LiteralPath 'logs\runner.log'
    return $p
}
function Wait-Stage($Process,[string]$Name) {
    $Process.WaitForExit()
    "$(Get-Date -Format o) $Name exit=$($Process.ExitCode)" | Add-Content -LiteralPath 'logs\runner.log'
    if ($Process.ExitCode -ne 0) { throw "Etap $Name zakończył się błędem." }
}
try {
    & $Python src/pipeline.py init
    & $Python src/pipeline.py repair
    $quote = Start-Stage 'notowania' @('prices','--workers','3')
    $gpwArgs = @('backfill','--source','GPW','--workers',"$GpwWorkers")
    if ($AuditCache) { $gpwArgs += @('--audit-cache',('"'+$AuditCache+'"')) }
    $gpw = Start-Stage 'espi-history' $gpwArgs
    $oam = Start-Stage 'oam-seed' @('backfill','--source','OAM','--workers',"$OamWorkers",'--deep-pdf')
    $catalog = Start-Stage 'oam-global' @('discover-oam','--history','--since','2007-01-01','--types','SRR','RR','QSr','PSr','Q','P')
    Wait-Stage $quote 'notowania'
    & $Python src/pipeline.py prices-update --days 10
    Wait-Stage $catalog 'oam-global'
    # Issuer-specific discovery recovers older reports beyond the global search limit.
    $issuers=Start-Stage 'oam-issuers' @('discover-issuers','--types','QSr','PSr','Q','P','SRR','RR')
    Wait-Stage $oam 'oam-seed'
    $oamMore=Start-Stage 'oam-history' @('backfill','--source','OAM','--workers',"$OamWorkers",'--deep-pdf')
    Wait-Stage $gpw 'espi-history'
    Wait-Stage $issuers 'oam-issuers'
    Wait-Stage $oamMore 'oam-history'
    # Discovery and downloads were concurrent. Process the remaining catalog and retry transient failures.
    & $Python src/pipeline.py backfill --source GPW --workers $GpwWorkers
    & $Python src/pipeline.py backfill --source OAM --workers $OamWorkers --deep-pdf
    & $Python src/pipeline.py pdf-details --workers $OamWorkers
    & $Python src/pipeline.py repair
    & $Python src/valuation_prices.py --workers 4
    & $Python src/pipeline.py export
    & $Python src/pipeline.py status | Out-File -LiteralPath 'logs\final-status.txt' -Encoding utf8
} finally {
    # Keep the shared update lock until every previously launched worker exits.
    try {
        foreach ($stage in $stages) {
            if (-not $stage.HasExited) { $stage.WaitForExit() }
        }
    } finally { $lock.Dispose() }
}
