import ctypes, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
H = Path(__file__).parent; OUT = H / "runs"; label, scene = sys.argv[1:3]
BENCH = Path(r"F:\patchworkclient\java speedup\bench")
SAVE = Path(os.environ["APPDATA"]) / "mcl/instances/ClientBench/saves/bench-scene"
WORLDS = {"particles": "crowd-world", "crowd": "crowd-world", "npc": "npc-world", "entity": "entity-world", "ground": "ground-world-pregen", "worldgen": "worldgen-world"}
PARTICLES = """scoreboard objectives add bench_t dummy
execute as @a[tag=!route] run time set 6000
execute as @a[tag=!route] run weather clear
execute as @a[tag=!route] run gamemode spectator @s
execute as @a[tag=!route] run tp @s 0 160 0 -90 10
tag @a[tag=!route] add route
particle minecraft:flame 12 158 0 5 3 5 0.02 300 force
particle minecraft:large_smoke 14 158 0 5 3 5 0.02 150 force
particle minecraft:crit 10 158 0 5 3 5 0.3 300 force
particle minecraft:enchanted_hit 10 158 0 5 3 5 0.3 200 force
particle minecraft:witch 12 158 0 5 3 5 0.1 200 force
particle minecraft:end_rod 12 158 0 5 3 5 0.05 100 force
particle minecraft:dust{color:[1.0,0.2,0.2],scale:1.5} 12 158 0 5 3 5 0 200 force
"""
frames = OUT / f"{label}.frames.txt"
if frames.exists(): sys.exit(f"{label} already exists")
JAVA = re.search(r'^JAVA\s*=.*$', (H / "runner.py").read_text(encoding="utf8"), re.M)[0]
ns = {"Path": Path, "os": os}; exec(JAVA, ns)
NOWIN = 0x08000000
ps = lambda *a: subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *a], capture_output=True, text=True, creationflags=NOWIN).stdout.strip()

busy = OUT / ".busy"; busy.touch(); ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)
pid = None
try:
    if SAVE.exists(): shutil.rmtree(SAVE)
    shutil.copytree(BENCH / WORLDS[scene], SAVE, ignore=shutil.ignore_patterns("session.lock"))
    if scene == "particles": (SAVE / "datapacks/bench-route/data/bench/function/tick.mcfunction").write_text(PARTICLES, encoding="utf8")
    r = subprocess.run([sys.executable, "-B", "-I", str(H / "launch_patchwork.py"), "2560", "1369"], capture_output=True, text=True, env={**os.environ, "PW_WORLD": "bench-scene"})
    pid = re.search(r"pid (\d+)", r.stdout); assert pid, r.stdout + r.stderr
    pid = pid[1]; log = OUT / "patchwork-game.log"
    for _ in range(180):
        time.sleep(1)
        if "joined the game" in log.read_text(encoding="utf8", errors="replace"): break
    else: sys.exit("never joined the world")
    print(ps("-File", str(H / "focus.ps1"), "-id", pid))
    if scene == "worldgen":
        for _ in range(500):
            time.sleep(1); txt = log.read_text(encoding="utf8", errors="replace")
            if "World generation finished" in txt: break
        res = list(dict.fromkeys(re.findall("World generation (?:warm-up|run)[^<]*? ms[)]", txt))); print(*res, sep=chr(10))
        (OUT / f"{label}.worldgen.txt").write_text(chr(10).join(res)); sys.exit(0 if len(res) == 6 else 1)
    if os.environ.get("PW_CAPTURE") == "presentmon":
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(H / "measure.ps1"), "-Label", label, "-Id", pid, "-Now", "-Out", str(OUT / "presentmon")], capture_output=True, text=True, creationflags=NOWIN)
        print(r.stdout.strip(), r.stderr.strip()[-300:]); print(ps("-File", str(H / "shot.ps1"), "-id", pid, "-out", str(OUT / f"{label}.png"))); sys.exit(r.returncode)
    r = subprocess.run([str(ns["JAVA"]), "-cp", str(H / "sampler"), "Attach", pid, str(H / "sampler/hubagent.jar"), str(frames)], capture_output=True, text=True, creationflags=NOWIN)
    t = time.time(); print("sampler", r.stdout.strip() or r.stderr.strip()[-300:])
    (OUT / f"{label}.json").write_text(json.dumps({"loops": [t + 25 - 17], "end": 0}))
    time.sleep(60); print(ps("-File", str(H / "shot.ps1"), "-id", pid, "-out", str(OUT / f"{label}.png")))
    time.sleep(max(0, t + 87 - time.time()))
finally:
    if pid:
        print(ps("-c", f"$p=Get-Process -Id {pid} -EA SilentlyContinue; if($p){{[void]$p.CloseMainWindow(); if($p.WaitForExit(60000)){{'closed'}}else{{$p.Kill();'had to force close'}}}}"))
    shutil.copy(OUT / "patchwork-game.log", OUT / f"{label}-game.log")
    busy.unlink(missing_ok=True)
