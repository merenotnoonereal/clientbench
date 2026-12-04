# Hub replay

A recorded Minecraft 26.3 session in a busy Hypixel SkyBlock Hub, played back on your own PC. Every client gets the same world, players and camera path, so you can compare them fairly. Nothing is sent to any server.

Other players' names, account IDs, skins and chat have been removed. Text on screen shows as `xxxx`.

## What you need

- Windows and [Python](https://www.python.org/downloads/) 3.12 or newer
- Any client for Minecraft 26.3
- `runner.py` and `netreplay.py` from this folder
- The recording: [clientbench-hub-26.3.zip](https://github.com/merenotnoonereal/clientbench/releases/tag/replay-26.3)

## Run it

1. Put `runner.py`, `netreplay.py` and the unzipped `clientbench-hub-26.3.pwrec` in one folder.
2. Open a terminal there and run `python runner.py test 172 1`. The first run downloads the server's resource pack from Hypixel.
3. When it says `READY`, start your client. Turn VSync off and remove the frame limit.
4. Use Direct Connect to join `127.0.0.1:25599`, and accept the resource pack.
5. The camera moves by itself for 146 seconds. Record frame times with [PresentMon](https://github.com/GameTechDev/PresentMon) and leave the PC alone. Leave out the first 17 seconds, because the world is still loading.
6. Do the same with the next client. Take turns, and run each client at least 5 times.

## Good to know

- The recorder is in `netrec`. It only listens, and it isn't needed to play the recording.
- Mods that read the scoreboard or item text can behave differently, because that text is blanked.
- Players show default skins.

## License

The code is under the [MIT License](../LICENSE). The license doesn't cover the recording, which shows Hypixel's map.
