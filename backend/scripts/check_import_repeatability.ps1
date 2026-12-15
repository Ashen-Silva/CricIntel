# Runs the full archive importer twice and verifies matching CSV contents and import summaries.

$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$importer = Join-Path $PSScriptRoot 'import_ipl_batch.py'
$processed = Join-Path $projectRoot 'data\processed'
$files = @('matches.csv', 'innings.csv', 'deliveries.csv', 'chase_states.csv')

function Get-ImportSnapshot {
    $output = @(& $python $importer --all)
    if ($LASTEXITCODE -ne 0) {
        throw "The importer exited with code $LASTEXITCODE."
    }

    $summaryIndex = [array]::IndexOf($output, 'Import summary')
    if ($summaryIndex -lt 0) {
        throw 'The importer did not print an import summary.'
    }

    $hashes = @{}
    foreach ($file in $files) {
        $path = Join-Path $processed $file
        $hashes[$file] = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    }

    [pscustomobject]@{
        Hashes = $hashes
        Summary = $output[$summaryIndex..($output.Count - 1)] -join [Environment]::NewLine
    }
}

Write-Host 'Running the first full import...'
$first = Get-ImportSnapshot

Write-Host 'Running the second full import...'
$second = Get-ImportSnapshot

foreach ($file in $files) {
    if ($first.Hashes[$file] -cne $second.Hashes[$file]) {
        throw "SHA-256 mismatch for $file."
    }
    Write-Host "Matching SHA-256 for $file"
}

if ($first.Summary -cne $second.Summary) {
    throw 'The import summaries differ.'
}

Write-Host 'Import summaries match.'
Write-Host $second.Summary