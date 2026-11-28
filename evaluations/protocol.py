"""Local evidence snapshots and conservative acceptance; never infer blame from a score."""
import hashlib
import json
import sqlite3
from pathlib import Path


def snapshot(root, connection, destination, manifest):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    files = {}
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink():
            relative = path.relative_to(root)
            raw = path.read_bytes()
            target = destination / "files" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            files[relative.as_posix()] = hashlib.sha256(raw).hexdigest()
    with sqlite3.connect(destination / "state.sqlite3") as target:
        connection.backup(target)
    record = {**manifest, "files_sha256": files}
    (destination / "manifest.json").write_text(json.dumps(record, ensure_ascii=True, indent=2), encoding="utf-8")
    return record


def acceptance(status, timed_out, checks):
    failures = [{"check": c["name"], "evidence": c} for c in checks if c.get("passed") is not True]
    if timed_out:
        failures.append({"check": "timeout"})
    if status != "delivered":
        failures.append({"check": "terminal_status", "status": status})
    return {"passed": not failures, "failures": failures,
            "attribution": "unresolved" if failures else None,
            "attribution_candidates": ["agent", "environment", "grader", "specification"] if failures else []}
