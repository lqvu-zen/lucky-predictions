import json
import pathlib
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "tools" / "check_new_comments.py"


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout


def _check(repo):
    return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(repo)],
                          capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / "devflow.json").write_text(
        json.dumps({"checks": {"no_new_python_comments": ["src/"]}}), encoding="utf-8")
    (tmp_path / ".gitignore").write_bytes(b"src/ignored.py\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "kept.py").write_bytes(b"# already here\nvalue = 1\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", "commit", "-q", "-m", "Start")
    return tmp_path


def test_a_clean_tree_passes(repo):
    result = _check(repo)

    assert (result.returncode, result.stdout) == (0, "new comments: ok (uncommitted work)\n")


def test_an_uncommitted_change_without_a_new_comment_passes(repo):
    (repo / "src" / "kept.py").write_bytes(b"# already here\nvalue = 2\n")
    (repo / "src" / "ignored.py").write_bytes(b"# ignored\n")

    result = _check(repo)

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("staged", [False, True], ids=["unstaged", "staged"])
@pytest.mark.parametrize("path, content, line", [
    ("src/kept.py", b"# already here\nvalue = 1  # added\n", 2),
    ("src/untracked.py", b"other = 1\n# added\n", 2),
], ids=["edited file", "new file"])
def test_a_new_uncommitted_comment_fails_and_leaves_the_index_alone(repo, path, content, line,
                                                                    staged):
    (repo / path).write_bytes(content)
    if staged:
        _git(repo, "add", "-A")
    index = (repo / ".git" / "index").read_bytes()
    refs = _git(repo, "for-each-ref")

    result = _check(repo)

    assert result.returncode == 1
    assert result.stdout.startswith(f'{path}:{line}: new comment "# added"')
    assert len(result.stdout.splitlines()) == 1
    assert (repo / ".git" / "index").read_bytes() == index
    assert _git(repo, "for-each-ref") == refs
