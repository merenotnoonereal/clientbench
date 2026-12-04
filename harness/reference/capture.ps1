$pm  = 'C:\Program Files\NVIDIA Corporation\FrameViewSDK\bin\PresentMon_x64.exe'
$dir = 'C:\Users\merenotnoonereal\clientbench\runs'
$log = "$dir\capture.log"
"started $(Get-Date -Format HH:mm:ss)" | Set-Content $log
$base = "--process_name javaw.exe --session_name clientbench --stop_existing_session"
$variants = @(
    "$base --output_file $dir\frames.csv --multi_csv --date_time --no_console_stats --no_track_input",
    "$base --output_file $dir\frames.csv --date_time --no_console_stats",
    "$base --output_file $dir\frames.csv --date_time",
    "$base --output_file $dir\frames.csv"
)
foreach ($v in $variants) {
    $p = Start-Process $pm -ArgumentList $v -PassThru -WindowStyle Hidden -RedirectStandardOutput "$dir\pm.out" -RedirectStandardError "$dir\pm.err"
    $null = $p.Handle
    Start-Sleep 5
    if (-not $p.HasExited) {
        "RUNNING: $v" | Add-Content $log
        $end = (Get-Date).AddHours(10)
        while (-not $p.HasExited -and -not (Test-Path "$dir\stop") -and (Get-Date) -lt $end) { Start-Sleep 2 }
        & $pm --session_name clientbench --terminate_existing_session
        $null = $p.WaitForExit(15000)
        "stopped $(Get-Date -Format HH:mm:ss), exit $($p.ExitCode)" | Add-Content $log
        exit
    }
    "exit $($p.ExitCode): $v" | Add-Content $log
    Get-Content "$dir\pm.out", "$dir\pm.err" -ErrorAction SilentlyContinue | Select-Object -First 8 | Add-Content $log
}
"FAILED: no variant stayed running" | Add-Content $log
