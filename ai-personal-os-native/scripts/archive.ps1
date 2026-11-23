param(
    [ValidatePattern('^[0-9A-Za-z][0-9A-Za-z.+-]*$')]
    [string]$Version = '0.2.2',
    [ValidateSet('All', 'Source', 'Windows')]
    [string]$Target = 'All',
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$root = Split-Path $PSScriptRoot -Parent
$workspace = Split-Path $root -Parent
$release = Join-Path $root 'release'

$excludedSourceDirectories = @(
    '.git', '.gradle', '.kotlin', '.tools', '.idea', '.vscode', '.android', '.cxx',
    '.venv', 'venv', '.uv-cache', '.pytest_cache', '.mypy_cache', '.ruff_cache',
    '__pycache__', '.aws', '.ssh', 'node_modules', 'build', 'dist', 'release',
    'data', 'backups', 'secrets'
)
$excludedSourceFiles = @(
    '^\.env(?:\.|$)'
    '^(?:local\.properties|keystore\.properties|Thumbs\.db|\.DS_Store)$'
    '^(?:state|credentials|secrets|tokens?)\.json$'
    '(?:\.db|\.sqlite3?)(?:$|[-.])'
    '\.(?:py[co]|egg-info|jks|keystore|key|pem|pfx|p12|kdbx|hprof|log|apk|aar)$'
) -join '|'

function Add-FolderToArchive($archive, [string]$directory, [string]$prefix, [bool]$source) {
    foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { continue }
        if ($item.PSIsContainer) {
            if ($source -and ($item.Name -in $excludedSourceDirectories -or $item.Name -like '*.egg-info')) { continue }
            Add-FolderToArchive $archive $item.FullName "$prefix$($item.Name)/" $source
        } else {
            $publicGlassTokens = "$prefix$($item.Name)" -eq 'ai-personal-os-demo/src/softglass/tokens.json'
            if ($source -and $item.Name -match $excludedSourceFiles -and -not $publicGlassTokens) { continue }
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                $archive, $item.FullName, "$prefix$($item.Name)", [System.IO.Compression.CompressionLevel]::Fastest
            ) | Out-Null
        }
    }
}

function Write-PackageArchive(
    [string]$filename, [System.Collections.IDictionary]$directories, [string[]]$requiredFiles, [bool]$source
) {
    $zipPath = Join-Path $release $filename
    if ((Test-Path -LiteralPath $zipPath -PathType Leaf) -and !$Force) {
        Write-Warning "Keeping existing archive: $zipPath. Use -Force to replace it."
        return
    }
    foreach ($requiredFile in $requiredFiles) {
        if (!(Test-Path -LiteralPath $requiredFile -PathType Leaf)) {
            throw "Required packaging input is missing: $requiredFile"
        }
    }

    New-Item -ItemType Directory -Path $release -Force | Out-Null
    $tempPath = Join-Path $release ".$filename.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        $zip = [System.IO.Compression.ZipFile]::Open($tempPath, [System.IO.Compression.ZipArchiveMode]::Create)
        try {
            foreach ($name in $directories.Keys) {
                Add-FolderToArchive $zip $directories[$name] "$name/" $source
            }
        } finally {
            $zip.Dispose()
        }
        if ($Force -and (Test-Path -LiteralPath $zipPath -PathType Leaf)) {
            [System.IO.File]::Replace($tempPath, $zipPath, [NullString]::Value)
        } else {
            [System.IO.File]::Move($tempPath, $zipPath)
        }
    } finally {
        if (Test-Path -LiteralPath $tempPath) { Remove-Item -LiteralPath $tempPath -Force }
    }
    Get-Item -LiteralPath $zipPath | Select-Object Name, Length
}

if ($Target -in @('All', 'Windows')) {
    $windows = Join-Path $release "PersonalOS-Windows-$Version/PersonalOS"
    Write-PackageArchive "PersonalOS-Windows-$Version.zip" @{ PersonalOS = $windows } @(
        (Join-Path $windows 'PersonalOS.exe')
    ) $false
}
if ($Target -in @('All', 'Source')) {
    $backend = Join-Path $workspace 'backend'
    $androidBackend = Join-Path $workspace 'android-backend'
    $sourceDirectories = [ordered]@{
        'ai-personal-os-native' = $root
        'backend' = $backend
        'android-backend' = $androidBackend
    }
    $requiredSourceFiles = @(
        (Join-Path $root 'settings.gradle.kts')
        (Join-Path $backend 'pyproject.toml')
        (Join-Path $androidBackend 'backend-android/build.gradle.kts')
    )
    if ($Version -match '^(?:0\.[3-9]\d*|[1-9]\d*\.\d+)\.') {
        $webFrontend = Join-Path $workspace 'ai-personal-os-demo'
        $sourceDirectories['ai-personal-os-demo'] = $webFrontend
        $requiredSourceFiles += (Join-Path $webFrontend 'package-lock.json')
        $requiredSourceFiles += (Join-Path $webFrontend 'src/softglass/tokens.json')
    }
    Write-PackageArchive "PersonalOS-Native-Source-$Version.zip" $sourceDirectories $requiredSourceFiles $true
}
