param([string]$DataFolder = (Join-Path (Split-Path -Parent $PSScriptRoot) 'data\export'))
$ErrorActionPreference = 'Stop'

$path = [System.IO.Path]::GetFullPath($DataFolder).Replace('\', '/')
$expressionFile = Join-Path (Split-Path -Parent $PSScriptRoot) 'Power BI\Analiza finansowa GPW.SemanticModel\definition\expressions.tmdl'
$content = Get-Content -LiteralPath $expressionFile -Raw -Encoding UTF8
$pattern = '(?m)^expression ''Folder danych'' = "[^"]*"(?= meta )'
if ([regex]::Matches($content, $pattern).Count -ne 1) {
    throw 'Nie znaleziono jednoznacznego parametru Folder danych.'
}
$quotedPath = $path.Replace('"', '""')
$replacement = "expression 'Folder danych' = `"$quotedPath`""
$updated = [regex]::Replace($content, $pattern, [System.Text.RegularExpressions.MatchEvaluator]{param($match) $replacement})
[System.IO.File]::WriteAllText($expressionFile, $updated, [System.Text.UTF8Encoding]::new($false))
Write-Output "Power BI: $path"
