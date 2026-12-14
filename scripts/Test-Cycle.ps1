$ErrorActionPreference='Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$results=[Collections.Generic.List[object]]::new()
$start=Get-Date
function Invoke-FrameInkStage([string]$Name,[scriptblock]$Run){
    $clock=[Diagnostics.Stopwatch]::StartNew()
    $status='FAIL'
    $details=''
    try {
        Write-Host "Running $Name"
        & $Run | Tee-Object -Variable details | Out-Host
        $status='PASS'
    } catch {
        $details=$_.Exception.Message
        throw
    } finally {
        $results.Add([pscustomobject]@{stage=$Name;status=$status;seconds=[math]::Round($clock.Elapsed.TotalSeconds,2);details=($details -join [Environment]::NewLine)})
    }
}
try{
    New-Item -ItemType Directory -Force build | Out-Null
    Invoke-FrameInkStage 'Rust, Windows integration, UI and release build' { & ./scripts/build.ps1 }
    Invoke-FrameInkStage 'Visual evidence' {
        foreach($file in 'panel','toolbar','settings0','settings1','settings-ru','panel-ru'){
            $path=(Get-Item "build/$file.png")
            if($path.LastWriteTime -lt $start){throw "Stale image $file"}
            $img=[Drawing.Bitmap]::FromFile($path.FullName)
            try{
                if($img.Width -lt 100 -or $img.Height -lt 30){throw "Invalid image $file"}
                Write-Output "$file $($img.Width) x $($img.Height)"
            } finally {$img.Dispose()}
        }
    }
    Invoke-FrameInkStage 'Portable ZIP and installer integrity' { & ./scripts/Verify-Packages.ps1 }
    Invoke-FrameInkStage 'Reject mismatched binary' {
        $fixture=New-Item -ItemType Directory -Path "build/negative-$([guid]::NewGuid())"
        $dummy=Join-Path $fixture.FullName 'FrameInk.exe'
        try{
            Set-Content -LiteralPath $dummy -Value 'invalid test fixture'
            try{ & ./scripts/Verify-Packages.ps1 -PortablePath $dummy; throw 'Accepted an invalid binary' }
            catch{if($_.Exception.Message -ne 'Portable mismatch for FrameInk.exe'){throw}}
            'Mismatch correctly rejected'
        } finally {
            if(Test-Path -LiteralPath $dummy){Remove-Item -LiteralPath $dummy}
            Remove-Item -LiteralPath $fixture.FullName
        }
    }
} finally {
    $report=[ordered]@{started=$start.ToString('o');completed=(Get-Date).ToString('o');automated=$results;manual='Pending. See docs/TESTING.md'}
    $report | ConvertTo-Json -Depth 5 | Set-Content build/test-report.json
    $results | Format-Table stage,status,seconds | Out-Host
    Pop-Location
}
