import shutil
from pathlib import Path

B = Path("F:/patchworkclient/java speedup/bench")
RUNS, SIDE = 5, 32
RULES = ["advance_time false", "advance_weather false", "spawn_mobs false", "random_tick_speed 0"]


def build(W):
    if W.exists(): shutil.rmtree(W)
    shutil.copytree(B / "still-world", W, ignore=shutil.ignore_patterns("session.lock", "*_old"))
    F = W / "datapacks/bench-route/data/bench/function"
    w = lambda n, l: (F / f"{n}.mcfunction").write_text("\n".join(l) + "\n", encoding="utf8", newline="\n")
    (F.parent.parent / "minecraft/tags/function/load.json").write_text('{"values": ["bench:rules"]}\n', encoding="utf8", newline="\n")
    w("rules", [f"gamerule minecraft:{r}" for r in RULES] + ["scoreboard objectives add bench_g dummy", "scoreboard objectives add bench_left minecraft.custom:minecraft.leave_game"])
    w("start", ["gamemode spectator @s", "stopwatch create bench:gen", "scoreboard players set #run bench_g -1", "scoreboard players set #wait bench_g 600", "tag @s add route"])
    tick = ["execute as @a[tag=!route] run function bench:start",
            "execute in minecraft:the_end run tp @a[tag=route] 550 300 0 -90 -90",
            'execute as @a[scores={bench_left=1..}] run tellraw @s "This world has already been used. Delete it and unzip a fresh copy."',
            "execute as @a[scores={bench_left=1..}] run scoreboard players set #wait bench_g -2",
            "execute as @a[scores={bench_left=1..}] run forceload remove all",
            "scoreboard players reset @a[scores={bench_left=1..}] bench_left",
            "execute if score #wait bench_g matches 1.. run scoreboard players remove #wait bench_g 1",
            "execute if score #wait bench_g matches 0 run function bench:next"]
    for r in range(RUNS + 1):
        x0 = 10000 // 16 + r * 100
        tick.append(f"execute if score #run bench_g matches {r} if score #wait bench_g matches -1 run function bench:check{r}")
        w(f"start{r}", ["stopwatch restart bench:gen", *[f"forceload add {(x0 + i) * 16} {j * 16} {(x0 + i + 15) * 16} {(j + 15) * 16}" for i in range(0, SIDE, 16) for j in range(0, SIDE, 16)]])
        w(f"check{r}", ["scoreboard players set #rows bench_g 0",
                        *["execute " + " ".join(f"if loaded {(x0 + i) * 16} 0 {j * 16}" for j in range(SIDE)) + " run scoreboard players add #rows bench_g 1" for i in range(SIDE)],
                        f"execute if score #rows bench_g matches {SIDE} run function bench:end{r}"])
        name = "warm-up" if r == 0 else f"run {r} of {RUNS}"
        w(f"end{r}", ["execute store result score #ms bench_g run stopwatch query bench:gen 1000",
                      f"scoreboard players set #rate bench_g {SIDE * SIDE * 10000}",
                      "scoreboard players operation #rate bench_g /= #ms bench_g",
                      "scoreboard players set #ten bench_g 10",
                      "scoreboard players operation #whole bench_g = #rate bench_g", "scoreboard players operation #whole bench_g /= #ten bench_g",
                      "scoreboard players operation #part bench_g = #rate bench_g", "scoreboard players operation #part bench_g %= #ten bench_g",
                      'tellraw @a ["World generation ' + name + ': ",{score:{name:"#whole",objective:"bench_g"}},".",{score:{name:"#part",objective:"bench_g"}}," chunks per second (",{score:{name:"#ms",objective:"bench_g"}}," ms)"]',
                      "forceload remove all",
                      *(["scoreboard players set #wait bench_g 100"] if r < RUNS else ['tellraw @a "World generation finished"', "scoreboard players set #wait bench_g -2"])])
    w("next", ["scoreboard players add #run bench_g 1", "scoreboard players set #wait bench_g -1",
               *[f"execute if score #run bench_g matches {r} run function bench:start{r}" for r in range(RUNS + 1)]])
    w("tick", tick)
    return W
