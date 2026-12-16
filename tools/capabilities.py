"""Resolve portable Framework capability selections and exact revision locks."""
import json
import re
import xml.etree.ElementTree as ET

MANAGED = "managed"
REPOS = {"governance": "Governance", "agentic": "Agentic", "ifx": "Ifx", "lingua": "Lingua"}
RULES = {
    "agentic.module": ("agentic", (), ()),
    "governance.checks": ("governance", (), ()),
    "ifx.archiving": ("ifx", (), ("vc.Ifx.Archiving",)),
    "ifx.archiving.sevenzip": ("ifx", ("ifx.archiving",), ("vc.Ifx.Archiving.SevenZip",)),
    "ifx.runtime": ("ifx", ("ifx.archiving.sevenzip",), ("vc.Ifx",)),
    "ifx.roslyn": ("ifx", ("ifx.roslyn.core", "ifx.roslyn.analyzers",
                           "ifx.roslyn.generators", "ifx.roslyn.code-fixes"), ()),
    "ifx.roslyn.core": ("ifx", (), ("vc.Ifx.Roslyn.Core",)),
    "ifx.roslyn.analyzers": ("ifx", (), ("vc.Ifx.Roslyn.Analyzers",)),
    "ifx.roslyn.generators": ("ifx", (), ("vc.Ifx.Roslyn.Generators",)),
    "ifx.roslyn.code-fixes": ("ifx", (), ("vc.Ifx.Roslyn.CodeFixes",)),
    "lingua.export": ("lingua", (), ()),
}
PACKAGE_VERSION = "0.6.0"
SETTINGS = {"modules": "agentic.module", "ontologies": "lingua.export", "profiles": "lingua.export"}
MODULE_ID = r"[a-z][a-z0-9-]*"
ONTOLOGY_ID = r"Ont(?:\.[A-Za-z][A-Za-z0-9]*)+\.v[0-9]+"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical_selection(capabilities, settings):
    require(isinstance(capabilities, list) and capabilities and
            all(isinstance(key, str) and key in RULES for key in capabilities)
            and len(capabilities) == len(set(capabilities)), "Unknown or repeated capability")
    keys = sorted(capabilities)
    require(isinstance(settings, dict) and
            set(settings) == {name for name, capability in SETTINGS.items() if capability in keys},
            "Missing or incompatible capability settings")
    patterns = {"modules": MODULE_ID, "ontologies": ONTOLOGY_ID, "profiles": r"human|wire"}
    canonical = {}
    for name, values in sorted(settings.items()):
        require(isinstance(values, list) and values and
                all(isinstance(value, str) and re.fullmatch(patterns[name], value) for value in values)
                and len(values) == len(set(values)), f"Invalid or repeated {name}")
        canonical[name] = sorted(values)
    return {"capabilities": keys, "settings": canonical}


def closure(capabilities):
    resolved = set()
    active = set()

    def visit(key):
        require(key not in active, f"Capability dependency cycle: {key}")
        require(key in RULES, f"Unknown capability dependency: {key}")
        if key in resolved:
            return
        active.add(key)
        for dependency in RULES[key][1]:
            visit(dependency)
        active.remove(key)
        resolved.add(key)

    for key in capabilities:
        visit(key)
    return sorted(resolved)


def pins_for(resolved):
    sources = sorted({RULES[key][0] for key in resolved})
    packages = sorted({package for key in resolved for package in RULES[key][2]})
    return sources, packages


def lock(selection, available):
    selected = canonical_selection(selection["capabilities"], selection["settings"])
    resolved = closure(selected["capabilities"])
    sources, packages = pins_for(resolved)
    return {
        "schemaVersion": 2, **selected, "resolved": resolved,
        "repositories": {key: available["repositories"][key] for key in sources},
        "packages": {key: PACKAGE_VERSION for key in packages},
    }


def verify_lock(value):
    require(set(value) == {"schemaVersion", "capabilities", "settings", "resolved", "repositories", "packages"},
            "Unexpected selection lock schema")
    selected = canonical_selection(value["capabilities"], value["settings"])
    require(all(selected[key] == value[key] for key in selected), "Selection is not canonical")
    resolved = closure(selected["capabilities"])
    require(value["resolved"] == resolved, "Missing or incorrect capability dependencies")
    sources, packages = pins_for(resolved)
    require(isinstance(value["repositories"], dict) and set(value["repositories"]) == set(sources),
            "Missing or unexpected selected repository")
    require(isinstance(value["packages"], dict) and set(value["packages"]) == set(packages),
            "Missing or unexpected selected package")
    for name, version in value["packages"].items():
        require(isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?", version),
                f"Invalid {name} package version")
    return value


def verify_assets(checkouts, value):
    settings = value["settings"]
    if "agentic" in value["repositories"]:
        modules = checkouts / "agentic/.agents/modules"
        roles = json.loads((modules / "catalog.json").read_bytes())["roles"]
        names = {item["module"] for item in roles.values()}
        names.update(name for item in roles.values() for name in item.get("specialties", {}).values())
        for module in settings["modules"]:
            require(module in names and (modules / module / "MODULE.md").is_file(),
                    f"Unknown or unavailable Agentic module: {module}")
    if "governance" in value["repositories"]:
        require((checkouts / "governance/tools/check_instructions.py").is_file(),
                "Missing standalone Governance checks")
    if "ifx" in value["repositories"]:
        ifx = checkouts / "ifx"
        versions = ET.parse(ifx / "Directory.Build.props")
        version = versions.findtext(".//VersionPrefix")
        for package, expected in value["packages"].items():
            project = package.removeprefix("vc.")
            metadata = ET.parse(ifx / f"src/{project}/{project}.csproj")
            require(metadata.findtext(".//PackageId") == package and version == expected,
                    f"Selected Ifx package pin differs from source: {package}")
    if "lingua" in value["repositories"]:
        lingua = checkouts / "lingua"
        require((lingua / "tools/export_spec.py").is_file(), "Missing Lingua exporter")
        for profile in settings["profiles"]:
            require((lingua / f"lexicons/{profile}/v1.yaml").is_file(), f"Missing Lingua profile: {profile}")
        for ontology in settings["ontologies"]:
            require(any(re.search(rf"(?m)^id:\s*{re.escape(ontology)}\s*$", path.read_text(encoding="utf-8"))
                        for path in (lingua / "ontology").glob("**/versions/*.yaml")),
                    f"Unknown or unavailable Lingua ontology: {ontology}")
