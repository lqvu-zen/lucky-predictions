import os
import pathlib
import re
import shlex
import subprocess

import pytest

DAILY_BAT = pathlib.Path(__file__).resolve().parent.parent / "daily.bat"


@pytest.fixture
def git_env(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n"
        "[init]\n\tdefaultBranch = main\n",
        encoding="utf-8",
    )
    return {**env, "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1"}


def _git(cwd, env, *args):
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)


def _commit(repo, env, name, text):
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, env, "add", name)
    _git(repo, env, "commit", "-m", f"update {name}")


def _pull_command():
    script = DAILY_BAT.read_text(encoding="utf-8")
    commands = re.findall(r"^\s*(git pull\b[^>&|\n]*)", script, re.MULTILINE)
    assert len(commands) == 1
    return shlex.split(commands[0])


def test_pull_succeeds_with_an_uncommitted_tracked_edit(tmp_path, git_env):
    origin, pc, other = tmp_path / "origin.git", tmp_path / "pc", tmp_path / "other"
    _git(tmp_path, git_env, "init", "--bare", str(origin))
    _git(tmp_path, git_env, "clone", str(origin), str(pc))
    _commit(pc, git_env, "status.md", "committed\n")
    _git(pc, git_env, "push", "-u", "origin", "main")
    _git(tmp_path, git_env, "clone", str(origin), str(other))
    _commit(other, git_env, "code.txt", "from elsewhere\n")
    _git(other, git_env, "push")
    _commit(pc, git_env, "draws.jsonl", "new draw\n")
    (pc / "status.md").write_text("uncommitted edit\n", encoding="utf-8")

    pull = subprocess.run(_pull_command(), cwd=pc, env=git_env, capture_output=True, text=True)

    assert pull.returncode == 0, pull.stderr
    assert (pc / "code.txt").read_text(encoding="utf-8") == "from elsewhere\n"
    assert (pc / "draws.jsonl").read_text(encoding="utf-8") == "new draw\n"
    assert (pc / "status.md").read_text(encoding="utf-8") == "uncommitted edit\n"
