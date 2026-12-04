import argparse
import os
from pathlib import Path
import re
import subprocess

from classpath import CORE, game_classpath

SEEDS = (12345, 8675309)
CHECKS = ("fill states", "fill world surface", "fill ocean floor",
          "surface states", "surface world surface", "surface ocean floor")


def on_mains():
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", "(Get-CimInstance Win32_Battery).BatteryStatus"],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip() == "2"


def run(version, count, threads, measure, seeds, server, profile, agent, label, output_root):
    base = output_root / ("worldgen-server" if server else "worldgen") / version
    if label:
        base /= label
    base.mkdir(parents=True, exist_ok=True)
    jdk = Path(os.environ.get("JAVA_HOME") or
               Path(os.environ["APPDATA"]) / "PrismLauncher/java/java-runtime-epsilon") / "bin"
    classpath = game_classpath(version)
    sources = [CORE / "test/runtime/WorldgenCheck.java"]
    if server:
        sources.append(CORE / "test/runtime/WorldgenServerCheck.java")
    subprocess.run([jdk / "javac.exe", "--release", "25", "-cp", os.pathsep.join(classpath),
                    "-d", base, *sources], check=True)
    success = True
    for seed in seeds:
        outputs = {}
        counters = {}
        for mode in ("off", "on"):
            active = str(mode == "on").lower()
            label = f"{seed}-{mode}"
            outputs[mode] = base / f"{label}.bin"
            log = base / f"{label}.log"
            if measure and not on_mains():
                measure = False
                print("Skipping remaining timing and CPU measurements because BatteryStatus is not 2.", flush=True)
            main = "WorldgenServerCheck" if server else "WorldgenCheck"
            size = [str(count)] if server else [str(count), str(threads)]
            command = [jdk / "java.exe", "-Xmx2g", "-Djava.awt.headless=true",
                       "--enable-native-access=ALL-UNNAMED", f"-javaagent:{agent}",
                       f"-Dnativegen.vanillaJar={classpath[0]}",
                       "-Dpatchwork.core.diagnostics.stderr=true",
                       f"-Dpatchwork.core.worldgen={active}", f"-Dpatchwork.core.worldgen.surface={active}",
                       f"-Dpatchwork.core.worldgen.cacheDir={base / 'dll'}",
                       f"-Dpatchwork.test.worldgen.measure={str(measure).lower()}",
                       "-cp", os.pathsep.join([str(base), *classpath]), f"dev.patchwork.core.test.{main}",
                       version, str(seed), *size, str(outputs[mode])]
            if profile and measure:
                command[1:1] = [
                    "-Dpatchwork.test.worldgen.profile=true",
                    f"-Dpatchwork.test.worldgen.jfr={base / (label + '.jfr')}",
                ]
            if server:
                command[1:1] = [f"-Dmax.bg.threads={threads}"]
            with log.open("wb") as handle:
                result = subprocess.run(command, cwd=base, stdout=handle, stderr=subprocess.STDOUT)
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            if result.returncode:
                print("\n".join(lines[-24:]), flush=True)
                raise SystemExit(f"{version} {label} failed; see {log}")
            counter = next(re.search(r"native_fill=(\d+) native_surface=(\d+)", line)
                           for line in lines if "native_fill=" in line)
            counters[mode] = tuple(map(int, counter.groups()))
            if measure and not on_mains():
                measure = False
                print(f"Skipping {label} timing and CPU measurements because BatteryStatus changed.", flush=True)
            stats = [line for line in lines if "chunks=" in line or measure and ("chunks_per_sec=" in line or "native_cpu_ms/chunk" in line or "stage_profile " in line)]
            print(f"{version} {label} {' '.join(stats)}", flush=True)
        off, on = (outputs[mode].read_bytes() for mode in ("off", "on"))
        checks = CHECKS[3:] if server else CHECKS
        if len(off) != len(on) or len(on) != count * len(checks) * 32:
            raise SystemExit("incomplete chunk output")
        mismatches = {name: sum(
            off[(index * len(checks) + column) * 32:(index * len(checks) + column + 1) * 32]
            != on[(index * len(checks) + column) * 32:(index * len(checks) + column + 1) * 32]
            for index in range(count)) for column, name in enumerate(checks)}
        print(f"{version} seed={seed} mismatches={mismatches}", flush=True)
        native_expected = (count, count) if version == "26.3" else (0, 0)
        native_correct = counters["on"] == native_expected
        if server and version == "26.3":
            native_correct = all(n >= count for n in counters["on"])
        success &= not any(mismatches.values()) and counters["off"] == (0, 0) and native_correct
    return success


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="*", default=("26.2", "26.3"))
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--server", action="store_true", help="use the real server chunk scheduler without listeners")
    parser.add_argument("--profile", action="store_true", help="record server JFR and native stage timings on mains")
    parser.add_argument("--agent", type=Path, default=CORE / "build/patchwork-core.jar")
    parser.add_argument("--label", help="keep this trial's artifacts in a named subdirectory")
    parser.add_argument("--output-root", type=Path, default=CORE / "build/test",
                        help="store generated worlds, DLLs and logs in this directory")
    args = parser.parse_args()
    if args.profile and not args.server:
        parser.error("--profile requires --server")
    if args.count < 1 or args.threads < 1 or any(v not in ("26.2", "26.3") for v in args.versions):
        parser.error("use positive counts and threads and Minecraft 26.2 or 26.3")
    measure = on_mains()
    if not measure:
        print("Skipping timing and CPU measurement because BatteryStatus is not 2.", flush=True)
    if args.label and (Path(args.label).name != args.label or args.label in (".", "..")):
        parser.error("use a single directory name for --label")
    outcomes = [run(v, args.count, args.threads, measure, args.seed or SEEDS, args.server,
                    args.profile, args.agent.resolve(), args.label, args.output_root.resolve())
                for v in args.versions]
    raise SystemExit(0 if all(outcomes) else 1)
