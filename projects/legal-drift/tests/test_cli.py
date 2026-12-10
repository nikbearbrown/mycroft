import json

import pytest

from legal_drift import cli
from legal_drift.analyzer import Analyzer

from conftest import FakeClient, make_assessment, make_response


def _run(argv, capsys):
    code = cli.main([str(a) for a in argv])
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture
def fake_analyzer(monkeypatch):
    """Route the CLI's Analyzer to a fake client; c-001 is high risk, the rest low."""

    def responder(kwargs):
        content = kwargs["messages"][0]["content"]
        ids = [line.split('"')[3] for line in content.splitlines() if '"change_id"' in line]
        return make_response(
            [make_assessment(i, "high" if i == "c-001" else "low") for i in ids]
        )

    real_init = Analyzer.__init__

    def init(self, settings, client=None):
        real_init(self, settings, client=FakeClient(responder))

    monkeypatch.setattr(Analyzer, "__init__", init)


def test_diff_only_writes_valid_json_to_stdout(examples, capsys):
    code, out, err = _run([examples / "msa_v1.txt", examples / "msa_v2.txt", "--diff-only"], capsys)
    assert code == 0
    report = json.loads(out)
    assert report["analysis"] is None
    assert report["summary"]["total_changes"] == 10
    assert report["summary"]["by_risk"] is None
    assert report["changes"][0]["risk_level"] is None
    assert "10 change(s)" in err


def test_full_run_merges_assessments(examples, tmp_path, capsys, fake_analyzer):
    out_file = tmp_path / "reports" / "drift.json"
    code, out, err = _run(
        [examples / "msa_v1.txt", examples / "msa_v2.txt", "-o", out_file], capsys
    )
    assert code == 0
    assert out == ""
    report = json.loads(out_file.read_text())
    assert report["summary"]["by_risk"] == {"high": 1, "medium": 0, "low": 9}
    assert report["analysis"]["model"] == "claude-opus-5-5"
    first = report["changes"][0]
    assert first["risk_level"] == "high"
    assert first["explanation"] == "Test explanation."
    assert "[HIGH] c-001" in err


def test_fail_on_threshold(examples, capsys, fake_analyzer):
    args = [examples / "msa_v1.txt", examples / "msa_v2.txt", "-q"]
    assert _run(args + ["--fail-on", "high"], capsys)[0] == cli.EXIT_RISK_THRESHOLD
    assert _run(args + ["--fail-on", "low"], capsys)[0] == cli.EXIT_RISK_THRESHOLD


def test_no_changes_skips_the_api(examples, capsys, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("Analyzer should not be created when nothing changed")

    monkeypatch.setattr(cli, "Analyzer", boom)
    v1 = examples / "msa_v1.txt"
    code, out, _ = _run([v1, v1, "--fail-on", "low"], capsys)
    assert code == 0
    assert json.loads(out)["summary"]["by_risk"] == {"high": 0, "medium": 0, "low": 0}


def test_missing_file_is_a_clean_error(tmp_path, capsys):
    code, _, err = _run([tmp_path / "nope.txt", tmp_path / "nope2.txt", "--diff-only"], capsys)
    assert code == cli.EXIT_ERROR
    assert "File not found" in err


def test_unsupported_file_type(tmp_path, capsys):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF")
    code, _, err = _run([pdf, pdf, "--diff-only"], capsys)
    assert code == cli.EXIT_ERROR
    assert "Unsupported file type" in err


def test_fail_on_with_diff_only_is_rejected(examples):
    with pytest.raises(SystemExit):
        cli.main([str(examples / "msa_v1.txt"), str(examples / "msa_v2.txt"), "--diff-only", "--fail-on", "high"])
