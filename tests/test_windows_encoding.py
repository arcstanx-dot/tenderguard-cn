"""Windows legacy-code-page consoles (cp1252) must not crash on Chinese output."""

import io
import json
import os
import subprocess
import sys
from pathlib import Path

from tenderguard.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[1]
RUN_CHECK = ROOT / "skills" / "tenderguard-cn" / "scripts" / "run_check.py"
SAMPLE_BID = ROOT / "examples" / "sample_bid.md"


def _cp1252_stream():
    buffer = io.BytesIO()
    return buffer, io.TextIOWrapper(buffer, encoding="cp1252", errors="strict")


def test_cli_main_survives_cp1252_stdout(monkeypatch):
    out_buf, out = _cp1252_stream()
    err_buf, err = _cp1252_stream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    code = cli_main(["check", str(SAMPLE_BID), "--json"])
    out.flush()
    assert code == 1  # sample carries high-severity placeholders
    payload = json.loads(out_buf.getvalue().decode("utf-8"))
    assert payload["summary"]["high"] >= 1


def test_cli_main_survives_cp1252_stderr(monkeypatch):
    out_buf, out = _cp1252_stream()
    err_buf, err = _cp1252_stream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    code = cli_main(["check", str(ROOT / "examples" / "does-not-exist.md")])
    err.flush()
    assert code == 2
    assert "错误" in err_buf.getvalue().decode("utf-8")


def test_run_check_subprocess_under_cp1252():
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONIOENCODING": "cp1252",
    }
    proc = subprocess.run(
        [sys.executable, str(RUN_CHECK), "check", str(SAMPLE_BID)],
        capture_output=True, text=True, encoding="utf-8", timeout=60, env=env,
    )
    assert proc.returncode == 1, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["summary"]["high"] >= 1


def test_cli_subprocess_under_cp1252():
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "src"),
        "PYTHONIOENCODING": "cp1252",
    }
    proc = subprocess.run(
        [sys.executable, "-m", "tenderguard", "check", str(SAMPLE_BID), "--json"],
        capture_output=True, text=True, encoding="utf-8", timeout=60, env=env,
    )
    assert proc.returncode == 1, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["summary"]["high"] >= 1
