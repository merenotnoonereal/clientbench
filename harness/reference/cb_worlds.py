import hashlib, re, shutil, struct, sys, zipfile, zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import nbt
import worldgen_world

SRC = Path("F:/patchworkclient/java speedup/bench")
CB = SRC / "cb"
NL = chr(10)
VOID = {"crowd": "crowd-world", "npc": "npc-world", "particles": "crowd-world", "entity-stress": "entity-world", "sky": "still-world"}
TERRAIN = {"terrain-flight": "still-world", "terrain-walk": "still-world", "standing-still": "still-world"}
LAND = SRC / "terrain-land"
X0, Z0, STEPS, HOLD = 2800, -8232, 1900, 1800
RULES = ["advance_time false", "advance_weather false", "spawn_mobs false", "spawn_monsters false", "spawn_patrols false", "spawn_phantoms false",
         "spawn_wandering_traders false", "spawn_wardens false", "random_tick_speed 0", "fire_spread_radius_around_player 0"]
PARTICLES = ["flame 12 158 0 5 3 5 0.02 300", "large_smoke 14 158 0 5 3 5 0.02 150", "crit 10 158 0 5 3 5 0.3 300", "enchanted_hit 10 158 0 5 3 5 0.3 200",
             "witch 12 158 0 5 3 5 0.1 200", "end_rod 12 158 0 5 3 5 0.05 100", "dust{color:[1.0,0.2,0.2],scale:1.5} 12 158 0 5 3 5 0 200"]


def put(p, lines):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(NL.join(lines) + NL, encoding="utf8", newline=NL)


def empty_overworld(world):
    f = world / "data/minecraft/world_gen_settings.dat"; r = nbt.read(f.read_bytes())
    layer = {"block": (8, b"minecraft:air"), "height": (3, 1)}
    flat = {"layers": (9, (10, [layer])), "structure_overrides": (9, (0, [])), "biome": (8, b"minecraft:the_void"), "features": (1, 0), "lakes": (1, 0)}
    r["data"][1]["dimensions"][1]["minecraft:overworld"][1]["generator"] = (10, {"type": (8, b"minecraft:flat"), "settings": (10, flat)})
    f.write_bytes(nbt.write(r))


def level(world, scene, spawn=None):
    f = world / "level.dat"; r = nbt.read(f.read_bytes()); d = r["Data"][1]
    d.pop("singleplayer_uuid", None); d.pop("Player", None)
    d["LevelName"] = (8, f"ClientBench {scene}".encode())
    if spawn: d["spawn"][1]["pos"] = (11, spawn)
    f.write_bytes(nbt.write(r))


def heights():
    top = {}
    for cx in range((X0 - 32) // 16, (X0 + STEPS // 2 + 48) // 16 + 1):
        cz = Z0 // 16; raw = (LAND / f"r.{cx >> 5}.{cz >> 5}.mca").read_bytes()
        o = struct.unpack_from(">I", raw, 4 * ((cx & 31) + 32 * (cz & 31)))[0] >> 8; assert o, (cx, cz)
        n = struct.unpack_from(">I", raw, o * 4096)[0]; kind = raw[o * 4096 + 4]; assert kind == 2, kind
        m = nbt.read(zlib.decompress(raw[o * 4096 + 5:o * 4096 + 4 + n]))["Heightmaps"][1]["MOTION_BLOCKING"][1]
        get = lambda i: ((m[i // 7] & (2 ** 64 - 1)) >> (9 * (i % 7))) & 511
        for x in range(16): top[cx * 16 + x] = max(get(((Z0 & 15) + dz) * 16 + x) for dz in range(-3, 4)) - 64
    high = {x: max(top[k] for k in range(x - 8, x + 9)) for x in range(X0 - 8, X0 + STEPS // 2 + 18)}
    return [round(sum(high[X0 + t // 2 + k] for k in range(-8, 9)) / 17 * (1 - t % 2 / 2) + sum(high[X0 + t // 2 + 1 + k] for k in range(-8, 9)) / 17 * (t % 2 / 2) + 1, 2) for t in range(STEPS + 1)]


def build(scene, source):
    w = CB / scene
    if w.exists(): shutil.rmtree(w)
    shutil.copytree(SRC / source, w, ignore=lambda p, names: [n for n in names if n == "session.lock" or n.endswith("_old") or n == "entities"])
    for f in w.rglob("*.mcfunction"):
        put(f, [l for l in f.read_text(encoding="utf8").splitlines() if l.strip() and not l.lstrip().startswith("#")])
    pack = w / "datapacks" / ("entity-stress" if scene == "entity-stress" else "bench-route")
    put(pack / "data/minecraft/tags/function/load.json", ['{"values": ["bench:rules"]}'])
    F = pack / "data/bench/function"
    rejoin = "execute as @a[scores={bench_left=1..}] run function bench:reset"
    put(F / "rules.mcfunction", [f"gamerule minecraft:{r}" for r in RULES] + ["scoreboard objectives add bench_t dummy", "scoreboard objectives add bench_left minecraft.custom:minecraft.leave_game"])
    if scene == "entity-stress":
        t = F.parent.parent / "es/function/tick.mcfunction"
        late = lambda l: (m := re.search(r"#t es_t matches (\d+) ", l)) and int(m[1]) > 220
        put(t, [rejoin, *[l for l in t.read_text(encoding="utf8").splitlines() if not late(l)], "tp @a[tag=es_cam] 0 160 0 -90 10"])
        put(F / "reset.mcfunction", ["scoreboard players reset @s bench_left", "scoreboard players set #t es_t 0", "kill @e[type=!minecraft:player]"])
        [(t.parent / f"spawn_{n}.mcfunction").unlink(missing_ok=True) for n in ("a2000", "b", "c", "d")]
        m = pack / "pack.mcmeta"; m.write_text(m.read_text(encoding="utf8").replace("Patchwork", "ClientBench"), encoding="utf8", newline=NL)
    else:
        camera = {"terrain-flight": ["execute store result storage bench:p x int 1 run scoreboard players get #x bench_t", "function bench:move with storage bench:p"],
                  "terrain-walk": ["execute store result storage bench:p x double 0.5 run scoreboard players get #x bench_t", "execute store result storage bench:p t int 1 run scoreboard players get #t bench_t",
                                   "function bench:height with storage bench:p", "function bench:move with storage bench:p"],
                  "standing-still": [f"tp @a[tag=route] {X0} 160 {Z0} -90 10"],
                  "sky": ["tp @a[tag=route] 0 1000 0 -90 0"]}.get(scene, ["tp @a[tag=route] 0 160 0 -90 10"])
        if scene == "terrain-flight": put(F / "move.mcfunction", [f"$tp @a[tag=route] $(x) 160 {Z0} -90 10"])
        if scene == "terrain-walk":
            put(F / "height.mcfunction", ["$data modify storage bench:p y set from storage bench:p ys[$(t)]"])
            put(F / "move.mcfunction", [f"$tp @a[tag=route] $(x) $(y) {Z0} -90 10"])
            with (F / "rules.mcfunction").open("a", encoding="utf8", newline=NL) as f: f.write("data modify storage bench:p ys set value [" + ",".join(f"{y}d" for y in heights()) + "]" + NL)
        extra = {"crowd": 1, "npc": 1}.get(scene) and ["execute if score #t bench_t matches 55 run kill @e[type=!minecraft:player]", "execute if score #t bench_t matches 60 run function bench:crowd"] or []
        if scene == "particles": extra = [f"particle minecraft:{p} force" for p in PARTICLES]
        if scene not in ("crowd", "npc"): [(F / f"{n}.mcfunction").unlink(missing_ok=True) for n in ("crowd", "count")]
        else: (F / "count.mcfunction").unlink(missing_ok=True)
        put(F / "start.mcfunction", ["time set 6000", "weather clear", "gamemode spectator @s", "tag @s add route", "scoreboard players set #t bench_t 0", "scoreboard players set #h bench_t 0", f"scoreboard players set #x bench_t {X0 * (2 if scene == 'terrain-walk' else 1)}"])
        put(F / "reset.mcfunction", ["scoreboard players reset @s bench_left", "tag @s remove route", "kill @e[type=!minecraft:player]"])
        put(F / "tick.mcfunction", [rejoin, "execute as @a[tag=!route] run function bench:start", *([f"execute if score #h bench_t matches ..{HOLD - 1} run scoreboard players add #h bench_t 1", f"execute if score #h bench_t matches {HOLD}.. if score #t bench_t matches ..{STEPS - 1} run scoreboard players add #x bench_t 1", f"execute if score #h bench_t matches {HOLD}.. if score #t bench_t matches ..{STEPS - 1} run scoreboard players add #t bench_t 1"] if scene.startswith("terrain") else ["scoreboard players add #t bench_t 1"]), *camera, *extra])
    if scene in VOID: empty_overworld(w)
    else:
        (w / "dimensions/minecraft/overworld/region").mkdir(parents=True)
        for f in LAND.glob("*.mca"):
            rx = int(f.name.split(".")[1]) * 512
            if scene != "standing-still" or X0 - 560 < rx + 512 and rx < X0 + 560: shutil.copy(f, w / "dimensions/minecraft/overworld/region")
    level(w, scene, None if scene in VOID else (X0, 160, Z0))
    return w


def main():
    worlds = {n: build(n, src) for n, src in {**TERRAIN, **VOID}.items()}
    worlds["world-generation"] = worldgen_world.build(CB / "world-generation"); level(CB / "world-generation", "world-generation")
    print("built", len(worlds), "worlds in", CB)
    if len(sys.argv) < 2: return
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); sums = []
    for scene, w in worlds.items():
        z = out / f"clientbench-{scene}-26.3.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for f in sorted(w.rglob("*")):
                if not f.is_file(): continue
                b = f.read_bytes()
                if f.suffix in (".mcfunction", ".json", ".mcmeta") and re.search(rb"(?i)patchwork|users[\\/]", b): sys.exit(f"private text in {f}")
                zf.writestr(f"clientbench-{scene}/" + f.relative_to(w).as_posix(), b)
        sums.append(f"{hashlib.sha256(z.read_bytes()).hexdigest()}  {z.name}"); print(z.name, round(z.stat().st_size / 1e6, 1), "MB")
    (out / "SHA256SUMS.txt").write_text(NL.join(sums) + NL, encoding="utf8", newline=NL)


if __name__ == "__main__":
    main()
