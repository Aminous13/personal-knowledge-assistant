param([ValidateSet('Windows','Android','All','Test')][string]$Target='All',[string]$Version='0.2.2',[string]$AndroidPython)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $root
& (Join-Path $PSScriptRoot 'verify-upstream.ps1')
if(!$env:JAVA_HOME -and (Test-Path '.tools/jdk/jdk-21')) { $env:JAVA_HOME=Join-Path $root '.tools/jdk/jdk-21' }
if(!$env:JAVA_HOME) { throw 'Please install JDK 21 and set JAVA_HOME.' }
if(!$env:GRADLE_USER_HOME) { $env:GRADLE_USER_HOME=Join-Path $root '.tools/gradle-home' }
if(!$env:ANDROID_HOME -and (Test-Path '.tools/android-sdk')) { $env:ANDROID_HOME=Join-Path $root '.tools/android-sdk' }
$gradle=if(Test-Path '.tools/gradle/gradle-9.5.1/bin/gradle.bat') { Join-Path $root '.tools/gradle/gradle-9.5.1/bin/gradle.bat' } else { (Get-Command 'gradle' -ErrorAction Stop).Source }
& $gradle ':shared:jvmTest' '--console=plain'
if($LASTEXITCODE -ne 0) { throw 'Tests failed' }
if($Target -eq 'Windows' -or $Target -eq 'All') {
    & $gradle ':desktop:preparePortableInput' '--console=plain'
    if($LASTEXITCODE -ne 0) { throw 'Desktop compilation failed' }
    $mainJar='PersonalOS.jar'
    $destination=Join-Path $root "release/PersonalOS-Windows-$Version"
    if(Test-Path (Join-Path $destination 'PersonalOS')) { throw 'This version already exists. Move the previous build before packaging again.' }
    $inputDir = Join-Path $root 'desktop/build/portable-input'
    $backend = Join-Path (Split-Path $root -Parent) 'backend'
    $python = Join-Path $backend '.venv/Scripts/python.exe'
    & $python -X utf8 (Join-Path $PSScriptRoot 'stage-windows-backend.py') $backend (Join-Path $inputDir 'backend')
    if($LASTEXITCODE -ne 0) { throw 'Python packaging failed' }
    & (Join-Path $inputDir 'backend/python.exe') -I -B -c 'import app.desktop_bridge'
    if($LASTEXITCODE -ne 0) { throw 'Bundled Python dependencies cannot be imported' }
    & (Join-Path $env:JAVA_HOME 'bin/jpackage.exe') --type app-image --name PersonalOS --app-version $Version --input $inputDir --main-jar $mainJar --main-class local.personalos.desktop.MainKt --dest $destination --java-options '-Dfile.encoding=UTF-8'
    if($LASTEXITCODE -ne 0) { throw 'Windows packaging failed' }
    Copy-Item licenses (Join-Path $destination 'PersonalOS/licenses') -Recurse
    Copy-Item THIRD_PARTY_NOTICES.md (Join-Path $destination 'PersonalOS/THIRD_PARTY_NOTICES.md')
    $zip = Join-Path $root "release/PersonalOS-Windows-$Version.zip"
    & tar.exe -a -cf $zip -C $destination PersonalOS
    if($LASTEXITCODE -ne 0) { throw 'Windows ZIP packaging failed' }
}
if($Target -eq 'Android' -or $Target -eq 'All') {
    $pythonArgs = if ($AndroidPython) { @("-PpersonalOsBuildPython=$AndroidPython") } else { @() }
    & $gradle ':androidApp:assembleDebug' '--console=plain' @pythonArgs
    if($LASTEXITCODE -ne 0) { throw 'Android compilation failed' }
    New-Item -ItemType Directory 'release/android' -Force |Out-Null
    Copy-Item 'androidApp/build/outputs/apk/debug/androidApp-debug.apk' "release/android/PersonalOS-$Version-debug.apk" -Force
}
