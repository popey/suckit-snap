#!/usr/bin/env python3
"""Test recursive downloads and offline links using a local-only website."""
import argparse
import functools
import hashlib
from html.parser import HTMLParser
import http.server
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import urllib.parse


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = {}

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if tag == "a" and "id" in attributes:
            self.links[attributes["id"]] = attributes.get("href", "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    assert command, "provide -- snap run suckit"
    evidence = Path("test-results").resolve()
    evidence.mkdir(exist_ok=True)
    result = {"command": command, "passed": False, "checks": []}
    try:
        with tempfile.TemporaryDirectory(prefix="suckit-test-", dir=Path.home()) as tmp:
            root = Path(tmp)
            fixture = root / "fixture"
            (fixture / "nested").mkdir(parents=True)
            payload = b"Suckit binary fixture\x00\xff\x01\x02\n"
            (fixture / "asset.bin").write_bytes(payload)
            (fixture / "nested/page.html").write_text('<html><body>Nested marker 1942</body></html>')
            (fixture / "skip.html").write_text('<html><body>This must not be visited</body></html>')
            requests = []

            class Handler(http.server.SimpleHTTPRequestHandler):
                def do_GET(self):
                    requests.append(self.path)
                    super().do_GET()

                def log_message(self, *_):
                    pass

            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(fixture)))
            url = f"http://127.0.0.1:{server.server_port}/"
            (fixture / "index.html").write_text(f'<html><body>Root marker 8143<a id="child" href="{url}nested/page.html">child</a><a id="binary" href="{url}asset.bin">binary</a><a id="excluded" href="{url}skip.html">skip</a></body></html>')
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def run(label, *arguments):
                completed = subprocess.run(command + list(arguments), cwd=root, text=True,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
                (evidence / f"{label}.log").write_text(completed.stdout)
                assert completed.returncode == 0, (label, completed.returncode, completed.stdout)
                return completed.stdout

            try:
                assert "0.2.0" in run("version", "--version")
                assert "--exclude-visit" in run("help", "--help")
                result["checks"].append("installed version and help")
                output = root / "download"
                run("crawl", url, "-o", str(output), "--depth", "2", "--jobs", "2", "--tries", "1", "--exclude-visit", "skip.html")
                assert "/skip.html" not in requests
                assert {"/", "/nested/page.html", "/asset.bin"}.issubset(requests), requests
                result["checks"].append("recursive local crawl with visit exclusion")
                files = [p for p in output.rglob("*") if p.is_file()]
                index = next(p for p in files if p.name == "index.html")
                html = index.read_text()
                assert "Root marker 8143" in html
                links = Links()
                links.feed(html)
                for key, marker in [("child", b"Nested marker 1942"), ("binary", payload)]:
                    local = urllib.parse.urlsplit(links.links[key])
                    assert not local.scheme and not local.netloc, (key, links.links[key])
                    target = (index.parent / urllib.parse.unquote(local.path)).resolve()
                    assert target.is_relative_to(output.resolve()) and target.is_file(), target
                    assert marker in target.read_bytes()
                assert next(p for p in files if p.name == "asset.bin").read_bytes() == payload
                result["checks"].append("offline links resolve to nested HTML and exact binary bytes")
                result["files_sha256"] = {str(p.relative_to(output)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
                (evidence / "downloaded-index.html").write_text(html)
                requests.clear()
                dry = root / "dry-run"
                run("dry-run", url, "-o", str(dry), "--depth", "2", "--tries", "1", "--exclude-visit", "skip.html", "--dry-run")
                assert requests and "/skip.html" not in requests
                assert not any(p.is_file() for p in dry.rglob("*"))
                result["checks"].append("dry run visits without writing downloaded files")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)
                (evidence / "requests.json").write_text(json.dumps(requests, indent=2) + "\n")
            result["passed"] = True
    finally:
        (evidence / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
