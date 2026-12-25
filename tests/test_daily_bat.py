import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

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


def _daily_run_line():
    script = DAILY_BAT.read_text(encoding="utf-8")
    lines = re.findall(r"^.*\brun\.py daily\b.*$", script, re.MULTILINE)
    assert len(lines) == 1
    return lines[0]


@pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("powershell") is None,
    reason="needs Windows PowerShell",
)
def test_error_output_reaches_the_screen_and_the_log_as_plain_text(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "uv.bat").write_text(
        "@echo off\necho args %*\necho first problem 1>&2\necho second problem 1>&2\necho done\n",
        encoding="ascii",
    )
    (tmp_path / "step.bat").write_text(f"@echo off\n{_daily_run_line()}\n", encoding="ascii")
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}

    screen = subprocess.run(
        ["cmd", "/c", "step.bat"],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
    ).stdout.decode("ascii")

    expected = [
        "args run --extra ml python run.py daily",
        "first problem",
        "second problem",
        "done",
    ]
    log = (tmp_path / "logs" / "daily.log").read_bytes().decode("utf-8-sig")
    assert [line.rstrip() for line in log.splitlines()] == expected
    assert [line.rstrip() for line in screen.splitlines()] == expected


def _log_and_run_lines():
    lines = DAILY_BAT.read_text(encoding="utf-8").splitlines()
    run = lines.index(_daily_run_line())
    return [*lines[: run + 1], lines[-1]]


@pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("powershell") is None,
    reason="needs Windows PowerShell",
)
def test_every_line_of_the_log_is_utf8(tmp_path):
    (tmp_path / "emit.py").write_text(
        "import sys\n"
        "sys.stdout.buffer.write(b'draw \\xe2\\x86\\x92 Vi\\xe1\\xbb\\x87t\\r\\n')\n",
        encoding="ascii",
    )
    (tmp_path / "uv.bat").write_text(
        f'@"{sys.executable}" "%~dp0emit.py"\n', encoding="utf-8"
    )
    (tmp_path / "step.bat").write_text("\n".join(_log_and_run_lines()) + "\n", encoding="ascii")
    env = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "DATE": "Th\u1ee9 S\u00e1u",
        "TIME": "20:00",
    }

    screen = subprocess.run(
        'cmd /c "chcp 437 >nul & step.bat"',
        cwd=tmp_path,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=60,
    ).stdout

    log = (tmp_path / "logs" / "daily.log").read_bytes()
    assert [line.rstrip() for line in log.split(b"\n")] == [
        b"",
        b"[Th\xe1\xbb\xa9 S\xc3\xa1u 20:00] starting daily run",
        b"draw \xe2\x86\x92 Vi\xe1\xbb\x87t",
        b"[Th\xe1\xbb\xa9 S\xc3\xa1u 20:00] finished",
        b"",
    ]
    assert screen.rstrip() == b"draw \xe2\x86\x92 Vi\xe1\xbb\x87t"
