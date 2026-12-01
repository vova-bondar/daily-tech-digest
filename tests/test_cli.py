import pytest

from digest import __version__
from digest.cli import main


def test_runs_without_arguments():
    assert main([]) == 0


def test_prints_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out
