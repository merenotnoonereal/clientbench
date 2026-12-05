# ClientBench capture harness

How the capture script works. This is the plan the harness is being built to; the scripts in `reference/` are the working scripts the method grew out of. They have one PC's folders written into them and need the game clients to be installed already, so read them as reference, not as something to run. The replay tools in `replay/` do run on other PCs.
## What it does, in one paragraph

The harness starts a local Minecraft server with the test world and the ClientBench datapack, then starts PresentMon on the client's process. The player joins `localhost` with whatever client they're testing. The datapack flies the camera: one warm-up pass, then 5 measured passes, writing a marker line to the server console at the start and end of each. The harness stamps each marker with the same clock PresentMon uses, cuts the frame log at the markers, computes the numbers, checks the run is valid, and builds a zip the player can review and attach to the GitHub submission form.

## Why it's built this way

- **PresentMon, not the sampler, is the default.** It works with every client and every Minecraft version, including 1.8.9 and Lunar, and changes nothing in the game. The sampler (`current/sampler/`) only works on 26.x and needs agent loading. Keep it as an optional second source for clients that allow it, never as the published number.
- **Always a local dedicated server, never single-player.** The harness has to read marker lines the moment they're written. It owns the server's console output, so it can. A single-player world logs to the client's `latest.log`, which is buffered and only has whole-second timestamps, so the cut points would be off by up to a second.
- **The harness stamps the markers itself.** Server log timestamps are whole seconds. The harness reads the server's console output line by line and stamps each marker on arrival with `QueryPerformanceCounter` (`time.perf_counter_ns()` in Python on Windows). PresentMon writes the same counter with `--qpc_time`. Both now use one clock, accurate to a few milliseconds.

## Marker format (agree this with the datapack)

The datapack writes these with `say` so they reach the server console:

```
[ClientBench] warmup start
[ClientBench] warmup end
[ClientBench] pass 1 start
[ClientBench] pass 1 end
...
[ClientBench] pass 5 end
[ClientBench] checkpoint 1
[ClientBench] done
```

Match with `\[ClientBench\] (warmup|pass (\d+)) (start|end)|\[ClientBench\] (checkpoint (\d+)|done)`. Ignore everything else on the console.

Trim 250 ms from each end of every pass. The camera move reaches the client one tick or more after the server sends it, so the very first and last frames don't belong to the pass.

## PresentMon

- **Pin one version** of the official PresentMon from GameTechDev on GitHub (MIT license). Ship its SHA-256 and check it before running. `measure.ps1` already does this.
- **Target the PID, never `javaw.exe` by name.** The local server is also Java, and so are some launchers. Find the client's PID by looking for the Java process that owns a visible window and is presenting frames. Pass it with `--process_id`.
- Flags: `--process_id <pid> --output_file <run>\frames.csv --qpc_time --no_console_stats --session_name clientbench --stop_existing_session --terminate_on_proc_exit`. Use `--v1_metrics` if the pinned version supports it, so the column names stay stable.
- Frame time is the time between presents (`MsBetweenPresents`). Read columns by header name, never by position.
- Also keep `SyncInterval`, `PresentMode`, `AllowsTearing` and `Dropped` for the validity checks.
- **Admin rights or the "Performance Log Users" group** are needed. Check first and say so plainly, instead of failing with an empty file.
- Stop it with `--terminate_existing_session` on the same session name, or let `--timed` end it, like `measure.ps1` does.

## Numbers (must match the Method page)

Per measured pass, from that pass's frame times after trimming:

| Field | How |
|---|---|
| `avgFps` | frames / total time. **Not** the mean of per-frame FPS. |
| `low1P99` | 1000 / 99th-percentile frame time (ms) |
| `low1Avg` | 1000 / mean of the slowest 1% of frame times |
| `low01` | 1000 / 99.9th-percentile frame time |
| `stuttersPerMin` | visible stutters per minute: frames at least 2x the median of the 61 frames centred on them and at least 4 ms longer than it |
| `stutterMsPerMin` | for each visible stutter, how much longer it took than that local median, summed, per minute |
| `worstFrameMs` | the longest frame in the pass |
| `warmupSeconds` | seconds from joining until the frame rate levels out (measure.ps1 `-Settle`): two 15 s stretches of 5 s slices within 3% of each other, no slice more than 7% from their mean; null if it never levels out before the cap |
| `freezes` | frames over 100 ms (kept from `hitches.py`, shown in raw data) |

`reference/frametimes.py` computes all of these from a PresentMon CSV, and `scene_score` turns them into the scene score described on the Method page.

Across passes: report the **median** of each field. For `avgFps` also report a 95% confidence interval from the 5 pass values: mean +/- t(0.975, n-1) x sd / sqrt(n), with t = 2.776 for n = 5. Use the same percentile method everywhere (nearest-rank, as `analyse.py` does) and write it on the Method page.

## Validity checks

Reject the run:
- The window wasn't in front for any part of a measured pass. The harness polls `GetForegroundWindow` every 250 ms and records the spans. `focus.ps1` brings it to the front first.
- The screen went black or the display turned off. Call `SetThreadExecutionState` at the start, as `reference/scene.py` does, and use the black-screen check from `reference/shot.ps1` on the checkpoint screenshots.
- VSync or an FPS cap: `SyncInterval` above 0, or frame times bunched at one value such as the refresh interval.
- Too few frames: under 95% of what the pass length and average FPS imply, or under 1000 frames per pass.
- Fewer than 5 measured passes, or markers missing or out of order.

Flag but keep:
- Last pass more than 5% slower than the first: probably thermal throttling.
- `PresentMode` isn't a hardware flip mode. Windowed composition costs FPS, and clients differ here. Record it either way.
- Laptop on battery.
- Other programs using more than 10% CPU on average during the passes. Record one number, never a process list.

## Things that would invalidate a comparison

- The graphics backend differs from what was claimed. Read only the `Using graphics backend` line from the game log, nothing else.
- Different window size, render distance or graphics options. The datapack can't set these. The harness records the window size from `GetClientRect` and asks the player to confirm settings against the scene's profile.
- Not taking turns. `fair.sh` alternates clients and swaps who goes first. Keep that for maintainer runs.
- Closing the game right after a pass can crash Vulkan drivers. Wait 12 seconds after `done`.

## The local server

- Run it at **BelowNormal** priority for every client, so it competes the same way each time. Record its average CPU use.
- Freeze the world: `randomTickSpeed 0`, `doDaylightCycle false`, `doWeatherCycle false`, `doMobSpawning false`, mobs with `NoAI`, pregenerated chunks.
- Online mode on, so any client can join with its normal account. The server log then holds the player's name and UUID: never put them in the bundle.
- Refuse to start if free memory is less than the client's `-Xmx` plus 1.5 GB.

## Hardware summary (`hardware.json`)

Collect, with nothing that identifies the person:

| Field | Source |
|---|---|
| CPU | `Win32_Processor.Name`, cores, threads |
| GPU and driver | `Win32_VideoController.Name`, `DriverVersion` (the one the client is running on) |
| RAM | total, speed and module count from `Win32_PhysicalMemory` (count suggests single or dual channel) |
| OS | `Win32_OperatingSystem.Caption`, build number |
| Java | version of the client's `java(w).exe`, read from the file's version info |
| Memory for Minecraft | `-Xmx` only, pulled from the client's command line with a regex. **Never store or log the command line.** It holds the login token, username and UUID. |
| Power | battery present, on AC or not (`GetSystemPowerStatus`), power plan name |
| Display | window client size, refresh rate |

Never collect: usernames, PC name, serial numbers, file paths, a process list, or anything from launcher files such as `auth.json`.

## Output bundle

```
clientbench-<scene>-<client>-<date>.zip
  summary.json      fields above, per pass and median, plus harness, PresentMon and datapack versions and hashes
  hardware.json
  frames/pass1.csv ... pass5.csv   trimmed slices, only the needed columns
  frames/warmup.csv
  markers.txt       the ClientBench lines with their counter values, nothing else from the server log
  checks.txt        every validity check, pass or fail, with the reason
  shots/checkpoint1.png ...        HUD hidden
```

Before zipping, search every text file for the Minecraft username, Windows username and PC name, and replace any hit with `player`. Show the bundle to the player and ask them to confirm before it's written.

## Screenshots for the visual parity check

At each `checkpoint N` marker the camera holds still for 2 seconds. The harness waits 1 second, then captures the window's client area with the method in `shot.ps1`. It captures the window itself, not the game's own F2 screenshot, because F2 saves to a folder whose path contains the username. The player must hide the HUD (F1) before the warm-up; the harness asks for it.

## Order to build it in

1. Server start and marker stamping, tested with a dummy datapack that only prints markers.
2. PresentMon start, stop and PID detection.
3. Cutting, numbers and `summary.json`, checked against `analyse.py` on the same frames.
4. Validity checks.
5. Hardware summary and bundle, with the username scrub tested against a planted name.
6. Screenshots.

Language: PowerShell 5.1 for everything that touches Windows, since it ships with Windows and people can read it before running it. Python is fine for the maintainer's own tools.

## Test worlds

Each scene is a world save with a datapack, downloadable from the [test worlds release](https://github.com/merenotnoonereal/clientbench/releases/tag/worlds-26.3) with SHA-256 checksums. Minecraft 26.3.

| Scene | What it measures |
|---|---|
| terrain-flight | Spectator flying along +x at 20 blocks per second, y=160, over finished terrain. Chunk rendering. |
| terrain-walk | Spectator moving along the surface along +x at 10 blocks per second. Terrain close up. |
| standing-still | Spectator looking at finished terrain without moving. |
| sky | Spectator in empty sky with no terrain at all. |
| crowd | 100 frozen armored zombies and 100 armored armor stands, all named. No terrain. |
| npc | 100 armored mannequins (player models, like server NPCs) and 100 armor stands, all named. No terrain. |
| entity-stress | 500 named armor stands the whole time. No terrain. |
| world-generation | Times how fast new chunks are made: a warm-up and 5 runs of 1024 chunks each. Results appear in chat. |
| particles | Flame, smoke, crit, enchant, witch, end rod and dust particles every tick. No terrain or mobs. |

These worlds currently move the camera by teleporting the player every tick. They'll switch to the marker-based camera described above once that datapack is done, and the method version will go up.