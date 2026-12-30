param(
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$AnalysisServicesBin,
    [switch]$ValidateOnly,
    [string]$EvidencePath = 'logs\validation',
    [string]$DaxStudioCli = $env:POWERBI_DAXSTUDIO_CLI
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$dscmd = if ($DaxStudioCli) { $DaxStudioCli } else { Join-Path (Split-Path $AnalysisServicesBin -Parent) 'dscmd.exe' }
if (-not (Test-Path -LiteralPath $dscmd)) { throw 'Provide the path to dscmd.exe using -DaxStudioCli.' }
$project = (Resolve-Path -LiteralPath 'Power BI\Analiza finansowa GPW.pbip').Path
$status = & powerbi-desktop status | Out-String | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Power BI Desktop Bridge is unavailable.' }
$target = @($status.instances | Where-Object { $_.currentFilePath -eq $project -and $_.bridgeStatus -eq 'connected' })
if ($target.Count -ne 1) { throw 'Open exactly one instance of the target PBIP in Power BI Desktop.' }
if ($target[0].hasUnsavedChanges -and -not $ValidateOnly) { throw 'Save pending changes in the target report before refreshing.' }
$engine = @(Get-CimInstance Win32_Process -Filter "Name='msmdsrv.exe'" | Where-Object ParentProcessId -eq $target[0].pid)
if ($engine.Count -ne 1) { throw 'Unable to identify the local analysis engine.' }
$ports = @(Get-NetTCPConnection -OwningProcess $engine[0].ProcessId -State Listen | Where-Object LocalAddress -in @('127.0.0.1','::1') | Select-Object -ExpandProperty LocalPort -Unique)
if ($ports.Count -ne 1) { throw 'Unable to identify a unique local XMLA port.' }
$endpoint = "localhost:$($ports[0])"
Add-Type -Path (Join-Path $AnalysisServicesBin 'Microsoft.AnalysisServices.Core.dll')
Add-Type -Path (Join-Path $AnalysisServicesBin 'Microsoft.AnalysisServices.Tabular.dll')
$server = [Microsoft.AnalysisServices.Tabular.Server]::new()
try {
    $server.Connect("Data Source=$endpoint;")
    if ($server.Databases.Count -ne 1) { throw 'Unexpected number of local models.' }
    $database = $server.Databases[0]
    $databaseId = $database.ID
    if (-not $ValidateOnly) {
        $command = @{refresh=@{type='full'; objects=@(@{database=$databaseId})}} | ConvertTo-Json -Depth 6 -Compress
        Write-Output "Refreshing $project ($endpoint)"
        $result = $server.Execute($command)
        foreach ($item in $result) {
            foreach ($message in $item.Messages) {
                if ($message -is [Microsoft.AnalysisServices.XmlaError]) { throw $message.Description }
            }
        }
        Write-Output 'Local XMLA refresh completed.'
    }
} finally {
    $server.Dispose()
}
$evidence = if ([System.IO.Path]::IsPathRooted($EvidencePath)) { $EvidencePath } else { Join-Path (Split-Path -Parent $PSScriptRoot) $EvidencePath }
New-Item -ItemType Directory -Force -Path $evidence | Out-Null
$counts = 'EVALUATE ROW("Spolki", COUNTROWS(''Spółki''), "Finanse", COUNTROWS(''Finanse''), "Notowania", COUNTROWS(''Notowania''), "Publikacje", COUNTROWS(''Publikacje''), "Pochodzenie", COUNTROWS(''Pochodzenie''), "Pokrycie", DISTINCTCOUNT(''Pokrycie miar''[Miara]), "KontekstyPokrycia", COUNTROWS(''Pokrycie miar''))'
Set-Content -LiteralPath (Join-Path $evidence 'liczniki.dax') -Value $counts -Encoding utf8
& $dscmd csv (Join-Path $evidence 'liczniki.csv') -s $endpoint -d $databaseId -f (Join-Path $evidence 'liczniki.dax')
if ($LASTEXITCODE -ne 0) { throw 'Model row count query failed.' }
& $Python src/validate_model_counts.py (Join-Path $evidence 'liczniki.csv')
if ($LASTEXITCODE -ne 0) { throw 'Imported row counts differ from the export.' }
& $dscmd csv (Join-Path $evidence 'wyniki-dax-finanse.csv') -s $endpoint -d $databaseId -f 'docs/test_miar_finansowych.dax'
if ($LASTEXITCODE -ne 0) { throw 'Financial DAX query failed.' }
& $dscmd csv (Join-Path $evidence 'wyniki-dax-rynek.csv') -s $endpoint -d $databaseId -f 'docs/test_miar_rynkowych.dax'
if ($LASTEXITCODE -ne 0) { throw 'Market DAX query failed.' }
& $Python src/compare_dax_results.py --financial (Join-Path $evidence 'wyniki-dax-finanse.csv') --market (Join-Path $evidence 'wyniki-dax-rynek.csv')
if ($LASTEXITCODE -ne 0) { throw 'DAX reconciliation failed.' }
& $dscmd csv (Join-Path $evidence 'wyniki-dax-zrodla.csv') -s $endpoint -d $databaseId -f 'docs/test-zrodlowy.dax'
if ($LASTEXITCODE -ne 0) { throw 'Source sample DAX query failed.' }
& $Python src/validate_source_sample.py --dax (Join-Path $evidence 'wyniki-dax-zrodla.csv')
if ($LASTEXITCODE -ne 0) { throw 'Source sample validation failed.' }
Write-Output 'Local model validated. Save the project in Power BI Desktop to persist its refreshed cache.'
