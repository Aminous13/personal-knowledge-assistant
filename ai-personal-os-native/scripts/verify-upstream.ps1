$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$projectRoot = Split-Path $PSScriptRoot -Parent
$archiveHash=(Get-FileHash (Join-Path $projectRoot 'vendor/softglass-source.zip') -Algorithm SHA256).Hash
if($archiveHash -ne 'DC6EE24936C274708B19680634425A7CA3C09A677356361B73BC671916C785C8') {throw 'Pinned upstream archive changed'}
$archive = [System.IO.Compression.ZipFile]::OpenRead((Join-Path $projectRoot 'vendor/softglass-source.zip'))
$checked = 0
$failures = @()
try {
    foreach ($entry in $archive.Entries) {
        if ($entry.FullName -notmatch '/src/.+\.kt$') { continue }
        $path = Join-Path (Join-Path $projectRoot 'vendor') $entry.FullName
        if (!(Test-Path -LiteralPath $path)) { $failures += "Missing: $($entry.FullName)"; continue }
        $stream = $entry.Open()
        $sha = [System.Security.Cryptography.SHA256]::Create()
        try { $expected = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
        finally { $stream.Dispose(); $sha.Dispose() }
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $expected) { $failures += "Changed: $($entry.FullName)" }
        $checked++
    }
    $vendor = Join-Path $projectRoot 'vendor/SoftGlass-ec6a3436b63efae8e1e10b85b4b08d4aba79b775'
    $actualCount = (Get-ChildItem -LiteralPath (Join-Path $vendor 'src') -Recurse -File -Filter '*.kt').Count
    if ($actualCount -ne $checked) { $failures += "Unexpected source files: expected $checked, actual $actualCount" }
    if ($checked -ne 53) { $failures += "Unexpected archive source count: $checked" }
    if ($failures.Count) { throw ($failures -join "`n") }
    Write-Output "PASS: $checked original Kotlin files byte-identical; 0 modified; 0 added."
} finally { $archive.Dispose() }
