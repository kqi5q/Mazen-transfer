#!/usr/bin/env python3
"""Exercise the isolated MAZEN editor against a synthetic SARC; no player data or network calls."""
from __future__ import annotations

import hashlib
import http.cookiejar
import importlib
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: test_xeno_service.py <staged-garagemobile> <simulator_fixture.bin>")
    package = Path(sys.argv[1]).resolve()
    fixture = Path(sys.argv[2]).resolve()
    sys.path.insert(0, str(package.parent))
    import garagemobile.xeno_service as service

    original = fixture.read_bytes()
    token = "test-" + os.urandom(24).hex()
    with tempfile.TemporaryDirectory(prefix="mazen-xeno-test-") as temporary:
        root = Path(temporary)
        ready = root / "ready.json"
        startup_error: list[str] = []

        def start_service():
            try:
                service.start(str(root / "data/xeno-editor"), token, str(ready))
            except BaseException as error:
                startup_error.append(f"{type(error).__name__}: {error}")

        thread = threading.Thread(target=start_service, daemon=True)
        thread.start()
        # First import of the full namespaced editor is slower on hosted macOS
        # runners than Linux; readiness still has a bounded deadline.
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not ready.is_file():
            if startup_error:
                raise AssertionError("service startup failed: " + startup_error[0])
            if not thread.is_alive():
                break
            time.sleep(.05)
        assert ready.is_file(), "service did not become ready" + (f": {startup_error[0]}" if startup_error else " (startup thread still running)")
        port = json.loads(ready.read_text())["port"]
        base = f"http://127.0.0.1:{port}"

        def request(path: str, *, body: bytes | None = None, native: bool = False, cookie: bool = False):
            headers = {}
            if native:
                headers["X-Mazen-Xeno-Token"] = token
            if cookie:
                headers["Cookie"] = f"mazen_xeno={token}"
            req = urllib.request.Request(base + path, data=body, headers=headers)
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=30) as response:
                    return response.status, response.read(), response.headers
            except urllib.error.HTTPError as error:
                return error.code, error.read(), error.headers

        status, _, _ = request("/api/state")
        assert status == 401, f"state without session cookie accepted: {status}"
        status, data, _ = request("/api/state", cookie=True)
        assert status == 200, data
        state = json.loads(data)
        assert state["appName"] == "MAZEN-ST" and state["libedit"] is None

        identity = {
            "binding": "12345678-1234-4234-8234-123456789012",
            "archive": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "path": "synthetic/SARC0007",
            "revision": "0",
            "sha": hashlib.sha256(original).hexdigest(),
            "name": "SARC0007",
        }
        query = urllib.parse.urlencode(identity)
        status, data, _ = request("/api/mazen-xeno/open?" + query, body=original, native=True)
        assert status == 200, data
        active_root = root / "data/xeno-editor/active-session"
        app = importlib.import_module("garagemobile.astraxo_engine.engine.app")
        source_file = Path(app.STATE["libedit"]["dir"]) / "SARC0007"
        assert source_file.read_bytes() == original

        status, data, _ = request("/api/state", cookie=True)
        assert status == 200, data
        state = json.loads(data)
        slot = state["libedit"]
        assert slot["file"] == "LIBRARY" and slot["inner"] == "SARC0007"
        assert slot["policy"]["items"]["rule"] == "new"
        assert "dir" not in slot and "account" not in slot
        row = next(item for item in app.STATE["libedit"]["items"] if item.get("kind") == "cash")
        change = {"inv": row["inv"], "idx": row["idx"], "value": row["value"], "newValue": row["value"] + 1}
        if "src" in row:
            change["src"] = row["src"]
        body = json.dumps({"slot": "LIBRARY", "libMode": "overwrite", "changes": [change]}).encode()
        status, data, _ = request("/api/patch", body=body, cookie=True)
        assert status == 200, data
        for _ in range(240):
            status, data, _ = request("/api/state", cookie=True)
            assert status == 200, data
            job = json.loads(data)["job"]
            if job["status"] != "running":
                assert job["status"] == "done", job
                break
            time.sleep(.05)
        else:
            raise AssertionError("patch job timed out")

        docs = (active_root / "Documents/GTA VI Saves").resolve()
        output_file = Path(app.STATE["libedit"]["dir"]) / "SARC0007"
        assert output_file.is_file() and output_file.resolve().is_relative_to(docs), f"missing isolated new copy: {output_file} (expected below {docs})"
        output = output_file.read_bytes()
        assert output != original and source_file.read_bytes() == original
        status, data, headers = request("/api/mazen-xeno/export?" + urllib.parse.urlencode({
            "id": identity["binding"], "archive": identity["archive"], "path": identity["path"],
            "revision": "0", "sha": identity["sha"]}), native=True)
        assert status == 200 and data == output, (status, len(data), len(output))
        assert headers["X-Mazen-Binding"] == identity["binding"]
        assert headers["X-Mazen-Archive"] == identity["archive"]
        assert headers["X-Mazen-Relative-Path"] == identity["path"]
        assert headers["X-Mazen-Revision"] == "0" and headers["X-Mazen-Source-SHA256"] == identity["sha"]

        bad = urllib.parse.urlencode({**identity, "revision": "1"})
        status, _, _ = request("/api/mazen-xeno/export?" + bad, native=True)
        assert status == 409, f"stale revision was accepted: {status}"
        for path in ("/api/save_as_file", "/api/local-file", "/api/mazen/open"):
            status, _, _ = request(path, body=b"{}", cookie=True)
            assert status == 403 or status == 404, f"unapproved route {path} returned {status}"
        status, _, _ = request("/api/mazen-xeno/close", body=b"{}", native=True)
        assert status == 200
        assert fixture.read_bytes() == original and not active_root.exists()
    print("PASS: synthetic SARC open/edit/new-copy/export identity, source immutability, auth, stale-revision and route denial")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
