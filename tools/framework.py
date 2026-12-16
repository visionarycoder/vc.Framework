"""Stage a suite or invoke its protected deployment. Python 3.10+."""
import argparse
from contextlib import closing
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import uuid

# Isolated Python omits the script directory. Load modules from this tool only.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import capabilities

ROOT = Path(__file__).resolve().parents[1]
LOCK = "framework-lock.json"
CONFIG = "framework.json"
INTAKE = "docs/business/intake.json"
WORKFLOW = ".github/workflows/framework.yml"
IGNORE = "/.agentic/local/"
HOST = ("start", "pause", "resume", "restart", "stop", "status")
REPOS = capabilities.REPOS
STAGE = "framework-stage.json"
# Framework-staged guidance, workflow and hook files. Must match the templates() keys.
STAGING = frozenset({WORKFLOW, ".githooks/pre-commit", ".githooks/pre-push", "AGENTS.md",
                     "docs/design/README.md", "docs/plan/status.md", "docs/business/ontology.md"})


def require(condition, message):
    if not condition:
        raise ValueError(message)


class PinMismatchError(ValueError):
    """Suite lock drifted from the baseline; carries the machine-readable drift signal (GOV-04)."""

    def __init__(self, drift):
        self.drift = drift
        super().__init__("Pin mismatch. Review upgrade first")


def encode(data):
    return (json.dumps(data, indent=2) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file(root, name):
    path = root / name
    require(path.resolve() == path, f"Indirect path refused: {name}")
    return path


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "Duplicate configuration key")
    return dict(pairs)


def manifest(data):
    value = json.loads(data, object_pairs_hook=unique)
    pins = value["repositories"]
    if value["schemaVersion"] == 2:
        capabilities.verify_lock(value)
    else:
        require(value["schemaVersion"] == 1 and pins.keys() == REPOS.keys(), "Unexpected lock schema")
    for key, pin in pins.items():
        require(pin["repository"] == f"visionarycoder/vc.{REPOS[key]}" and
                re.fullmatch("[0-9a-f]{40}", pin["revision"]), f"Invalid {key} pin")
    return value


def hydrate_git(folder, *args):
    inherited_paths = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
                       "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_QUARANTINE_PATH", "GIT_SHALLOW_FILE")
    env = {key: value for key, value in os.environ.items()
           if key not in inherited_paths and not key.startswith("VC_RUNTIME_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, env=env)
    require(result.returncode == 0, result.stderr.strip() or f"Git {args[0]} failed in {folder}")
    return result.stdout.strip()


def verify_hydrated_checkout(path, revision):
    checkout_root = hydrate_git(path, "rev-parse", "--show-toplevel")
    require(checkout_root and Path(checkout_root).resolve() == path, f"{path} is not a checkout root")
    actual = hydrate_git(path, "rev-parse", "HEAD")
    require(actual == revision, f"{path} is at {actual}; expected {revision}. Choose a new checkout directory.")
    require(not hydrate_git(path, "status", "--porcelain", "--untracked-files=normal"),
            f"{path} has local changes. Choose a new checkout directory.")


def hydrate(checkouts, suite, *, use_suite_lock=False):
    suite_lock = file(suite, LOCK)
    if use_suite_lock:
        require(suite_lock.is_file(), f"Missing suite lock: {suite_lock}")
    target = (suite_lock if use_suite_lock else ROOT / LOCK).read_bytes()
    baseline = manifest(target)
    if not use_suite_lock and suite_lock.exists():
        require(manifest(suite_lock.read_bytes()) == baseline,
                "Suite lock differs from this Framework release. Invoke the suite's adopted Framework release.")
    checkouts.mkdir(parents=True, exist_ok=True)
    sources = {}
    for key, pin in baseline["repositories"].items():
        path = file(checkouts, key)
        expected = pin["revision"]
        if path.exists():
            require(path.is_dir(), f"{path} is not a checkout directory")
            verify_hydrated_checkout(path, expected)
        else:
            with tempfile.TemporaryDirectory(prefix=f".{key}-", dir=checkouts) as temp:
                staged = Path(temp) / "checkout"
                staged.mkdir()
                hydrate_git(staged, "init", "--quiet")
                hydrate_git(staged, "remote", "add", "origin", f"https://github.com/{pin['repository']}.git")
                hydrate_git(staged, "fetch", "--no-tags", "--depth=1", "origin", expected)
                hydrate_git(staged, "checkout", "--quiet", "--detach", expected)
                verify_hydrated_checkout(staged, expected)
                require(not path.exists(), f"{path} appeared during checkout. Retry to verify it.")
                staged.rename(path)
        sources[key] = {"path": str(path), "revision": expected}
    if baseline["schemaVersion"] == 2:
        capabilities.verify_assets(checkouts, baseline)
    return {"lockSha256": digest(target), "checkouts": sources}


def config(data):
    c = json.loads(data, object_pairs_hook=unique)
    base_keys = {"schemaVersion", "suiteId", "name", "technology"}
    if c["schemaVersion"] == 2:
        require(set(c) == base_keys | {"selection"}, "Unexpected selected configuration schema")
        require(c["selection"] == capabilities.canonical_selection(
            c["selection"]["capabilities"], c["selection"]["settings"]), "Selection is not canonical")
    require((c["schemaVersion"] == 2 or (set(c) == base_keys and c["schemaVersion"] == 1))
            and str(uuid.UUID(c["suiteId"])) == c["suiteId"] and uuid.UUID(c["suiteId"]).int
            and re.fullmatch("[A-Za-z0-9][A-Za-z0-9.-]{0,99}", c["name"]), "Invalid suite identity")
    tech = c["technology"]
    clients = tech.get("clients", [])
    version = tech.get("dotnet", 1)
    require(tech.keys() <= {"clients", "dotnet", "orchestration"} and type(version) is int
            and version > 0 and isinstance(clients, list) and len(set(clients)) == len(clients)
            and all(isinstance(x, str) and x.strip() for x in [*clients, tech.get("orchestration", "-")]),
            "Invalid technology selection")
    return c


def inventory(root):
    folder = file(root, "docs/business/requirements")
    return {"schemaVersion": 1, "inputs": [
        {"path": p.relative_to(root).as_posix(), "sha256": digest(file(root, p).read_bytes()),
         "classification": "original-input"}
        for p in sorted(folder.rglob("*.md")) if p.is_file()]}


def revision():
    stamp = ROOT / "revision.txt"
    rev = stamp.read_text().strip() if stamp.exists() else subprocess.check_output(
        ["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    require(re.fullmatch("[0-9a-f]{40}", rev), "Missing framework revision")
    return rev


def templates(name, governance_revision):
    guidance = f"https://github.com/visionarycoder/vc.Governance/blob/{governance_revision}/docs"
    standard = f"{guidance}/implementation-standards/verification-and-delivery/documentation-standards.md"
    design = f"{guidance}/the-method/system-design/system-design.md"
    today = date.today().isoformat()

    def draft(title, address, owner, text):
        return (f"---\ntitle: {title}\naddress: {address}\nowner: agent/{owner}\n"
                f"status: draft\nversion: 0.1.0\nlast_updated: {today}\n---\n\n# {title}\n\n{text}\n").encode()

    return {
        "AGENTS.md": draft(f"{name} agent entry", "suite/instructions", "pm",
            "Read [the suite configuration](framework.json), [adopted revisions](framework-lock.json), "
            "[design index](docs/design/README.md) and [work status](docs/plan/status.md). "
            "Use the pinned Governance workflow and Agentic procedures. Keep upstream repositories "
            "read-only. Register intake before discovery. Route authorized changes through the Scribe. "
            "Require readiness for dispatch and the planned gate for implementation. "
            "Use Obsidian-style Markdown and update front matter after content edits. Follow the adopted "
            f"[Markdown standard]({standard}#markdown-and-front-matter)."),
        "docs/design/README.md": draft(f"{name} design", "suite/design", "sa",
            "Register approved system interactions, component contracts, verification plans and "
            "architecture decisions here with stable addresses, owners and revisions. "
            "Every System Design includes Mermaid diagrams of component boundaries and interactions. "
            "Write activity diagrams as Mermaid flowcharts. Follow the adopted "
            f"[System Design diagram guidance]({design}#diagramming) and "
            f"[activity diagram standard]({standard}#activity-diagrams)."),
        "docs/plan/status.md": draft(f"{name} work status", "suite/plan/status", "pm",
            "Initialization staged. The PM registers [requirements intake](../business/intake.json) "
            "and ontology discovery separately. Record the work system and readiness receipt here through the Scribe."),
        "docs/business/ontology.md": draft(f"{name} ontology", "suite/business/ontology", "po",
            "The Product Owner approves terms after discovery. See [intake](intake.json)."),
        WORKFLOW: (ROOT / "templates/framework.yml").read_text().replace("FRAMEWORK_REVISION", revision()).encode(),
        ".githooks/pre-commit": (ROOT / "templates/githooks/pre-commit").read_bytes(),
        ".githooks/pre-push": (ROOT / "templates/githooks/pre-push").read_bytes()
    }


def available_selection():
    return manifest((ROOT / "compatibility-lock.json").read_bytes())


def selected_mode(root):
    for name in (CONFIG, LOCK):
        path = root / name
        if path.is_symlink() or not path.is_file():
            continue
        try:
            value = json.loads(path.read_bytes())
        except (ValueError, OSError):
            continue
        if isinstance(value, dict) and value.get("schemaVersion") == 2:
            return True
    return False


def selection_from_args(args):
    if not args.select or args.select == [capabilities.MANAGED]:
        require(not (args.module or args.ontology or args.profile), "Select a capability before adding settings")
        return None
    settings = {}
    for key, values in (("modules", args.module), ("ontologies", args.ontology), ("profiles", args.profile)):
        if values:
            settings[key] = values
    return capabilities.canonical_selection(args.select, settings)


def selected_adoption(args, root, c, cfg, lock, requested):
    init = args.command == "init"
    settings = c["selection"]
    require(not requested or requested == settings, "Review the adopted selection before changing it")
    target = encode(capabilities.lock(settings, available_selection()))
    if not cfg.exists():
        require(init, "Suite not initialized")
        require(not lock.exists() or lock.read_bytes() == target, "Existing lock conflicts with the new selection")
        write(cfg, encode(c))
    if not lock.exists():
        require(init, "Missing adopted capability lock; retry the original init if it was interrupted")
        write(lock, target)
    old = lock.read_bytes()
    adopted = manifest(old)
    require(adopted["schemaVersion"] == 2 and
            all(adopted[key] == settings[key] for key in ("capabilities", "settings")),
            "Configuration differs from the adopted capability lock")
    if args.command == "upgrade":
        return upgrade_selection(args, root, c, lock, old, target)
    checkouts = args.checkouts.resolve() if args.checkouts else None
    if checkouts:
        verify_selected_sources(checkouts, adopted)
    return {"suiteId": c["suiteId"], "structure": "valid", "validationScope": "capability-selection",
            "lockSha256": digest(old), "selection": settings, "repositories": adopted["repositories"],
            "packages": adopted["packages"], "verifiedSources": checkouts is not None}


def verify_selected_sources(checkouts, adopted):
    for key, pin in adopted["repositories"].items():
        verify_hydrated_checkout(file(checkouts, key), pin["revision"])
    capabilities.verify_assets(checkouts, adopted)


def upgrade_selection(args, root, config_value, lock, old, target):
    change = {"suiteId": config_value["suiteId"], "from": digest(old), "to": digest(target)}
    if not args.apply or old == target:
        return change
    require(args.input and not args.input.resolve().is_relative_to(root), "External decision required")
    decision = json.loads(args.input.read_bytes(), object_pairs_hook=unique)
    require(all(decision[k] == value for k, value in change.items()) and
            re.fullmatch(r"[a-zA-Z0-9./-]+@[1-9][0-9]*", decision["decision"]), "Decision mismatch")
    archive = file(root, "docs/plan/upgrades/" + change["from"] + ".json")
    record = encode({**change, "decision": decision["decision"], "previous": old.decode()})
    require(not archive.exists() or archive.read_bytes() == record, "Conflicting upgrade history")
    write(archive, record)
    require(lock.read_bytes() == old, "Baseline changed during upgrade")
    write(lock, target)
    return {**change, "requalificationRequired": False}


def adopt(args, root):
    lock, cfg = file(root, LOCK), file(root, CONFIG)
    init = args.command == "init"
    require(init or cfg.exists(), "Suite not initialized")
    requested = selection_from_args(args)
    if cfg.exists() or not init:
        c = config(cfg.read_bytes())
        require(not args.name or args.name == c["name"], "Suite name conflicts with existing identity")
    else:
        candidate = dict(schemaVersion=1, suiteId=str(uuid.uuid4()), name=args.name or root.name, technology={})
        if requested:
            candidate.update(schemaVersion=2, selection=requested)
        c = config(encode(candidate))
    if c["schemaVersion"] == 2:
        require(args.select != [capabilities.MANAGED], "Protected adoption requires a separate approved migration")
        return selected_adoption(args, root, c, cfg, lock, requested)
    require(requested is None, "A managed suite requires an approved migration before selecting standalone capabilities")
    target = (ROOT / LOCK).read_bytes()
    pins = manifest(target)
    files = templates(c["name"], pins["repositories"]["governance"]["revision"])
    if args.command == "upgrade":
        old = lock.read_bytes()
        manifest(old)
        change = {"suiteId": c["suiteId"], "from": digest(old), "to": digest(target)}
        if not args.apply:
            return change
        require(args.input and not args.input.resolve().is_relative_to(root), "External decision required")
        decision = json.loads(args.input.read_bytes(), object_pairs_hook=unique)
        require(all(decision[k] == v for k, v in change.items()) and
                re.fullmatch(r"[a-zA-Z0-9./-]+@[1-9][0-9]*", decision["decision"]), "Decision mismatch")
        workflow = file(root, WORKFLOW)
        require(re.sub(rb"ref: [a-f0-9]{40}", b"ref: PIN", workflow.read_text().encode()) ==
                re.sub(rb"ref: [a-f0-9]{40}", b"ref: PIN", files[WORKFLOW]), "Review custom workflow first")
        archive = file(root, "docs/plan/upgrades/" + change["from"] + ".json")
        record = encode({**change, "decision": decision["decision"], "previous": old.decode()})
        require(not archive.exists() or archive.read_bytes() == record, "Conflicting upgrade history")
        require(lock.read_bytes() == old, "Baseline changed during upgrade")
        write(archive, record)
        write(workflow, files[WORKFLOW])
        write(lock, target)
        return {**change, "requalificationRequired": True}
    if lock.exists():
        if manifest(lock.read_bytes()) != pins:
            raise PinMismatchError(drift_check(root))
    ignore = file(root, ".gitignore")
    rules = ignore.read_bytes() if ignore.exists() else b""
    if IGNORE.encode() not in rules.splitlines():
        rules += (b"\n" if rules and not rules.endswith(b"\n") else b"") + IGNORE.encode() + b"\n"
    files.update({CONFIG: encode(c), LOCK: target, INTAKE: encode(inventory(root)), ".gitignore": rules})
    if init:
        for name in files:
            path = file(root, name)
            if path.exists():
                require(path.is_file() and (name == ".gitignore" or path.read_bytes().strip()), f"Conflict: {name}")
                if name == WORKFLOW:
                    require(path.read_text() == files[name].decode(), "Review conflicting workflow")
                if name == INTAKE:
                    require(json.loads(path.read_bytes()) == inventory(root), "Review changed inputs with PO")
    changes = []
    for name, data in files.items():
        path = file(root, name)
        if init and (not path.exists() or name == ".gitignore" and path.read_bytes() != rules):
            changes.append({"path": name, "before": digest(path.read_bytes()) if path.exists() else None,
                            "after": digest(data)})
            write(path, data)
        require(path.read_bytes().strip(), f"Empty file: {name}")
    require(json.loads((root / INTAKE).read_bytes()) == inventory(root), "Reconcile changed intake with PO")
    require(IGNORE in ignore.read_text().splitlines(), "Private runtime exclusion missing")
    require((root / WORKFLOW).read_text() == files[WORKFLOW].decode(), "Framework workflow mismatch")
    if init:
        for directory in (".agents", "docs/business/requirements", "docs/business/journeys", "docs/adr",
                          "docs/design/system", "docs/design/components", "docs/design/verification", "src", "tests"):
            file(root, directory).mkdir(parents=True, exist_ok=True)
        for hook in (".githooks/pre-commit", ".githooks/pre-push"):
            hook_path = file(root, hook)
            if hook_path.exists():
                os.chmod(hook_path, 0o755)
    return {"suiteId": c["suiteId"], "structure": "valid", "validationScope": "adoption-structure",
            "designApproval": "unchecked", "readiness": "unchecked",
            "framework": revision(), "changes": changes}


def overview(data):
    # Escape control characters in all actor-supplied text before writing to a terminal.
    def safe(value):
        return json.dumps(value)[1:-1] if isinstance(value, str) else json.dumps(value)
    print(f"{data['state'].upper()}  generation {data['generation']}")
    print("  ".join(f"{key} {data[key]}" for key in ("queued", "running", "blocked", "completed")))
    if data.get("hold"):
        print("HOLD", safe(data["hold"]))
    for item in data["jobs"]:
        if item["state"] != "completed":
            print(item["state"], safe(item["id"]), safe(item["to"]), safe(item.get("reason", "")))
    for item in data["decisions"]:
        print("ANSWERED" if "answer" in item else "OPEN", safe(item["id"]), safe(item["actor"]),
              safe(item["question"]), safe(item.get("answer", "")))


def runtime(args, root):
    require(not selected_mode(root), "Protected runtime requires a managed Framework configuration")
    command = args.command
    script, action = "host", args.action or command
    if command == "ceo":
        action = args.action or "overview"
        require(action in (*HOST, "overview", "decide", "escalate", "plan-reboot", "requirements-status"),
                "Unsupported CEO action")
    if command == "qualify":
        action = args.action or "check"
        script = "inspection" if action in ("preflight", "capture", "observe", "freeze") else "qualify"
    if command in ("provision", "serve"):
        script = "service"
    require(action != "host", "Supply a host action")
    if action not in ("audit", "hold", "tick", "stop", "pause", "status", "overview", "escalate", "decide"):
        adopt(args, root)
    agentic = ROOT / "agentic"
    if not agentic.exists():
        agentic = ROOT / "upstream/agentic"
        pin = manifest((ROOT / LOCK).read_bytes())["repositories"]["agentic"]["revision"]
        require(agentic.is_dir() and subprocess.check_output(
            ["git", "-C", agentic, "rev-parse", "HEAD"], text=True).strip() == pin,
            "Install the runtime bundle or supply the pinned upstream/agentic checkout")
        require(not subprocess.check_output(
            ["git", "-C", agentic, "status", "--porcelain"]), "Dirty runtime checkout")
    cmd = [sys.executable, "-E", "-s", agentic / "runtime" / (script + ".py"), action, "--suite", root]
    if args.role:
        cmd.extend(["--role", args.role])
    if args.once:
        cmd.append("--once")
    if args.input:
        cmd.extend(["--input", args.input])
    if command == "ceo" and action == "overview" and not args.json:
        result = subprocess.run(cmd, stdout=subprocess.PIPE)
        if result.returncode:
            sys.stdout.buffer.write(result.stdout)
        else:
            overview(json.loads(result.stdout))
        return result.returncode
    return subprocess.call(cmd)


def drift_check(root):
    """Compare a suite lock with this Framework release's baseline pins."""
    suite_lock = file(root, LOCK)
    require(suite_lock.is_file(), f"Missing suite lock: {suite_lock}")
    adopted = manifest(suite_lock.read_bytes())
    if adopted["schemaVersion"] == 2:
        available = available_selection()
        current = capabilities.lock(adopted, available)
        behind = {key: pin for key, pin in adopted["repositories"].items() if pin != current["repositories"][key]}
        packages = {key: version for key, version in adopted["packages"].items() if version != current["packages"][key]}
        return {"drifted": bool(behind or packages), "behind": behind, "current": current["repositories"],
                "packageUpdates": packages, "currentPackages": current["packages"],
                "unselected": {key: pin for key, pin in available["repositories"].items()
                               if key not in adopted["repositories"]}}
    suite = adopted["repositories"]
    current = manifest((ROOT / LOCK).read_bytes())["repositories"]
    behind = {key: suite[key] for key in REPOS if suite[key] != current[key]}
    return {"drifted": bool(behind), "behind": behind, "current": current}


def drift_summary(result):
    if "unselected" in result:
        lines = ["New selected pins are available." if result["drifted"] else "Selected pins match the available baseline."]
    else:
        if not result["drifted"]:
            return "drifted: false (suite lock matches the framework baseline)"
        lines = ["drifted: true (suite lock differs from the framework baseline)"]
    for key, pin in result["behind"].items():
        lines.append(f"  {key}: suite {pin['revision']} -> baseline {result['current'][key]['revision']}")
    for key, version in result.get("packageUpdates", {}).items():
        lines.append(f"  {key}: suite {version} -> baseline {result['currentPackages'][key]}")
    for key, pin in result.get("unselected", {}).items():
        lines.append(f"  {key}: unselected revision {pin['revision']}")
    return "\n".join(lines)


def host_guard(args):
    """Read-only deployment-host check for uninstall. Passes when no runtime home
    is configured or the host is confirmed stopped; otherwise fails closed unless
    --force is given. Returns an audit label for the result record."""
    home = os.environ.get("VC_RUNTIME_HOME")
    db = Path(home).resolve() / "runtime.db" if home else None
    if db is None or not db.is_file():
        return "absent"
    state, readable = None, True
    try:
        with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True, timeout=5)) as con:
            row = con.execute("SELECT snapshot FROM runtime WHERE id=1").fetchone()
        state = json.loads(row[0]) if row else None
    except (sqlite3.Error, OSError, ValueError):
        readable = False
    if not readable or state is None:
        require(args.force, "Cannot confirm host state; stop the host or pass --force")
        return "overridden"
    active = state.get("state") != "stopped" or any(
        job.get("state") == "running" for job in state.get("jobs", {}).values())
    if active:
        require(args.force, "Host is active; stop the host first or pass --force")
        return "overridden"
    return "stopped"


def uninstall(args, root):
    """Remove the Framework footprint from an initialized suite under an authorized
    external decision, archiving every removed byte for recovery. Suite-owned content
    (source, tests, requirements, their intake index, designs and architecture
    decisions) and all delivery evidence are never removed. Lifecycle counterpart
    to init."""
    cfg = file(root, CONFIG)
    require(cfg.exists(), "Suite not initialized. Nothing to uninstall")
    c = config(cfg.read_bytes())
    require(c["schemaVersion"] == 1, "Selective adoption manages its configuration and lock as project records")
    current = revision()
    binding = {"suiteId": c["suiteId"], "framework": current}
    require(args.input and not args.input.resolve().is_relative_to(root), "External decision required")
    decision = json.loads(args.input.read_bytes(), object_pairs_hook=unique)
    require(all(decision[key] == value for key, value in binding.items()) and
            re.fullmatch(r"[a-zA-Z0-9./-]+@[1-9][0-9]*", decision["decision"]), "Decision mismatch")
    host = host_guard(args)
    prior = {}
    for name in sorted(STAGING | {CONFIG, LOCK, STAGE}):
        path = file(root, name)
        if path.is_file():
            prior[name] = path.read_bytes()
    ignore = file(root, ".gitignore")
    ignore_prior = ignore.read_bytes() if ignore.is_file() else None
    ignore_lines = ignore_prior.splitlines() if ignore_prior is not None else []
    revert_rule = IGNORE.encode() in ignore_lines
    # Archive every removed or rewritten byte set before changing the suite so the
    # operation stays recoverable. Prior bytes keep their suite-relative paths and
    # the decision reference is recorded with them, mirroring the upgrade archive.
    archive = file(root, "docs/plan/uninstall/" + current)
    record = encode({"suiteId": c["suiteId"], "frameworkRevision": current,
                     "decision": decision["decision"],
                     "files": [{"path": name, "sha256": digest(data)} for name, data in sorted(prior.items())]})
    record_path = archive / "record.json"
    require(not record_path.exists() or record_path.read_bytes() == record, "Conflicting uninstall history")
    for name, data in prior.items():
        write(archive / name, data)
    if revert_rule:
        write(archive / ".gitignore", ignore_prior)
    write(record_path, record)
    for name in prior:
        file(root, name).unlink()
    if revert_rule:
        kept = [line for line in ignore_lines if line != IGNORE.encode()]
        if kept:
            write(ignore, b"\n".join(kept) + b"\n")
        else:
            ignore.unlink()
    return {"suiteId": c["suiteId"], "structure": "uninstalled", "framework": current,
            "decision": decision["decision"], "host": host,
            "removed": sorted(prior), "archived": archive.relative_to(root).as_posix(),
            "gitignore": "reverted" if revert_rule else "untouched"}


def main():
    parser = argparse.ArgumentParser(prog="vc framework", description=__doc__)
    parser.add_argument("command", choices=("init", "doctor", "validate", "drift", "hydrate", "upgrade", "uninstall", "host", "provision", "serve", "ceo", "qualify", "smoke", *HOST))
    parser.add_argument("action", nargs="?")
    parser.add_argument("--suite", type=Path, default=Path.cwd())
    parser.add_argument("--name")
    parser.add_argument("--select", action="append", help="Select a standalone capability or managed")
    parser.add_argument("--module", action="append", help="Select an Agentic module")
    parser.add_argument("--ontology", action="append", help="Select a Lingua ontology")
    parser.add_argument("--profile", action="append", choices=("human", "wire"), help="Select a Lingua profile")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--role", choices=("pm", "auditor", "supervisor"), help="Authenticated service role")
    parser.add_argument("--once", action="store_true", help="Run a single service cycle")
    parser.add_argument("--checkouts", type=Path)
    parser.add_argument("--suite-lock", action="store_true", help="Hydrate using the adopted suite lock")
    parser.add_argument("--application", type=Path, help="Explicit executable for a disposable application smoke test")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--force", action="store_true", help="Proceed past the uninstall host-state guard")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.command == "init" and not args.name and not args.json and sys.stdin.isatty() and not (args.suite / CONFIG).exists():
        args.name = input(f"Suite name [{args.suite.resolve().name}] ").strip()
    root = args.suite.resolve()
    command = args.command
    try:
        require(sys.version_info >= (3, 10), "Requires Python 3.10+")
        require(not args.action or command in ("host", "ceo", "qualify"), "Unexpected action")
        require(not (args.select or args.module or args.ontology or args.profile) or command == "init",
                "Capability selectors require init")
        require(not args.apply or command == "upgrade", "--apply requires upgrade")
        require(not args.force or command == "uninstall", "--force requires uninstall")
        require(not args.suite_lock or command == "hydrate", "--suite-lock requires hydrate")
        require(not (args.role or args.once) or command == "serve", "Service options require serve")
        if command == "doctor":
            result = {x: shutil.which(x) for x in ("git", "dotnet", "pwsh")}
            result.update(python=sys.version.split()[0], bundle=str(ROOT), revision=revision())
            require(result["git"], "Git missing")
            if (root / CONFIG).exists():
                result.update(adopt(args, root))
        elif command in ("init", "validate", "upgrade"):
            result = adopt(args, root)
        elif command == "hydrate":
            require(args.checkouts, "Hydrate requires --checkouts")
            checkouts = args.checkouts.resolve()
            require(not root.is_relative_to(checkouts) and not ROOT.resolve().is_relative_to(checkouts),
                    "Choose a dedicated checkout directory")
            selected = selected_mode(root)
            require(not (args.suite_lock or selected) or not checkouts.is_relative_to(root),
                    "Choose a checkout directory outside the suite when hydrating the suite lock")
            result = hydrate(checkouts, root, use_suite_lock=args.suite_lock or selected)
        elif command == "smoke":
            require(bool(args.checkouts) != bool(args.application), "Choose --checkouts or --application")
            if args.application:
                adopt(args, root)
                cmd = [args.application.resolve(strict=True)]
            else:
                cmd = [sys.executable, ROOT / "tools/smoke.py", "--checkouts", args.checkouts.resolve()]
            run = subprocess.run(cmd, cwd=root, stdout=sys.stderr if args.json else None,
                                 env={k: v for k, v in os.environ.items() if not k.startswith("VC_RUNTIME_")})
            require(run.returncode == 0, "Smoke failed")
            result = {"smoke": "passed"}
        elif command == "drift":
            result = drift_check(root)
            print(json.dumps(result, indent=None) if args.json else drift_summary(result))
            return 1 if result["drifted"] else 0
        elif command == "uninstall":
            result = uninstall(args, root)
        else:
            return runtime(args, root)
        print(json.dumps(result, indent=None if args.json else 2))
        return 0
    except PinMismatchError as error:
        print(json.dumps({"error": str(error), "drift": error.drift}))
        return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError) as error:
        print(json.dumps({"error": str(error)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
