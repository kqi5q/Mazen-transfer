"""Isolated, loopback-only MAZEN adapter for the licensed libedit code.

The native app sends one already-selected SmartSave SARC with an immutable
archive/path/revision/SHA binding. Astra's library editor operates on a private
synthetic Save Swap folder and writes only a new copy below this session's
Documents directory. The only result returned to Swift is that SARC's bytes.
"""
from __future__ import annotations

import hashlib
import hmac
import http.server
import importlib
import io
import json
import mimetypes
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

MAX_SAVE = 128 * 1024 * 1024
MAX_JSON = 4 * 1024 * 1024
LIBRARY_SLOT = "LIBRARY"
WEB_COOKIE = "mazen_xeno"
CHANGE_KEYS = {
    "src", "inv", "idx", "value", "newValue", "pick", "custom", "swap", "spot",
    "moves", "ids", "clear", "place", "allow", "picks", "tune", "repair", "wear",
    "finish", "remove", "kept", "byEditor",
}
DROP_KEYS = {"path", "dir", "base", "account", "session", "host", "token", "password", "owner"}
CSP = ("default-src 'self' data: blob:; connect-src 'self'; img-src 'self' data: blob:; "
       "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
       "font-src 'self' data:; worker-src 'self' blob:; media-src 'none'; object-src 'none'; "
       "frame-src 'none'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _same_json(a, b) -> bool:
    try:
        return json.dumps(a, sort_keys=True, separators=(",", ":"), ensure_ascii=False) == json.dumps(
            b, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError):
        return False


def _redact(value):
    if isinstance(value, dict):
        return {str(k): _redact(v) for k, v in value.items() if str(k).lower() not in DROP_KEYS}
    if isinstance(value, list):
        return [_redact(v) for v in value]
    if isinstance(value, tuple):
        return [_redact(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return None


def _load_app(data: Path):
    # app.py is namespaced; never put its engine directory on sys.path or alias
    # its modules as Save Garage's process-wide ``app``/``money``.
    key = "MAZEN_XENO_DATA"
    old = os.environ.get(key)
    os.environ[key] = str(data)
    try:
        app = importlib.import_module("garagemobile.astraxo_engine.engine.app")
    finally:
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old
    data.mkdir(parents=True, exist_ok=True)
    app.DATA = data
    app.OWNER_BUILD = False
    app.AXO_TOKEN = ""
    app.log = lambda *args, **kwargs: None
    return app


def _policy(app):
    try:
        raw = app.policy_now(test=False)
    except Exception:
        raw = {}
    release = raw.get("release") if isinstance(raw.get("release"), dict) else {}
    items = raw.get("items") if isinstance(raw.get("items"), dict) else {}
    phone = raw.get("phone") if isinstance(raw.get("phone"), dict) else {}
    test = raw.get("testMode") if isinstance(raw.get("testMode"), dict) else {}
    return {
        "owner": False,
        "testMode": {"available": False, "on": False, "account": False},
        "release": {str(k): v is True for k, v in release.items() if isinstance(k, str)},
        "trials": False,
        "phone": {"rule": "rows", "maxCars": 0, "maxRows": 0},
        "items": {"rule": "new", "max": items.get("max") if type(items.get("max")) is int else 0},
        "presetKinds": [x for x in raw.get("presetKinds", []) if x in ("set", "activity")]
            if isinstance(raw.get("presetKinds"), list) else [],
        "bodySets": False,
    }


def _safe_slot(app):
    raw = app.STATE.get("libedit")
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("inner") or "")
    if not re.fullmatch(r"SARC[0-9]{4}", name):
        return None
    policy = _policy(app)
    release = policy["release"]
    hidden = {kind for kind, enabled in release.items() if not enabled}
    if "presets" in hidden:
        hidden.add("named")
    items = []
    for item in raw.get("items", []):
        if not isinstance(item, dict) or item.get("kind") in hidden:
            continue
        safe = _redact(item)
        if isinstance(safe, dict):
            safe.pop("type", None)
            items.append(safe)
    saved = bool((raw.get("library") or {}).get("saved"))
    lib = {
        "user": "MAZEN-ST",
        "subtitle": name,
        "file": name,
        "progress": None,
        "name": "",
        "saved": saved,
        "savedName": "نسخة معدّلة" if saved else None,
        "mysaves": True,
    }
    return {
        "file": LIBRARY_SLOT,
        "inner": name,
        "subtitle": name,
        "revision": "library",
        "items": items,
        "ledger": [],
        "modified": bool(raw.get("modified")),
        "changes": _redact(raw.get("changes") or []),
        "locked": False,
        "library": lib,
        "policy": policy,
    }


def _safe_state(app):
    job = app.JOB
    status = job.get("status") if job.get("status") in ("idle", "running", "done", "error", "cancelled") else "idle"
    stage = job.get("stage") if isinstance(job.get("stage"), str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", job["stage"]) else None
    progress = job.get("progress")
    if isinstance(progress, dict):
        progress = {str(k): v for k, v in progress.items()
                    if re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", str(k)) and type(v) in (int, float, bool)}
    else:
        progress = None
    safe_job = {
        "id": int(job.get("id", 0)) if type(job.get("id", 0)) is int else 0,
        "kind": "patch" if job.get("kind") == "patch" else None,
        "status": status,
        "stage": stage,
        "progress": progress,
        "error": "editor_failed" if status == "error" else None,
        "hint": None,
        "log": [],
    }
    policy = _policy(app)
    return {
        "appName": "MAZEN-ST",
        "paired": False,
        "console": None,
        "session": None,
        "user": None,
        "accounts": [],
        "slots": [],
        "hasSession": False,
        "readyToUpload": False,
        "libedit": _safe_slot(app),
        "libeditAvailable": True,
        "libeditHidden": [],
        "policy": policy,
        "catalog": {"ok": False, "items": []},
        "phone": {"available": False, "on": False, "seen": False},
        "lab": False,
        "members": None,
        "news": {},
        "whatsNew": {},
        "sg": None,
        "ipv6": None,
        "lan": None,
        "restoring": False,
        "downloadOld": False,
        "uploaded": False,
        "job": safe_job,
        "titles": [],
    }


def _valid_relative_path(value: str) -> bool:
    if not isinstance(value, str) or not value or len(value.encode("utf-8")) > 1024 or "\\" in value or ":" in value:
        return False
    parts = value.split("/")
    return all(p and p not in (".", "..") and len(p.encode("utf-8")) <= 255 and
               not any(ord(c) < 32 or ord(c) == 127 for c in p) for p in parts)


def start(data_directory: str, token: str, ready_file: str) -> None:
    data = Path(data_directory).resolve()
    data.mkdir(parents=True, exist_ok=True)
    session_root = data / "active-session"
    shutil.rmtree(session_root, ignore_errors=True)
    app = _load_app(data)
    app.SWAP_LIB = session_root / "swaplib"
    documents = session_root / "Documents"
    app.documents_dir = lambda: documents
    app.STATE.update(console=None, paired=False, session=None, user=None, entryId=None, title=None,
                     accounts=[], slots=[], libedit=None, readyToUpload=False, exportDir=None)
    binding_lock = threading.RLock()
    active: dict | None = None
    ui_root = (Path(__file__).resolve().parent / "astraxo_engine" / "ui").resolve()

    def local_request(handler) -> bool:
        return bool(handler._local_only())

    class Handler(app.H):
        protocol_version = "HTTP/1.1"
        server_version = "MAZEN-Local-Editor"
        sys_version = ""

        def log_message(self, *args):
            return None

        def _send(self, code, obj=None, raw=None, ctype="application/json; charset=utf-8", cache="no-store"):
            # Never let source exception details (which can include paths) cross
            # the web boundary. API-specific allowlisted results remain intact.
            if isinstance(obj, dict) and "error" in obj:
                obj = {"error": str(obj.get("error") or "request_failed")[:64]}
            if isinstance(obj, dict) and isinstance(obj.get("job"), dict):
                j = obj["job"]
                obj = {"job": {k: j.get(k) for k in ("id", "status", "stage")}}
            return super()._send(code, obj=obj, raw=raw, ctype=ctype, cache=cache)

        def _web_authorized(self):
            if not local_request(self):
                return False
            cookie = self.headers.get("Cookie", "")
            supplied = next((p.split("=", 1)[1] for p in cookie.split(";")
                             if p.strip().startswith(WEB_COOKIE + "=")), "")
            return hmac.compare_digest(supplied.encode(), token.encode())

        def _native_authorized(self):
            return local_request(self) and hmac.compare_digest(
                (self.headers.get("X-Mazen-Xeno-Token") or "").encode(), token.encode())

        def _secure_headers(self):
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")

        def _send_bytes(self, code: int, data: bytes, ctype: str, cookie: bool = False):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self._secure_headers()
            if cookie:
                self.send_header("Set-Cookie", f"{WEB_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=3600")
            self.end_headers()
            if data:
                self.wfile.write(data)

        def _json(self, code: int, value):
            data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            return self._send_bytes(code, data, "application/json; charset=utf-8")

        def _read_body(self, limit: int):
            try:
                size = int(self.headers.get("Content-Length", "-1"))
            except (TypeError, ValueError):
                return None
            if size < 0 or size > limit:
                return None
            data = self.rfile.read(size)
            return data if len(data) == size else None

        def _asset(self, route_path: str):
            rel = "index.html" if route_path == "/" else unquote(route_path).lstrip("/")
            target = (ui_root / rel).resolve()
            if not target.is_relative_to(ui_root) or not target.is_file() or target.suffix.lower() not in {".html", ".js", ".css"}:
                return self._json(404, {"error": "not_found"})
            try:
                data = target.read_bytes()
            except OSError:
                return self._json(404, {"error": "not_found"})
            return self._send_bytes(200, data, mimetypes.guess_type(target.name)[0] or "application/octet-stream")

        def _identity_headers(self, identity: dict):
            self.send_header("X-Mazen-Binding", identity["id"])
            self.send_header("X-Mazen-Archive", identity["archive"])
            self.send_header("X-Mazen-Relative-Path", identity["path"])
            self.send_header("X-Mazen-Revision", str(identity["revision"]))
            self.send_header("X-Mazen-Source-SHA256", identity["sha"])

        def _native_open(self, query):
            nonlocal active
            if app.JOB.get("status") == "running":
                return self._json(409, {"error": "busy"})
            try:
                bid = query.get("binding", [""])[0]
                aid = query.get("archive", [""])[0]
                rel = query.get("path", [""])[0]
                rev = int(query.get("revision", ["-1"])[0])
                sha = query.get("sha", [""])[0].lower()
                name = query.get("name", [""])[0]
            except (TypeError, ValueError):
                return self._json(400, {"error": "bad_request"})
            if not re.fullmatch(r"[a-fA-F0-9-]{36}", bid) or not re.fullmatch(r"[a-fA-F0-9-]{36}", aid):
                return self._json(400, {"error": "bad_request"})
            if not re.fullmatch(r"SARC[0-9]{4}", name) or rel.split("/")[-1] != name or not _valid_relative_path(rel):
                return self._json(400, {"error": "bad_request"})
            if rev < 0 or not re.fullmatch(r"[0-9a-f]{64}", sha):
                return self._json(400, {"error": "bad_request"})
            raw = self._read_body(MAX_SAVE)
            if raw is None or not raw or _digest(raw) != sha:
                return self._json(400, {"error": "source_hash_mismatch"})
            try:
                app.validate_recovery(raw)
                app.money.scan(raw)
            except Exception:
                return self._json(400, {"error": "unsupported_save"})
            identity = {"id": str(uuid.UUID(bid)), "archive": str(uuid.UUID(aid)), "path": rel,
                        "revision": rev, "sha": sha, "name": name, "session": str(uuid.uuid4())}
            with binding_lock:
                if active is not None:
                    return self._json(409, {"error": "close_current_save_first"})
                shutil.rmtree(session_root, ignore_errors=True)
                swap = app.SWAP_LIB / "selected"
                save_dir = swap / "save"
                save_dir.mkdir(parents=True, exist_ok=True)
                (swap / "source.json").write_text(json.dumps({"label": "MAZEN-ST", "kind": "folder", "subtitle": name}), "utf-8")
                (save_dir / name).write_bytes(raw)
                try:
                    sources = app.swap_sources()
                    source = next((s for s in sources if Path(s.get("path", "")).resolve() == (save_dir / name).resolve()), None)
                    if not source:
                        raise ValueError("source not found")
                    app.start_job("patch", lambda: app.job_libedit_open(source["id"], mine=True))
                    deadline = time.monotonic() + 90
                    while app.JOB.get("status") == "running" and time.monotonic() < deadline:
                        time.sleep(0.05)
                    if app.JOB.get("status") != "done" or not isinstance(app.STATE.get("libedit"), dict):
                        raise ValueError("open failed")
                    slot = app.STATE["libedit"]
                    slot.setdefault("library", {})["mysaves"] = True
                    active = identity
                except Exception:
                    app.STATE["libedit"] = None
                    shutil.rmtree(session_root, ignore_errors=True)
                    return self._json(422, {"error": "save_open_failed"})
            return self._json(200, {"ok": True, "session": identity["session"]})

        def _native_close(self):
            nonlocal active
            if app.JOB.get("status") == "running":
                return self._json(409, {"error": "busy"})
            with binding_lock:
                try:
                    app.libedit_close()
                except Exception:
                    app.STATE["libedit"] = None
                active = None
                shutil.rmtree(session_root, ignore_errors=True)
            return self._json(200, {"ok": True})

        def _native_export(self, query):
            if app.JOB.get("status") == "running":
                return self._json(409, {"error": "busy"})
            with binding_lock:
                if active is None:
                    return self._json(409, {"error": "selection_changed"})
                for key in ("id", "archive", "path", "revision", "sha"):
                    if query.get(key, [None])[0] != str(active[key]):
                        return self._json(409, {"error": "selection_changed"})
                slot = app.STATE.get("libedit")
                if not isinstance(slot, dict) or slot.get("file") != LIBRARY_SLOT or slot.get("inner") != active["name"]:
                    return self._json(409, {"error": "selection_changed"})
                if not slot.get("modified"):
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", "0")
                    self.send_header("Cache-Control", "no-store")
                    self._identity_headers(active)
                    self.end_headers()
                    return
                try:
                    output = (Path(slot["dir"]) / slot["inner"]).resolve()
                    docs_root = documents.resolve()
                    if not output.is_relative_to(docs_root) or not output.is_file():
                        raise ValueError("not an editor output")
                    data = output.read_bytes()
                    if not data or len(data) > MAX_SAVE or data[:4] != b"JSAV":
                        raise ValueError("invalid result")
                    app.validate_recovery(data)
                    app.money.scan(data)
                except Exception:
                    return self._json(409, {"error": "invalid_editor_result"})
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self._identity_headers(active)
                self.end_headers()
                self.wfile.write(data)

        def do_GET(self):
            if not local_request(self):
                return self._refuse()
            route = urlsplit(self.path)
            if route.path == "/api/mazen-xeno/export":
                if not self._native_authorized():
                    return self._json(403, {"error": "forbidden"})
                return self._native_export(parse_qs(route.query, keep_blank_values=True))
            if route.path == "/api/state":
                if not self._web_authorized():
                    return self._json(401, {"error": "forbidden"})
                return self._json(200, _safe_state(app))
            if route.path == "/api/ping":
                if not self._web_authorized():
                    return self._json(401, {"error": "forbidden"})
                return self._json(200, {"app": "gta6-save-editor", "version": "MAZEN"})
            if route.path == "/":
                if not self._web_authorized():
                    q = parse_qs(route.query)
                    presented = q.get("mz_token", [""])[0]
                    if not hmac.compare_digest(presented.encode(), token.encode()):
                        return self._json(403, {"error": "forbidden"})
                    self.send_response(303)
                    self.send_header("Location", "/")
                    self.send_header("Cache-Control", "no-store")
                    self._secure_headers()
                    self.send_header("Set-Cookie", f"{WEB_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=3600")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                return self._asset(route.path)
            if not self._web_authorized():
                return self._json(403, {"error": "forbidden"})
            if route.path.startswith("/api/"):
                return self._json(403, {"error": "route_not_allowed"})
            return self._asset(route.path)

        def do_POST(self):
            if not local_request(self):
                return self._refuse()
            route = urlsplit(self.path)
            if route.path == "/api/mazen-xeno/open":
                if not self._native_authorized():
                    return self._json(403, {"error": "forbidden"})
                return self._native_open(parse_qs(route.query, keep_blank_values=True))
            if route.path == "/api/mazen-xeno/close":
                if not self._native_authorized():
                    return self._json(403, {"error": "forbidden"})
                if self._read_body(1024) is None:
                    return self._json(400, {"error": "bad_request"})
                return self._native_close()
            if not self._web_authorized():
                return self._json(403, {"error": "forbidden"})
            if route.path not in ("/api/patch", "/api/catalog", "/api/wardrobe_list", "/api/libedit_close"):
                return self._json(403, {"error": "route_not_allowed"})
            raw = self._read_body(MAX_JSON)
            if raw is None:
                return self._json(413, {"error": "request_too_large"})
            try:
                body = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                return self._json(400, {"error": "bad_json"})
            if not isinstance(body, dict):
                return self._json(400, {"error": "bad_request"})
            if route.path == "/api/libedit_close":
                if body:
                    return self._json(400, {"error": "bad_request"})
                try:
                    app.libedit_close()
                except Exception:
                    return self._json(409, {"error": "busy"})
                return self._json(200, {"ok": True})
            if route.path in ("/api/catalog", "/api/wardrobe_list"):
                if body.get("slot") != LIBRARY_SLOT or set(body) - {"slot", "kind", "inv"}:
                    return self._json(400, {"error": "bad_request"})
                if type(body.get("inv", 0)) is not int or body.get("inv", 0) not in (0, 1):
                    return self._json(400, {"error": "bad_request"})
                if route.path == "/api/catalog" and body.get("kind") not in ("vehicles", "weapons", "outfits"):
                    return self._json(400, {"error": "bad_request"})
            if route.path == "/api/patch":
                allowed = {"slot", "changes", "libName", "libMode"}
                if set(body) - allowed or body.get("slot") != LIBRARY_SLOT or not isinstance(body.get("changes"), list):
                    return self._json(400, {"error": "bad_request"})
                if len(body["changes"]) > 1024 or len(str(body.get("libName", ""))) > 60:
                    return self._json(400, {"error": "bad_request"})
                slot = app.STATE.get("libedit")
                rows = slot.get("items", []) if isinstance(slot, dict) else []
                for change in body["changes"]:
                    if not isinstance(change, dict) or set(change) - CHANGE_KEYS:
                        return self._json(400, {"error": "bad_change"})
                    if not all(k in change for k in ("inv", "idx", "value", "newValue")):
                        return self._json(400, {"error": "bad_change"})
                    if (("src" in change and (not isinstance(change["src"], str) or len(change["src"]) > 64)) or
                            type(change["inv"]) is not int or change["inv"] not in (0, 1) or
                            type(change["idx"]) is not int or change["idx"] < 0):
                        return self._json(400, {"error": "bad_change"})
                    row = next((r for r in rows if isinstance(r, dict) and r.get("src") == change.get("src") and
                                r.get("inv") == change["inv"] and r.get("idx") == change["idx"]), None)
                    if row is None or not _same_json(row.get("value"), change.get("value")):
                        return self._json(409, {"error": "stale_change"})
                # Never permit the owner's overwrite mode in a user-facing build.
                body["libMode"] = "new"
                body["changes"] = [{k: v for k, v in c.items() if k in CHANGE_KEYS} for c in body["changes"]]
            # Replay the already bounded, validated JSON for the official handler.
            self.rfile = io.BytesIO(json.dumps(body, ensure_ascii=False).encode("utf-8"))
            self.headers.replace_header("Content-Length", str(len(self.rfile.getvalue())))
            return super().do_POST()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    port = int(server.server_address[1])
    ready = Path(ready_file)
    ready.parent.mkdir(parents=True, exist_ok=True)
    temp = ready.with_name("." + ready.name + ".tmp")
    temp.write_text(json.dumps({"port": port}), encoding="utf-8")
    os.replace(temp, ready)
    server.serve_forever()
