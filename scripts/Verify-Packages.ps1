param([string]$ReleasePath='build/native-release',[string]$SetupPath='dist/FrameInk-Setup.exe',[string]$ZipPath='dist/FrameInk-Portable.zip',[string]$PortablePath='dist/FrameInk-Portable.exe')
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path $ZipPath).Path)
try {
    if($zip.Entries.Count -ne 2 -or !$zip.GetEntry("FrameInk-Portable.exe") -or !$zip.GetEntry("LICENSE")){throw 'Unexpected portable package contents'}
    $license=$zip.GetEntry("LICENSE").Open()
    try{if((Get-FileHash -InputStream $license).Hash -ne (Get-FileHash LICENSE).Hash){throw "License mismatch"}}
    finally{$license.Dispose()}
    $stream=$zip.GetEntry("FrameInk-Portable.exe").Open()
    try{if((Get-FileHash -InputStream $stream).Hash -ne (Get-FileHash -LiteralPath $PortablePath).Hash){throw 'Portable mismatch for FrameInk.exe'}}
    finally{$stream.Dispose()}
    $bytes=[IO.File]::ReadAllBytes((Resolve-Path $PortablePath).Path)
    if([Text.Encoding]::ASCII.GetString($bytes).Contains('Ink.dll')){throw 'Native Ink.dll import found'}
    Write-Output 'Verified single-file portable EXE and ZIP'
    $setup=[Reflection.Assembly]::Load([IO.File]::ReadAllBytes((Resolve-Path $SetupPath).Path))
    foreach($file in 'FrameInk.exe','Ink.dll'){
        $hash=(Get-FileHash -LiteralPath (Join-Path $ReleasePath $file)).Hash
        $stream=$setup.GetManifestResourceStream($file)
        if(!$stream){throw "Installer missing $file"}
        try{if((Get-FileHash -InputStream $stream).Hash -ne $hash){throw "Installer mismatch for $file"}}
        finally{$stream.Dispose()}
        Write-Output "Verified installer $file"
    }
} finally {$zip.Dispose()}
