$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
python -m venv .venv
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (Test-Path -LiteralPath 'data\windows-ca.pem') {
    & .\.venv\Scripts\python.exe -m pip install --cert data/windows-ca.pem -r requirements.txt
} else {
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& .\.venv\Scripts\python.exe src/pipeline.py init
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
