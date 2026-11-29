"""Git-based authorized-path and candidate fingerprint checks."""
import os
import stat
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from common import ROOT, Rejected, digest, git, git_names, in_paths, protected, relative, workspace


@contextmanager
def snapshot_index(base):
    with tempfile.TemporaryDirectory(prefix="fabro-git-index-") as directory:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(directory) / "index")}

        def command(*args):
            return subprocess.run(
                ["git", "-c", "core.hooksPath=/dev/null", *args], env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=30,
            ).stdout

        command("read-tree", base)
        command("add", "-A", "--", ".")
        yield command


def changed_paths(base):
    if base != git("rev-parse", "HEAD").strip():
        with snapshot_index(base) as command:
            names = command("diff", "--cached", "--no-renames", "--name-only", "-z", base)
        return sorted(os.fsdecode(path) for path in names.split(b"\x00") if path)
    tracked = git_names("diff", "--no-renames", "--name-only", "-z", base, "--")
    untracked = git_names("ls-files", "--others", "--exclude-standard", "-z")
    return sorted(set(tracked + untracked))


def fingerprint(base):
    files = {}
    for name in changed_paths(base):
        path = ROOT / name
        if path.is_symlink():
            files[name] = ["symlink", os.readlink(path)]
        elif path.is_file():
            files[name] = [stat.S_IMODE(path.stat().st_mode), digest(path.read_bytes())]
        elif not path.exists():
            files[name] = None
        else:
            raise Rejected(f"Unexpected candidate file type: {name}")
    return digest(repr(sorted(files.items())).encode()), files


def check(state):
    violations = []
    for name in changed_paths(state["baseline"]):
        relative(name)
        try:
            path = workspace(name)
            if path.exists() and not path.is_file():
                violations.append(name)
        except Rejected:
            violations.append(name)
        if protected(name) or not in_paths(name, state.get("integrated_paths", state["task"]["allowed_paths"])):
            violations.append(name)
    if violations:
        raise Rejected("Unauthorized Git changes: " + ", ".join(sorted(set(violations))))
    return "Git changes stay within the approved scope."
