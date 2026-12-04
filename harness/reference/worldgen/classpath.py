
import argparse
import json
import os
from pathlib import Path

CORE = Path(__file__).resolve().parent
ROAMING = Path(os.environ.get("APPDATA", ""))
PRISM = ROAMING / "PrismLauncher"
HOMES = (ROAMING / "mcl", ROAMING / ".minecraft", PRISM)


def cached(paths):
    for path in paths:
        if path.is_file():
            return str(path.resolve())
    raise SystemExit(f"Missing cached input: {paths[0]}. Set PATCHWORK_GAME_CLASSPATH to a local game classpath.")


def version_metadata(version):
    return Path(cached([home / f"versions/{version}/{version}.json" for home in HOMES]))


def version_override(name, version):
    return os.environ.get(f"{name}_{version.replace('.', '_')}") or (
        os.environ.get(name) if version == "26.3" else None
    )


def game_classpath(version="26.3"):
    override = version_override("PATCHWORK_GAME_CLASSPATH", version)
    if override:
        return override.split(os.pathsep)
    vanilla = cached([*(home / f"versions/{version}/{version}.jar" for home in HOMES),
                      PRISM / f"libraries/com/mojang/minecraft/{version}/minecraft-{version}-client.jar"])
    metadata = json.loads(version_metadata(version).read_text(encoding="utf-8"))
    result = [vanilla]
    for library in metadata["libraries"]:
        artifact = library.get("downloads", {}).get("artifact", {}).get("path")
        if not artifact or "-natives-" in artifact:
            continue
        if any(rule.get("os", {}).get("name", "windows") != "windows"
               for rule in library.get("rules", []) if rule["action"] == "allow"):
            continue
        result.append(cached([home / "libraries" / artifact for home in HOMES]))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?", default="26.3")
    parser.add_argument("--vanilla", action="store_true")
    args = parser.parse_args()
    paths = game_classpath(args.version)
    print(paths[0] if args.vanilla else os.pathsep.join(paths))
