"""Allow the feature worker to edit existing app source files."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path.cwd().resolve()


def workspace_path(value):
    path = Path(value).resolve()
    name = path.relative_to(ROOT)
    if any(part == ".git" or part.startswith(".env") for part in name.parts):
        raise ValueError("Private files are outside the workflow scope")
    return name


def authorize(event):
    tool = event["tool_name"]
    args = event["tool_input"]
    if tool in {"write_file", "edit_file"}:
        path = workspace_path(args["file_path"])
        if path.parts[:1] != ("dist",) or path.suffix not in {".js", ".html", ".css"}:
            raise ValueError("Only existing app source files in dist/ are writable")
        subprocess.run(["git", "--literal-pathspecs", "ls-files", "--error-unmatch", "--", str(path)],
                       check=True, capture_output=True)
    elif tool == "read_file":
        workspace_path(args["file_path"])
    elif tool == "read_many_files":
        for path in args["paths"]:
            workspace_path(path)
    elif tool in {"grep", "glob", "list_dir"}:
        workspace_path(args.get("path", "."))
        pattern = Path(args.get("pattern" if tool == "glob" else "glob_filter") or ".")
        if pattern.is_absolute() or ".." in pattern.parts:
            raise ValueError("Search must stay inside the workspace")
    else:
        raise ValueError(f"{tool} is unavailable in this workflow")


try:
    authorize(json.loads(Path(os.environ["FABRO_HOOK_CONTEXT"]).read_text()))
except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
    print(json.dumps({"decision": "block", "reason": str(error)}))
    sys.exit(2)
