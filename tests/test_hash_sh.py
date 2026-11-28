import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _repo(tmp_path: Path) -> Path:
    (tmp_path / "prereg").mkdir()
    shutil.copy(ROOT / "prereg" / "hash.sh", tmp_path / "prereg" / "hash.sh")
    (tmp_path / "a.txt").write_text("registered\n")
    for cmd in (["git", "init", "-q"], ["git", "add", "-A"], ["git", "commit", "-q", "-m", "init"]):
        subprocess.run(cmd, cwd=tmp_path, check=True, env=ENV)
    return tmp_path


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "prereg/hash.sh", *args], cwd=repo, capture_output=True, text=True, env=ENV)


def test_freeze_refuses_a_dirty_tree(tmp_path):
    repo = _repo(tmp_path)
    (repo / "a.txt").write_text("edited after the last commit\n")
    r = _run(repo)
    assert r.returncode == 1 and "refusing to freeze" in r.stderr
    assert not (repo / "prereg" / "HASHES.txt").exists()


def test_freeze_refuses_when_a_registered_file_is_not_committed(tmp_path):
    r = _run(_repo(tmp_path))
    assert r.returncode == 1 and "is not committed" in r.stderr


def test_check_fails_when_a_registered_file_changes(tmp_path):
    repo = _repo(tmp_path)
    digest = subprocess.run(["sha256sum", "a.txt"], cwd=repo, capture_output=True, text=True, check=True).stdout
    (repo / "prereg" / "HASHES.txt").write_text(digest + "image legacybench/x sha256:abc\nfrozen now\n")
    assert _run(repo, "--check").returncode == 0
    (repo / "a.txt").write_text("changed\n")
    assert _run(repo, "--check").returncode != 0
