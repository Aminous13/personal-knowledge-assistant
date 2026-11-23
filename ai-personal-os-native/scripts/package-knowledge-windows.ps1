param(
    [Parameter(Mandatory)][string]$WebAssets,
    [Parameter(Mandatory)][string]$WebView2Package,
    [Parameter(Mandatory)][string]$LegacyWindowsDirectory,
    [ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version = '0.3.2',
    [switch]$ArchiveOnly
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$web = (Resolve-Path -LiteralPath $WebAssets).Path
$backendSource = Join-Path (Split-Path $root -Parent) 'backend/app'
$sdk = (Resolve-Path -LiteralPath $WebView2Package).Path
$legacy = (Resolve-Path -LiteralPath $LegacyWindowsDirectory).Path
$release = Join-Path $root 'release'
$destination = Join-Path $release "PersonalOS-Windows-$Version"
$archive = Join-Path $release "PersonalOS-Windows-$Version.zip"
$csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
foreach ($file in @((Join-Path $web 'index.html'), (Join-Path $legacy 'PersonalOS.exe'),
        (Join-Path $legacy 'app/backend/python.exe'), (Join-Path $backendSource 'knowledge_bridge.py'), $csc)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required input not found: $file" }
}
if ((Test-Path -LiteralPath $destination) -or (Test-Path -LiteralPath $archive)) {
    throw "Release $Version already exists. Choose a new version or use an empty staging directory."
}

$stage = Join-Path $root ('build/knowledge-windows-' + [guid]::NewGuid().ToString('N'))
$app = Join-Path $stage 'PersonalOS'
$nuget = Join-Path $stage 'sdk'
New-Item -ItemType Directory -Path $app -Force | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::ExtractToDirectory($sdk, $nuget)
$managed = Join-Path $nuget 'lib/net462'
$loader = Join-Path $nuget 'runtimes/win-x64/native/WebView2Loader.dll'
$core = Join-Path $managed 'Microsoft.Web.WebView2.Core.dll'
$winforms = Join-Path $managed 'Microsoft.Web.WebView2.WinForms.dll'
foreach ($file in @($core, $winforms, $loader)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "SDK component not found: $file" }
    Copy-Item -LiteralPath $file -Destination $app
}

$manifest = Join-Path $root 'webDesktop/app.manifest'
$compilerArguments = @(
    '/nologo', '/utf8output', '/codepage:65001', '/optimize+', '/target:winexe', '/platform:x64'
    "/out:$(Join-Path $app 'PersonalOS.exe')", "/win32manifest:$manifest"
    '/reference:System.Windows.Forms.dll', '/reference:System.Drawing.dll', '/reference:System.Web.Extensions.dll'
    "/reference:$core", "/reference:$winforms", (Join-Path $root 'webDesktop/Program.cs')
)
& $csc @compilerArguments
if ($LASTEXITCODE -ne 0) { throw 'Windows launcher compilation failed.' }

Copy-Item -LiteralPath $web -Destination (Join-Path $app 'web') -Recurse
Copy-Item -LiteralPath $legacy -Destination (Join-Path $app 'legacy') -Recurse
$bundledApp = Join-Path $app 'legacy/app/backend/app'
Get-ChildItem -LiteralPath $backendSource -Recurse -File | Where-Object {
    $_.Extension -in '.py', '.mako' -and $_.FullName -notlike '*\__pycache__\*'
} | ForEach-Object {
    $relative = $_.FullName.Substring($backendSource.Length + 1)
    $file = Join-Path $bundledApp $relative
    New-Item -ItemType Directory -Path (Split-Path $file -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $_.FullName -Destination $file -Force
}
Copy-Item -LiteralPath (Join-Path $root 'docs/knowledge-apps.md') -Destination (Join-Path $app '使用说明.md')
$webNotice = Join-Path (Split-Path $root -Parent) 'ai-personal-os-demo/THIRD_PARTY_NOTICES.md'
$webLicenses = Join-Path (Split-Path $root -Parent) 'ai-personal-os-demo/docs/licenses'
Copy-Item -LiteralPath $webNotice -Destination (Join-Path $app 'THIRD_PARTY_NOTICES-Web.md')
Copy-Item -LiteralPath $webLicenses -Destination (Join-Path $app 'licenses') -Recurse
Get-ChildItem -LiteralPath $nuget -File | Where-Object { $_.Name -match '(?i)license|notice' } |
    ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $app ('WebView2-' + $_.Name)) }

if ($ArchiveOnly) {
    & tar.exe -a -cf $archive -C $stage PersonalOS
} else {
    New-Item -ItemType Directory -Path $destination | Out-Null
    Copy-Item -LiteralPath $app -Destination $destination -Recurse
    & tar.exe -a -cf $archive -C $destination PersonalOS
}
if ($LASTEXITCODE -ne 0) { throw 'Windows ZIP packaging failed.' }
Get-Item -LiteralPath $archive | Select-Object FullName, Length
if ($ArchiveOnly) { Write-Output $app }

