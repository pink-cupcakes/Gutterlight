"""Verify the directly served browser release and JavaScript syntax."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess


class LocalReferences(HTMLParser):
    paths = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"src", "href"} and value and not value.startswith(("#", "https://", "http://", "data:")):
                self.paths.append(value.split("?", 1)[0])


parser = LocalReferences()
parser.feed(Path("dist/index.html").read_text())
for reference in parser.paths:
    path = Path("dist") / reference.lstrip("/")
    if not path.is_file():
        raise SystemExit(f"Missing browser resource: {reference}")

for root in ("dist", "scripts"):
    for path in sorted(Path(root).rglob("*.js")):
        subprocess.run(["node", "--check", str(path)], check=True, timeout=10)

print(f"Validated JavaScript syntax and {len(parser.paths)} HTML references.")
