from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile

from devflow_checks import GitError, checks_from, comment_problems_in, git, load_config


def working_tree(repo: str) -> str:
    index = os.path.join(repo, git(repo, "rev-parse", "--git-path", "index").strip())
    with tempfile.TemporaryDirectory() as folder:
        copy = os.path.join(folder, "index")
        shutil.copyfile(index, copy)
        env = {**os.environ, "GIT_INDEX_FILE": copy}
        for args in (["add", "-A", "--", "*.py"], ["write-tree"]):
            result = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", env=env)
            if result.returncode != 0:
                raise GitError(result.stderr.strip() or f"git {args[0]} failed")
        return result.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find new Python comments in uncommitted work.")
    parser.add_argument("--repo", default=".")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        repo = git(args.repo, "rev-parse", "--show-toplevel").strip()
        dirs = checks_from(load_config(repo)).comment_dirs
        problems = comment_problems_in(repo, "HEAD", working_tree(repo), dirs)
    except (GitError, OSError, ValueError) as error:
        print(f"check_new_comments: {error}")
        return 1
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("new comments: ok (uncommitted work)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
