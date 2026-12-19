import pytest

from digest import __version__
from digest.cli import main

EMPTY_CONFIG = """
sources: []
topics:
  - name: SQL
    keywords: [sql]
"""


def test_runs_without_arguments():
    assert main([]) == 0


def test_prints_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_run_creates_digest_and_history(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    config = tmp_path / "config.yaml"
    config.write_text(EMPTY_CONFIG, encoding="utf-8")

    code = main(
        [
            "run",
            "--config",
            str(config),
            "--db",
            str(tmp_path / "data" / "history.sqlite"),
            "--out",
            str(tmp_path / "digests"),
        ]
    )

    assert code == 0
    assert (tmp_path / "data" / "history.sqlite").exists()
    [digest] = (tmp_path / "digests").iterdir()
    assert "ничего подходящего" in digest.read_text(encoding="utf-8")


def test_weekly_writes_summary_file(tmp_path, monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    config = tmp_path / "config.yaml"
    config.write_text(EMPTY_CONFIG, encoding="utf-8")
    out = tmp_path / "digests"

    code = main(
        ["weekly", "--config", str(config), "--db", str(tmp_path / "h.sqlite"), "--out", str(out)]
    )

    assert code == 0
    [summary] = out.iterdir()
    assert summary.name.startswith("weekly-")
    assert summary.read_text(encoding="utf-8").startswith("# Главное за неделю")
