import os, re, subprocess, sys
from pathlib import Path

if "--dry" not in sys.argv:
    import ctypes as _c, time as _t
    for _d in (1, -1): _c.windll.user32.mouse_event(1, _d, 0, 0, 0)
    _t.sleep(4)
APP = Path(os.environ["APPDATA"]); M = APP / "mcl"; D = M / "instances" / "Vanilla bench"
MCL = Path(r"F:\patchworkclient\java speedup\launcher\target\release\mcl.exe")
out = subprocess.run([str(MCL), "launch", "Vanilla bench", "--dry-run", "--yes"], capture_output=True, text=True).stdout
lines = out[out.rindex(chr(10), 0, out.index("javaw.exe")) + 1:].splitlines()
parts = [l.strip().removesuffix("\\").strip() for l in lines]
java = parts[0]
cp = parts[parts.index("-cp") + 1]
keep = [p for p in parts[1:parts.index("-cp")] if p.startswith(("-Djava.library.path", "-Djna.tmpdir", "-Dorg.lwjgl", "-Dio.netty", "--enable-native-access", "-XX:HeapDumpPath"))]
log4j = next(p for p in parts if p.startswith("-Dlog4j.configurationFile"))
index = parts[parts.index("--assetIndex") + 1]
official = ["-Xmx2G", "-XX:+UnlockExperimentalVMOptions", "-XX:+UseG1GC", "-XX:G1NewSizePercent=20", "-XX:G1ReservePercent=20",
            "-XX:MaxGCPauseMillis=50", "-XX:G1HeapRegionSize=32M", "-Dminecraft.launcher.brand=minecraft-launcher"]
game = ["--username", "Bench", "--version", "26.3", "--gameDir", str(D), "--assetsDir", str(M / "assets"), "--assetIndex", index,
        "--uuid", "00000000000000000000000000000000", "--accessToken", "0", "--userType", "legacy", "--versionType", "release"]
join = ["--quickPlaySingleplayer", os.environ["PW_WORLD"]] if "PW_WORLD" in os.environ else []
cmd = [java, *official, *keep, "-cp", cp, log4j, "net.minecraft.client.main.Main", *game, *join, "--width", sys.argv[1], "--height", sys.argv[2]]
for d in ("natives/java", "natives/jna", "natives/lwjgl", "natives/netty"): (D / ".mcl" / d).mkdir(parents=True, exist_ok=True)
if "--dry" in sys.argv: print(" ".join(cmd)); sys.exit()
log = open(Path(__file__).parent / "runs" / "vanilla-game.log", "w")
print("vanilla pid", subprocess.Popen(cmd, cwd=D, stdout=log, stderr=subprocess.STDOUT).pid)
