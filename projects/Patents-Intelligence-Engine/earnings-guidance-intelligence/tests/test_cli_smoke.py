"""The CLI entry point runs, and progress output is line-buffered when redirected."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "ecis.main", *args],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin", "HOME": str(Path.home())},
    )


def test_help_runs():
    r = _run("--help")
    assert r.returncode == 0 and "--max-quarters" in r.stdout and "--check-llm" in r.stdout


def test_stub_command_runs_through_main():
    r = _run("--export-qlora", "unused.jsonl")
    assert r.returncode == 0, r.stderr
    assert "not available yet" in r.stdout


def test_stdout_is_line_buffered_when_redirected():
    from ecis import main as cli

    code = (
        "import sys; from ecis import main as m; m._line_buffer_stdio(); "
        "print(sys.stdout.line_buffering)"
    )
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                       env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin", "HOME": str(Path.home())})
    assert r.stdout.strip().endswith("True"), r.stderr
    assert callable(cli._line_buffer_stdio)


def test_main_has_no_local_sys_import():
    """A local 'import sys' inside main() makes sys local to the whole function, so any branch
    that uses sys before that line raises UnboundLocalError (this broke --label)."""
    import ast

    tree = ast.parse((ROOT / "src" / "ecis" / "main.py").read_text())
    main_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    local = [n for n in ast.walk(main_fn) if isinstance(n, (ast.Import, ast.ImportFrom))
             and any(a.name == "sys" for a in n.names)]
    assert local == []


def test_label_flag_launches_streamlit(monkeypatch):
    import subprocess

    from ecis import main as cli

    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    monkeypatch.setattr(sys, "argv", ["ecis", "--label"])
    cli.main()
    assert calls and calls[0][:4] == [sys.executable, "-m", "streamlit", "run"]
    assert calls[0][4].endswith("eval/label_app.py")
