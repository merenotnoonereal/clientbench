param(
    [string]$Label,
    [int]$Id,
    [switch]$Now,
    [int]$Wait = 25,
    [int]$Seconds = 60,
    [switch]$Settle,
    [int]$Hold = 0,
    [double]$JoinedAt = 0,
    [int]$MaxSettle = 150,
    [string]$Out = (Join-Path $PSScriptRoot 'results'),
    [string]$Recalculate
)
$ErrorActionPreference = 'Stop'
$inv = [Globalization.CultureInfo]::InvariantCulture
$pmVersion = '2.6.0'
$pmHash = 'B2A706BC6AD475749E3B7E3409263AA1E6906D45BDCF993F6DBC0F660188F1AF'
$pm = Join-Path $PSScriptRoot "PresentMon-$pmVersion-x64.exe"

function Stop-Run($text) { Write-Host $text -ForegroundColor Red; exit 1 }

function Get-Numbers([double[]]$ms) {
    $n = $ms.Count
    if ($n -lt 1000) { Stop-Run "Only $n frames were recorded. At least 1000 are needed." }
    $s = [double[]]$ms.Clone(); [Array]::Sort($s)
    $total = ($s | Measure-Object -Sum).Sum
    $k = [Math]::Max(1, [Math]::Floor($n / 100))
    $slow = ($s[($n - $k)..($n - 1)] | Measure-Object -Average).Average
    $median = $s[[Math]::Floor($n / 2)]
    [pscustomobject][ordered]@{
        frames         = $n
        seconds        = [Math]::Round($total / 1000, 2)
        avgFps         = [Math]::Round(1000 * $n / $total, 1)
        low1P99        = [Math]::Round(1000 / $s[[Math]::Floor($n * 0.99)], 1)
        low1Avg        = [Math]::Round(1000 / $slow, 1)
        low01          = [Math]::Round(1000 / $s[[Math]::Floor($n * 0.999)], 1)
        stuttersPerMin = [Math]::Round(@($s | Where-Object { $_ -gt 2 * $median }).Count * 60000 / $total, 1)
        freezes        = @($s | Where-Object { $_ -gt 100 }).Count
    }
}

function Read-Frames($file) {
    $rows = @(Import-Csv -LiteralPath $file)
    if (-not $rows.Count) { Stop-Run 'No frames were recorded. Is the game window visible?' }
    $names = $rows[0].PSObject.Properties.Name
    if ($names -notcontains 'MsBetweenPresents') { Stop-Run "The frame log has no MsBetweenPresents column. It has: $($names -join ', ')" }
    if ($names -contains 'SwapChainAddress') { $rows = @(($rows | Group-Object SwapChainAddress | Sort-Object Count -Descending)[0].Group) }
    $rows
}

function Get-Ms($rows) { [double[]]@($rows | ForEach-Object { [double]::Parse($_.MsBetweenPresents, $inv) } | Where-Object { $_ -gt 0 }) }

if ($Recalculate) { Get-Numbers (Get-Ms (Read-Frames $Recalculate)) | Format-List; exit 0 }
if ($Label -notmatch '^[\w.-]+$') { Stop-Run 'Give the run a name, for example: -Label vanilla-crowd' }

$me = [Security.Principal.WindowsIdentity]::GetCurrent()
$role = New-Object Security.Principal.WindowsPrincipal $me
$allowed = @('S-1-5-32-544', 'S-1-5-32-559') | Where-Object { $role.IsInRole([Security.Principal.SecurityIdentifier]$_) }
if (-not $allowed) { Stop-Run 'Windows only lets some accounts record frame times. Run this from an administrator PowerShell, or add your account to the "Performance Log Users" group and sign in again.' }

if (-not (Test-Path -LiteralPath $pm)) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Write-Host "Downloading PresentMon $pmVersion from its official GitHub page"
    Invoke-WebRequest -UseBasicParsing "https://github.com/GameTechDev/PresentMon/releases/download/v$pmVersion/PresentMon-$pmVersion-x64.exe" -OutFile $pm
}
if ((Get-FileHash -LiteralPath $pm -Algorithm SHA256).Hash -ne $pmHash) { Stop-Run 'The PresentMon file does not match its expected checksum. Delete it and try again.' }

Add-Type -Namespace ClientBench -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern short GetAsyncKeyState(int key);
[DllImport("user32.dll")] public static extern System.IntPtr GetForegroundWindow();
[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(System.IntPtr window, out uint id);
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
'@
[void][ClientBench.Win]::SetThreadExecutionState([uint32]2147483651)

if (-not $Now) {
    Write-Host 'Open the test world, then press F9 in the game as soon as you are in it. Do not touch anything after that.'
    while (-not ([ClientBench.Win]::GetAsyncKeyState(0x78) -band 0x8000)) { Start-Sleep -Milliseconds 30 }
}
if (-not $Id) {
    $games = @(Get-Process java, javaw -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })
    if ($games.Count -ne 1) { Stop-Run "Found $($games.Count) Java windows, expected 1. Close the others, or choose one with -Id." }
    $Id = $games[0].Id
}
function Test-Settled([double[]]$f) {
    $n = $f.Count
    if ($n -lt 6) { return $false }
    $a = ($f[($n - 6)..($n - 4)] | Measure-Object -Average).Average
    $b = ($f[($n - 3)..($n - 1)] | Measure-Object -Average).Average
    $m = ($a + $b) / 2
    if ([Math]::Abs($b - $a) -gt 0.03 * $m) { return $false }
    foreach ($x in $f[($n - 6)..($n - 1)]) { if ([Math]::Abs($x - $m) -gt 0.07 * $m) { return $false } }
    $true
}
$warmup = $null; $settled = $false; $cap = $null
if ($Settle) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $Since = if ($JoinedAt) { ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - $JoinedAt) / 1000 } else { 0 }
    $cap = if ($Hold) { $Hold } else { $MaxSettle }
    $limit = $cap - $Since
    $fps = New-Object System.Collections.Generic.List[double]; $starts = New-Object System.Collections.Generic.List[double]
    $slice = Join-Path ([IO.Path]::GetTempPath()) "clientbench-slice-$PID.csv"
    while ($clock.Elapsed.TotalSeconds -lt $limit) {
        if ($settled) { Start-Sleep -Milliseconds 200; continue }
        $starts.Add($Since + $clock.Elapsed.TotalSeconds)
        Remove-Item -LiteralPath $slice -ErrorAction SilentlyContinue
        $q = Start-Process -FilePath $pm -ArgumentList "--process_id $Id --output_file `"$slice`" --timed 5 --terminate_after_timed --v1_metrics --no_console_stats --session_name clientbench --stop_existing_session" -WindowStyle Hidden -PassThru
        $null = $q.Handle; $q.WaitForExit()
        $ms = if (Test-Path -LiteralPath $slice) { [double[]](Get-Ms (Read-Frames $slice)) } else { @() }
        if ($ms.Count -lt 5) { $starts.RemoveAt($starts.Count - 1); continue }
        $sorted = [double[]]$ms.Clone(); [Array]::Sort($sorted)
        $fps.Add(1000 / $sorted[[Math]::Floor($sorted.Count / 2)])
        if (Test-Settled $fps.ToArray()) { $settled = $true; $warmup = [Math]::Round($starts[$starts.Count - 6], 1); if (-not $Hold) { break } }
    }
    Remove-Item -LiteralPath $slice -ErrorAction SilentlyContinue
    if ($settled) { Write-Host "FPS levelled out $warmup s after joining" } else { Write-Host "FPS had not levelled out after $cap s" }
} else {
    Start-Sleep -Seconds $Wait
}

$dir = Join-Path $Out $Label
[void](New-Item -ItemType Directory -Force $dir)
$run = 1; while (Test-Path (Join-Path $dir "run$run.csv")) { $run++ }
$raw = Join-Path ([IO.Path]::GetTempPath()) "clientbench-$PID.csv"
$flags = "--process_id $Id --output_file `"$raw`" --timed $Seconds --terminate_after_timed --v1_metrics --no_console_stats --session_name clientbench --stop_existing_session"
$p = Start-Process -FilePath $pm -ArgumentList $flags -WindowStyle Hidden -PassThru
$null = $p.Handle
$away = 0; $checks = 0
while (-not $p.HasExited) {
    $front = [uint32]0
    [void][ClientBench.Win]::GetWindowThreadProcessId([ClientBench.Win]::GetForegroundWindow(), [ref]$front)
    $checks++; if ($front -ne $Id) { $away++ }
    Start-Sleep -Milliseconds 250
}
if ($p.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $raw)) { Stop-Run "PresentMon failed with exit code $($p.ExitCode)." }

$rows = Read-Frames $raw
$numbers = Get-Numbers (Get-Ms $rows)
$problems = @()
if ($away) { $problems += "the game was not in front for $([Math]::Round(100 * $away / $checks))% of the run" }
if (@($rows | Where-Object { [int]$_.SyncInterval -gt 0 }).Count) { $problems += 'VSync was on' }
if ($numbers.seconds -lt 0.95 * $Seconds) { $problems += 'part of the run is missing' }
$numbers | Add-Member valid (-not $problems.Count)
$numbers | Add-Member problems ($problems -join '; ')
$numbers | Add-Member presentMode (($rows | Group-Object PresentMode | Sort-Object Count -Descending)[0].Name)
$numbers | Add-Member presentMon $pmVersion
if ($Settle) {
    $numbers | Add-Member settled $settled
    $numbers | Add-Member warmupSeconds $warmup
    $numbers | Add-Member warmupCap $cap
}

$keep = @('MsBetweenPresents', 'SyncInterval', 'PresentMode', 'AllowsTearing', 'Dropped') | Where-Object { $rows[0].PSObject.Properties.Name -contains $_ }
$rows | Select-Object $keep | Export-Csv -NoTypeInformation -Encoding ASCII -LiteralPath (Join-Path $dir "run$run.csv")
$numbers | ConvertTo-Json | Set-Content -Encoding ASCII -LiteralPath (Join-Path $dir "run$run.json")
Remove-Item -LiteralPath $raw

Write-Host "`n$Label, run $run"
$numbers | Format-List
if ($problems) { Write-Host "This run does not count: $($problems -join '; ')." -ForegroundColor Red; exit 2 }
$all = @(Get-ChildItem $dir -Filter 'run*.json' | ForEach-Object { Get-Content -Raw $_.FullName | ConvertFrom-Json } | Where-Object { $_.valid })
Write-Host "Valid runs so far: $($all.Count) of 5. Median average FPS: $(@($all.avgFps | Sort-Object)[[Math]::Floor($all.Count / 2)])"
