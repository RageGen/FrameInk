$ErrorActionPreference='Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$csc="$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe"
$rust=if(Test-Path ./toolchain/bin/rustc.exe){'./toolchain/bin/rustc.exe'}else{'rustc'}
New-Item -ItemType Directory -Force dist,build/native-release,build | Out-Null
& $rust --test -D warnings .\src\core\core.rs -o build/checks.exe
if($LASTEXITCODE){throw 'Rust test build failed'}
./build/checks.exe
if($LASTEXITCODE){throw 'Rust tests failed'}
& $rust --crate-type cdylib -C strip=symbols -O .\src\core\core.rs -o build/Ink.dll
if($LASTEXITCODE){throw 'Rust build failed'}
Add-Type -AssemblyName System.Drawing
& $csc /nologo /codepage:65001 /warnaserror+ /out:build/IconArt.exe .\tools\IconArt.cs
if($LASTEXITCODE){throw 'Icon compiler failed'}
./build/IconArt.exe
if($LASTEXITCODE){throw 'Icon rendering failed'}
& $csc /nologo /codepage:65001 /warnaserror+ /resource:build/tray.png,tray.png /platform:x64 /define:TEST /out:build/Test.exe .\tests\Tests.cs .\tests\StressTests.cs .\src\app\FrameInk.cs .\src\app\Preview.cs .\src\app\Shortcuts.cs .\src\app\Toolbar.cs .\src\app\Appearance.cs .\src\app\Selection.cs .\src\shared\Language.cs .\src\shared\VersionInfo.cs
if($LASTEXITCODE){throw 'Test build failed'}
./build/Test.exe --exit-test
if($LASTEXITCODE){throw 'Tray exit failed'}
./build/Test.exe --test
if($LASTEXITCODE){throw 'Integration tests failed'}
Copy-Item build/Ink.dll build/native-release/Ink.dll -Force
& $csc /nologo /codepage:65001 /warnaserror+ /target:winexe /platform:x64 /optimize+ /resource:build/tray.png,tray.png /win32icon:build/app.ico /out:build/native-release/FrameInk.exe .\src\app\FrameInk.cs .\src\app\Preview.cs .\src\app\Shortcuts.cs .\src\app\Toolbar.cs .\src\app\Appearance.cs .\src\app\Selection.cs .\src\shared\Language.cs .\src\shared\VersionInfo.cs
if($LASTEXITCODE){throw 'Application build failed'}
& $csc /nologo /codepage:65001 /warnaserror+ /target:winexe /platform:x64 /win32icon:build/app.ico /resource:build/native-release/Ink.dll,Ink.dll /resource:build/native-release/FrameInk.exe,FrameInk.exe /out:dist/FrameInk-Setup.exe .\src\installer\Setup.cs .\src\shared\Language.cs .\src\shared\VersionInfo.cs
if($LASTEXITCODE){throw 'Setup build failed'}
New-Item -ItemType Directory -Force build/solo | Out-Null
if(Test-Path build/solo/Ink.dll){throw 'Standalone tests require a DLL-free folder'}
$files='.\src\app\FrameInk.cs','.\src\app\Preview.cs','.\src\app\Shortcuts.cs','.\src\app\Toolbar.cs','.\src\app\Appearance.cs','.\src\app\Selection.cs','.\src\shared\Language.cs','.\src\shared\VersionInfo.cs','.\src\portable\PortableInk.cs'
& $csc /nologo /codepage:65001 /warnaserror+ /optimize+ /resource:build/tray.png,tray.png /platform:x64 '/define:TEST;PORTABLE' /out:build/solo/Test.exe .\tests\Tests.cs .\tests\StressTests.cs @files
if($LASTEXITCODE){throw 'Standalone test build failed'}
./build/solo/Test.exe --exit-test
if($LASTEXITCODE){throw 'Standalone exit failed'}
./build/solo/Test.exe --test
if($LASTEXITCODE){throw 'Standalone integration tests failed'}
if((Get-Content build/native.sha256) -ne (Get-Content build/portable.sha256)){throw 'Portable rendering differs from native'}
Write-Output 'Standalone and Rust PNG comparison passed'
& $csc /nologo /codepage:65001 /warnaserror+ /target:winexe /platform:x64 /define:PORTABLE /optimize+ /resource:build/tray.png,tray.png /win32icon:build/app.ico /out:dist/FrameInk-Portable.exe @files
if($LASTEXITCODE){throw 'Standalone build failed'}
Compress-Archive -Path dist/FrameInk-Portable.exe,LICENSE -DestinationPath dist/FrameInk-Portable.zip -Force
