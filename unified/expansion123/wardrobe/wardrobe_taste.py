"""Private, bounded wardrobe taste profile (no account/save/prompt fields), GPLv3."""
import json
import os
import tempfile
from pathlib import Path
from threading import RLock
from uuid import uuid4

COLORS = frozenset('black white gray green blue red brown beige pink purple yellow orange camo'.split())
STYLES = frozenset('casual heist gang tactical streetwear luxury cyberpunk'.split())
MAX_BYTES = 4096
NAME = 'mazen-wardrobe-taste-v1.json'
LOCK = RLock()

class ProfileError(Exception):
    pass

def blank(enabled=False):
    return dict(version=1, enabled=enabled, colors={}, styles={})

def validate(p):
    if type(p) is not dict or set(p) != {'version','enabled','colors','styles'} or type(p['version']) is not int or p['version'] != 1 or type(p['enabled']) is not bool:
        raise ProfileError('taste_bad_profile')
    for key, values in (('colors', COLORS), ('styles', STYLES)):
        obj = p[key]
        if type(obj) is not dict or not set(obj) <= values or any(type(v) is not int or not 1 <= v <= 100 for v in obj.values()):
            raise ProfileError('taste_bad_profile')
    return p

def _read(path):
    try:
        with path.open('rb') as f:
            raw = f.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return blank()
    except OSError as e:
        raise ProfileError('taste_storage_unavailable') from e
    try:
        if len(raw) > MAX_BYTES:
            raise ValueError()
        return validate(json.loads(raw))
    except (ValueError, UnicodeError, ProfileError, RecursionError) as e:
        raise ProfileError('taste_corrupt_profile') from e

def _write(path, p):
    validate(p)
    name = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.taste-', delete=False) as f:
            name = f.name
            f.write(json.dumps(p, separators=(',',':'), sort_keys=True).encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    except OSError as e:
        raise ProfileError('taste_storage_unavailable') from e
    finally:
        if name:
            try: os.unlink(name)
            except FileNotFoundError: pass
            except OSError: pass
    return p

def read(data):
    with LOCK:
        return _read(Path(data)/NAME)

def mutate(data, body):
    if type(body) is not dict:
        raise ProfileError('taste_bad_profile')
    action = body.get('action')
    keys = {'enable':{'action','enabled'}, 'reset':{'action'}, 'learn':{'action','colors','style'}, 'import':{'action','profile'}}
    if action not in keys or set(body) != keys[action]:
        raise ProfileError('taste_bad_profile')
    if action == 'enable' and type(body['enabled']) is not bool:
        raise ProfileError('taste_bad_profile')
    if action == 'learn':
        cs, style = body['colors'], body['style']
        if type(cs) is not list or len(cs) > len(COLORS) or any(type(x) is not str or x not in COLORS for x in cs) or len(set(cs)) != len(cs) or type(style) is not str or style not in STYLES:
            raise ProfileError('taste_bad_profile')
    if action == 'import':
        validate(body['profile'])
    path = Path(data)/NAME
    with LOCK:
        try:
            p = _read(path)
        except ProfileError as e:
            # Do not replace corrupt bytes automatically. A deliberate reset preserves the original in DATA.
            if str(e) != 'taste_corrupt_profile' or action != 'reset':
                raise
            try:
                os.replace(path, path.with_name(f'{NAME}.corrupt-{uuid4().hex}'))
            except OSError as err:
                raise ProfileError('taste_storage_unavailable') from err
            p = blank()
        if action == 'reset':
            p = blank(p['enabled'])
        elif action == 'enable':
            p['enabled'] = body['enabled']
        elif action == 'import':
            p = body['profile']
        elif not p['enabled']:
            return p
        else:
            for key, choices in (('colors', cs), ('styles', [style])):
                for k in choices:
                    p[key][k] = min(100, 1+p[key].get(k,0))
        return _write(path,p)
