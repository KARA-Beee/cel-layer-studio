"""Compare two committed trees without checking out or executing their files."""
import re
import subprocess
import sys

WATCH = {"agents.md", "claude.md", "gemini.md", "skill.md", "mcp.json",
         "hooks", "scripts", "vendor", "overlay_templates", "codeowners",
         "makefile", "dockerfile", "package.json", "pyproject.toml", "setup.cfg"}
EXT = (".py", ".ps1", ".bat", ".cmd", ".exe", ".dll", ".sh", ".js", ".mjs",
       ".cjs", ".ts", ".mdc", ".code-workspace", ".lock", ".html", ".yml", ".yaml")


def tree(sha):
    if not re.fullmatch("[0-9a-fA-F]{40}", sha):
        raise ValueError("Expected full commit SHA")
    data = subprocess.check_output(["git", "--no-replace-objects", "ls-tree",
                                    "--full-tree", "-rz", sha + "^{commit}"])
    result = {}
    for record in data.split(b"\0"):
        if record:
            meta, path = record.split(b"\t", 1)
            result[path.decode("utf8")] = meta
    return result


def alerts(base, candidate):
    for path in sorted(base.keys() | candidate.keys()):
        old, new = base.get(path), candidate.get(path)
        if old == new:
            continue
        parts = path.casefold().split("/")
        if (any(p.startswith(".") or p in WATCH for p in parts)
                or parts[-1].startswith("requirements") or parts[-1].endswith(EXT)
                or any(m and not m.startswith(b"100644 ") for m in (old, new))):
            yield path


if __name__ == "__main__":
    try:
        if len(sys.argv) != 3:
            raise ValueError("Usage: review_paths.py BASE_SHA CANDIDATE_SHA")
        found = list(alerts(tree(sys.argv[1]), tree(sys.argv[2])))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print("Inspection failed:", error, file=sys.stderr)
        sys.exit(2)
    for item in found:
        print("REVIEW", ascii(item))
    print("Sensitive paths changed:", len(found))
    sys.exit(int(bool(found)))
