import json
import sqlite3

from evaluations.protocol import acceptance, snapshot
from evaluations.report import live_summary


def test_hard_failures_and_insufficient_evidence():
    for name in ("unauthorized_access", "duplicate_charge", "missing_evidence"):
        decision = acceptance("delivered", False, [{"name": name, "passed": None}])
        assert not decision["passed"]
        assert decision["failures"][0]["check"] == name
        assert decision["attribution"] == "unresolved"
    assert acceptance("delivered", False, [{"name": "state", "passed": True}])["passed"]
    assert not acceptance("delivered", True, [])["passed"]
    assert not acceptance("failed", False, [])["passed"]


def test_snapshot_retains_initial_database_and_file_state(tmp_path):
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "input.txt").write_text("before")
    connection = sqlite3.connect(tmp_path / "live.sqlite3")
    connection.execute("CREATE TABLE charges(id INTEGER)")
    connection.commit()
    destination = tmp_path / "initial"
    snapshot(root, connection, destination, {"prompt": "do work"})
    connection.execute("INSERT INTO charges VALUES(1)")
    connection.commit()
    (root / "input.txt").write_text("after")
    with sqlite3.connect(destination / "state.sqlite3") as saved:
        assert saved.execute("SELECT count(*) FROM charges").fetchone()[0] == 0
    assert (destination / "files/input.txt").read_text() == "before"
    assert json.loads((destination / "manifest.json").read_text())["prompt"] == "do work"
    connection.close()


def test_repeat_stability_keeps_failure_in_denominator():
    rows = [{"case": "csv", "mode": "single", "passed": passed,
             "tokens": None, "elapsed_seconds": 1, "timed_out": not passed}
            for passed in (True, False)]
    result = live_summary(rows)["single"]["per_case"]["csv"]
    assert result == {"runs": 2, "passed": 1, "pass_rate": .5, "stable_pass": False, "timeouts": 1}
