"""MAZEN-ST embedded Save Garage service; private, authenticated loopback only."""
import importlib.util
import json
import os
import re
import secrets
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

def run():
    # The native launcher disables SIGPIPE; CPython is started on a worker thread.
    root = Path(__file__).resolve().parent / 'upstream'
    data = Path(os.environ['MAZEN_GARAGE_DATA']).resolve()
    data.mkdir(parents=True, exist_ok=True)
    token = os.environ['MAZEN_GARAGE_TOKEN']
    ready = data / 'ready.json'
    binding_file = data / 'editor-binding.json'
    os.environ.update(SAVEGARAGE_HOST='127.0.0.1', SAVEGARAGE_PORT='0',
        SAVEGARAGE_TOKEN=token, SAVEGARAGE_NO_BROWSER='1', SAVEGARAGE_DESKTOP='1', SAVEGARAGE_VELOCITY='off',
        XDG_DATA_HOME=str(data), SAVEGARAGE_SHELL='ios/1.0')
    sys.path[:0] = [str(root / p) for p in ('engine', 'engine/workers', 'vendor')]
    spec = importlib.util.spec_from_file_location('app', root/'engine/app.py')
    app = importlib.util.module_from_spec(spec)
    sys.modules['app'] = app
    spec.loader.exec_module(app)
    app.DATA.mkdir(parents=True, exist_ok=True)
    app.load_signin()
    app.keep_limits()
    # The licensed libedit code runs in a namespaced package with its own
    # storage root, loopback port, readiness marker, and native bridge token.
    # Save Garage keeps its existing `app`, `money`, and service contract.
    try:
        from .xeno_service import start as start_xeno
        xeno_data = data / 'xeno-editor'
        xeno_ready = data / 'xeno-ready.json'
        xeno_ready.unlink(missing_ok=True)
        xeno_token = os.environ['MAZEN_XENO_TOKEN']
        threading.Thread(target=start_xeno,
            args=(str(xeno_data), xeno_token, str(xeno_ready)),
            name='mazen-xeno-loopback', daemon=True).start()
    except Exception:
        # An unavailable second editor must not take down Save Garage.
        pass
    from garagemobile.local_resume import LocalResume
    resume = LocalResume(app)
    binding = {}
    def atomic_json(path, value):
        temp = path.with_name('.' + path.name + secrets.token_hex(8))
        try:
            temp.write_text(json.dumps(value), encoding='utf-8')
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    def remember(value):
        binding.clear()
        binding.update(value)
        atomic_json(binding_file, binding)
    def active():
        return (binding and app.STATE.get('localEdit') and
            str(app.STATE.get('session')) == binding.get('session') and
            len(app.STATE.get('slots') or []) == 1 and
            app.STATE['slots'][0]['inner'] == binding.get('name'))
    try:
        old = json.loads(binding_file.read_text())
        marker = json.loads(resume.marker.read_text())
        if Path(old['session']).name == marker['session'] and old['name'] == marker['name']:
            old['changed'] = old.get('changed',False) or (Path(old['session'])/'edited'/old['name']).is_file()
        else:
            old = {}
    except (OSError, ValueError, TypeError, KeyError):
        old = {}
    if resume.restore() and old:
        old['session'] = str(app.STATE['session'])
        remember(old)
    class Handler(app.H):
        protocol_version = 'HTTP/1.1'
        timeout = 15
        def log_request(self, *args): pass
        def end_headers(self):
            if self.command != 'GET' or self.path.startswith('/api/'):
                self.send_header('Connection', 'close')
            super().end_headers()
        def _native(self):
            return self._local_only() and self.headers.get('X-SaveGarage-Token') == token
        def do_POST(self):
            route = urlsplit(self.path)
            if route.path in ('/api/local-garlic-backups/upload','/api/local-garlic-backups/restore','/api/velocity/settings'):
                self._answered = False
                return self._send(403, {'error':'native_transfer_only'})
            try:
                if route.path not in ('/api/mazen/open','/api/mazen/close'):
                    return super().do_POST()
                self._answered = False
                if not self._native(): return self._send(403, {'error':'forbidden'})
                with app.LOCK:
                    if app.JOB.get('status') == 'running':
                        return self._send(409, {'error':'busy'})
                    if route.path.endswith('/close'):
                        if app.STATE.get('localEdit'):
                            app.close_decrypted(app.STATE['selectionId'])
                        remember({})
                        resume.capture(clear=True)
                        return self._send(200, {'ok':True})
                    q = parse_qs(route.query)
                    name, bid = q.get('name',[''])[0], q.get('binding',[''])[0]
                    size = int(self.headers.get('Content-Length','0'))
                    if not re.fullmatch(r'SARC[0-9]{4}', name) or not re.fullmatch(r'[0-9a-fA-F-]{36}',bid) or not 0 < size <= app.MAX_RECOVERY:
                        return self._send(400, {'error':'bad_request'})
                    raw = self.rfile.read(size)
                    if len(raw) != size: return self._send(400, {'error':'incomplete'})
                    app.validate_recovery(raw)
                    if app.STATE.get('localEdit'):
                        return self._send(409, {'error':'close_current_save_first'})
                    app.open_decrypted(name, raw)
                    remember({'id':bid, 'name':name, 'session':str(app.STATE['session']), 'changed':False})
                    resume.capture()
                    return self._send(200, {'selectionId':app.STATE['selectionId']})
            except app.Fail as exc:
                return self._send_fail(exc)
            except (ValueError, OSError):
                return self._send(409, {'error':'invalid_save'})
            finally:
                if route.path not in ('/api/mazen/open','/api/mazen/close'):
                    resume.capture(clear=route.path in ('/api/local-close','/api/local-delete'))
        def do_GET(self):
            route = urlsplit(self.path)
            if route.path == '/api/local-garlic-backups':
                self._answered = False
                if not self._local_only(): return self._send(403, {'error':'forbidden'})
                return self._send(200, {'available':False})
            if route.path != '/api/mazen/export':
                return super().do_GET()
            self._answered = False
            if not self._native(): return self._send(403, {'error':'forbidden'})
            with app.LOCK:
                if not active() or parse_qs(route.query).get('binding') != [binding.get('id')]:
                    return self._send(409, {'error':'selection_changed'})
                if app.JOB.get('status') == 'running':
                    return self._send(409, {'error':'busy'})
                slot = app.STATE['slots'][0]
                if slot.get('modified') and not binding.get('changed'):
                    remember({**binding, 'changed':True})
                if not binding.get('changed'):
                    return self._send(200, raw=b'', ctype='application/octet-stream')
                try:
                    result = app.local_result(slot).read_bytes()
                    app.validate_recovery(result)
                    return self._send(200, raw=result, ctype='application/octet-stream')
                except (OSError, app.Fail, ValueError):
                    return self._send(409, {'error':'invalid_save'})
    with app.ThreadingHTTPServer(('127.0.0.1',0), Handler) as server:
        app.SRV['s'] = server
        atomic_json(ready, {'port':server.server_address[1]})
        server.serve_forever()

if __name__ == '__main__':
    run()
