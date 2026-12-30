"""Verify the installable JARs produced by the repository's Gradle build."""

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import tomllib
from zipfile import BadZipFile, ZipFile


MOD_ID = "easy-freecam"
COMMON_MIXINS = ("easy-freecam.mixins.json", "easy-freecam.client.mixins.json")
# The common config is intentionally empty in the current Freecam build.
OPTIONALLY_EMPTY_MIXINS = ("easy-freecam.mixins.json",)
METADATA = {
    "fabric": "fabric.mod.json",
    "quilt": "quilt.mod.json",
    "neoforge": "META-INF/neoforge.mods.toml",
}
VERSION = r"[0-9]+(?:\.[0-9]+)*(?:[-+][0-9A-Za-z]+(?:[.+-][0-9A-Za-z]+)*)?"
RELEASE = r"[0-9]+(?:\.[0-9]+)*"
CLASS = r"[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expect(actual, expected, field):
    require(type(actual) is type(expected) and actual == expected,
            f"{field}: expected {expected!r}, found {actual!r}")


def read_properties():
    keys = {"archives_base_name", "mod_version", "minecraft_version", "minecraft_dependency",
            "minecraft_version_range", "loader_dependency", "quilt_loader_dependency",
            "neoforge_version", "elib_version"}

    properties = {}
    for line in Path("gradle.properties").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        key = key.strip()
        if key in keys:
            require(key not in properties, f"Duplicate Gradle property {key}")
            properties[key] = value.strip()
    require(properties.keys() == keys,
            f"Missing Gradle properties: {', '.join(sorted(keys - properties.keys()))}")
    expected_patterns = {
        "archives_base_name": r"[A-Za-z0-9_][A-Za-z0-9_.-]*",
        "mod_version": VERSION,
        "minecraft_version": VERSION,
        "loader_dependency": rf">={VERSION}",
        "quilt_loader_dependency": rf">={VERSION}",
        "neoforge_version": VERSION,
        "elib_version": VERSION,
    }
    for key, pattern in expected_patterns.items():
        require(re.fullmatch(pattern, properties[key]), f"Invalid {key}: {properties[key]!r}")

    game_version = properties["minecraft_version"]
    require(properties["minecraft_dependency"] in (game_version, f"={game_version}", f"~{game_version}"),
            f"Fabric/Quilt Minecraft restriction must target {game_version}")
    # NeoForge deliberately targets its own Minecraft version. Validate the
    # Maven range without assuming it matches Fabric/Quilt's build target.
    validate_neo_minecraft_range(properties["minecraft_version_range"])
    return properties


def validate_neo_minecraft_range(version_range):
    if re.fullmatch(rf"\[{RELEASE}\]", version_range):
        return
    interval = re.fullmatch(rf"(\[|\()({RELEASE})?,({RELEASE})?(\]|\))", version_range)
    require(interval and (interval[2] or interval[3])
            and (interval[2] or interval[1] == "(") and (interval[3] or interval[4] == ")"),
            f"Invalid or unsupported NeoForge Minecraft range: {version_range!r}")
    if interval[2] and interval[3]:
        lower = tuple(map(int, interval[2].split(".")))
        upper = tuple(map(int, interval[3].split(".")))
        width = max(len(lower), len(upper))
        lower += (0,) * (width - len(lower))
        upper += (0,) * (width - len(upper))
        require(lower < upper or (lower == upper and interval[1] == "[" and interval[4] == "]"),
                f"Empty or reversed NeoForge Minecraft range: {version_range!r}")


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate metadata key {key!r}")
        result[key] = value
    return result


def read_json(jar, name):
    data = json.loads(jar.read(name).decode("utf-8"), object_pairs_hook=unique_mapping)
    require(isinstance(data, dict), f"{name}: expected a JSON object")
    return data


def validate_class(jar, name):
    require(isinstance(name, str) and re.fullmatch(CLASS, name), f"Invalid class name: {name!r}")
    entry = name.replace(".", "/") + ".class"
    with jar.open(entry) as class_file:
        require(class_file.read(4) == bytes.fromhex("cafebabe"), f"Invalid class file: {entry}")


def validate_mixins(jar, names, expected):
    require(isinstance(names, list) and all(isinstance(name, str) for name in names),
            "Mixin declarations must be a list of configuration filenames")
    expect(sorted(names), sorted(expected), "Declared Mixin configurations")
    for name in names:
        config = read_json(jar, name)
        expect(config["required"], True, f"{name} required")
        expect(config["compatibilityLevel"], "JAVA_25", f"{name} compatibility level")
        expect(config["injectors"]["defaultRequire"], 1, f"{name} defaultRequire")
        minimum = config["minVersion"]
        require(isinstance(minimum, str) and re.fullmatch(VERSION, minimum),
                f"{name}: invalid minimum Mixin version {minimum!r}")
        package = config["package"]
        require(isinstance(package, str) and re.fullmatch(CLASS, package),
                f"{name}: invalid package {package!r}")
        classes = []
        for side in ("mixins", "client", "server"):
            group = config.get(side, [])
            require(isinstance(group, list) and all(isinstance(item, str) and item for item in group),
                    f"{name}: {side} must be a list of class names")
            classes.extend(group)
        require(classes or name in OPTIONALLY_EMPTY_MIXINS, f"{name}: no Mixin classes")
        require(len(classes) == len(set(classes)), f"{name}: duplicate Mixin classes")
        for mixin in classes:
            validate_class(jar, f"{package}.{mixin}")


def required_dependencies(loader, properties):
    elib = properties["elib_version"]
    if loader == "fabric":
        return {"fabricloader": properties["loader_dependency"], "fabric-api": "*",
                "minecraft": properties["minecraft_dependency"], "java": ">=25", "elib": f">={elib}"}
    if loader == "quilt":
        return {"quilt_loader": properties["quilt_loader_dependency"],
                "minecraft": properties["minecraft_dependency"], "java": ">=25", "elib": f">={elib}"}
    if loader == "neoforge":
        return {"neoforge": f"[{properties['neoforge_version']},)",
                "minecraft": properties["minecraft_version_range"], "elib": f"[{elib},)"}
    raise ValueError(f"Unknown loader: {loader}")


def validate_fabric(jar, properties):
    data = read_json(jar, METADATA["fabric"])
    expect(data["schemaVersion"], 1, "Fabric schema version")
    expect(data["id"], MOD_ID, "Fabric mod ID")
    expect(data["version"], properties["mod_version"], "Fabric mod version")
    expect(data["environment"], "client", "Fabric environment")
    required = required_dependencies("fabric", properties)
    expect(data["depends"], required, "Fabric required dependencies")
    declarations = data["mixins"]
    require(isinstance(declarations, list), "Fabric mixins must be a list")
    names = []
    for declaration in declarations:
        if isinstance(declaration, dict):
            expect(declaration.get("environment"), "client", "Fabric Mixin environment")
            names.append(declaration["config"])
        else:
            names.append(declaration)
    validate_mixins(jar, names, COMMON_MIXINS)
    return required["minecraft"]


def validate_quilt(jar, properties):
    data = read_json(jar, METADATA["quilt"])
    expect(data["schema_version"], 1, "Quilt schema version")
    mod = data["quilt_loader"]
    expect(mod["id"], MOD_ID, "Quilt mod ID")
    expect(mod["version"], properties["mod_version"], "Quilt mod version")
    expect(data["minecraft"]["environment"], "client", "Quilt environment")
    required = required_dependencies("quilt", properties)
    dependencies = mod["depends"]
    require(isinstance(dependencies, list), "Quilt depends must be a list")
    expected = [{"id": name, "versions": version} for name, version in required.items()]
    expect(sorted(dependencies, key=lambda dependency: dependency["id"]),
           sorted(expected, key=lambda dependency: dependency["id"]), "Quilt required dependencies")
    validate_mixins(jar, data["mixin"], (*COMMON_MIXINS, f"{MOD_ID}.quilt.mixins.json"))
    return required["minecraft"]


def validate_neoforge(jar, properties):
    data = tomllib.loads(jar.read(METADATA["neoforge"]).decode("utf-8"))
    mod_id = MOD_ID.replace("-", "_")
    mods = data["mods"]
    require(isinstance(mods, list) and len(mods) == 1, "NeoForge JAR must declare exactly one mod")
    expect(mods[0]["modId"], mod_id, "NeoForge mod ID")
    expect(mods[0]["version"], properties["mod_version"], "NeoForge mod version")
    expect(data["features"][mod_id]["javaVersion"], "[25,)", "NeoForge Java version")
    required = required_dependencies("neoforge", properties)
    dependencies = data["dependencies"][mod_id]
    require(isinstance(dependencies, list), "NeoForge dependencies must be a list")
    actual = unique_mapping((dependency["modId"], dependency) for dependency in dependencies)
    for name, version in required.items():
        expect(actual[name]["type"], "required", f"NeoForge {name} dependency type")
        expect(actual[name]["versionRange"], version, f"NeoForge {name} dependency range")
        expect(actual[name]["side"], "CLIENT", f"NeoForge {name} dependency side")
    expect(sorted(name for name, spec in actual.items() if spec["type"] == "required"),
           sorted(required), "NeoForge required dependency IDs")
    declarations = data["mixins"]
    require(isinstance(declarations, list), "NeoForge mixins must be a list")
    validate_mixins(jar, [declaration["config"] for declaration in declarations], COMMON_MIXINS)
    return required["minecraft"]


def validate_jar(path, loader, properties):
    validators = {"fabric": validate_fabric, "quilt": validate_quilt, "neoforge": validate_neoforge}
    with ZipFile(path) as jar:
        entries = jar.namelist()
        require(len(entries) == len(set(entries)), "JAR contains duplicate entries")
        expect(jar.testzip(), None, "Corrupt JAR entry")
        expect(set(entries) & set(METADATA.values()), {METADATA[loader]}, "Loader metadata files")
        if loader in ("fabric", "quilt"):
            manifest = jar.read("META-INF/MANIFEST.MF").decode("utf-8").splitlines()
            mappings = [line for line in manifest if line.startswith("Fabric-Mapping-Namespace:")]
            expect(mappings, ["Fabric-Mapping-Namespace: official"], "Installable mapping namespace")
        return validators[loader](jar, properties)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Write the Markdown validation report to this file")
    args = parser.parse_args()
    rows = ["### Installable JARs", "",
            "| Loader | JAR | Declared Minecraft range | Validation | SHA-256 |",
            "| --- | --- | --- | --- | --- |"]
    notes = []
    try:
        properties = read_properties()
    except (OSError, ValueError) as error:
        print(f"Invalid Gradle metadata: {error}", file=sys.stderr)
        return 1

    for loader in METADATA:
        # Select the exact Gradle jar output. A sources, Javadoc, or development
        # classifier must never be selected as a substitute for this file.
        path = Path(loader, "build", "libs",
                    f"{properties['archives_base_name']}-{properties['mod_version']}-{loader}.jar")
        digest, minecraft, verdict = "—", "—", "Passed"
        try:
            with path.open("rb") as jar_file:
                digest = f"`{hashlib.file_digest(jar_file, 'sha256').hexdigest()}`"
            minecraft = f"`{validate_jar(path, loader, properties)}`"
        except (BadZipFile, OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            verdict = "Failed"
            message = " ".join(str(error).split())
            print(f"{path}: {message}", file=sys.stderr)
            notes.append(f"- **{loader}** {html.escape(message)}")
        rows.append(f"| {loader} | `{path.name}` | {minecraft} | {verdict} | {digest} |")
    report = "\n".join([*rows, "", *notes, ""])
    if args.report:
        args.report.write_text(report, encoding="utf-8")
    print(report)
    return int(bool(notes))


if __name__ == "__main__":
    sys.exit(main())
