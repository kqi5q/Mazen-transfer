"""MAZEN-ST local vehicle gallery: only validated Save Garage share codes."""
import hashlib, json, os, threading
from pathlib import Path
from tempfile import NamedTemporaryFile
import featurelib as fl
import vehicleshare as vs

_LOCK = threading.Lock()
MAX_ENTRIES = 50
MAX_JSON = 1024 * 1024
FORMAT = 'mazen-vehicle-gallery-v1'

def _refuse(message):
    raise fl.FeatureError('gallery_invalid', message)

def entry(code):
    if not isinstance(code, str) or not code.startswith(('SGV2-', 'SGV1-')) or len(code) > 16000:
        _refuse('Invalid vehicle code')
    car = vs.read({'code': code})[0]
    # Catalog checks enforce supported parts and reject foreign rows/trackers.
    check = vs.catalogue_check(car)
    if check.get('skipped'):
        _refuse('This vehicle includes parts with no supported slot')
    canonical = vs.encode(car, use_base=False)
    return {'id': hashlib.sha256(canonical.encode()).hexdigest(),
            'code': canonical, 'model': car['model']}

def validate(raw):
    if not isinstance(raw, dict) or set(raw) != {'format', 'vehicles'} or raw['format'] != FORMAT:
        _refuse('Unknown gallery format')
    if not isinstance(raw['vehicles'], list) or len(raw['vehicles']) > MAX_ENTRIES:
        _refuse('Gallery limit exceeded')
    rows = {}
    for row in raw['vehicles']:
        if not isinstance(row, dict) or set(row) != {'code'}:
            _refuse('Unexpected gallery metadata')
        e = entry(row['code'])
        rows[e['id']] = e
    return rows

def schema(rows):
    return {'format': FORMAT, 'vehicles': [{'code': x['code']} for x in rows.values()]}

def request(path, body):
    path = Path(path)
    if not isinstance(body, dict) or body.get('action') not in {'list', 'save', 'delete', 'import'}:
        _refuse('Invalid gallery action')
    with _LOCK:
        if path.exists():
            try:
                if path.stat().st_size > MAX_JSON:
                    _refuse('Existing gallery too large')
                rows = validate(json.loads(path.read_text('utf-8')))
            except (ValueError, OSError) as exc:
                _refuse('Existing gallery is unreadable; it was not overwritten')
        else:
            rows = {}
        action = body['action']
        if action == 'list':
            return {'vehicles': list(rows.values()), 'backup': schema(rows)}
        if action == 'save':
            e = entry(body.get('code'))
            rows[e['id']] = e
        elif action == 'delete':
            if not isinstance(body.get('id'), str):
                _refuse('Invalid vehicle ID')
            rows.pop(body['id'], None)
        else:
            raw = body.get('backup')
            if not isinstance(raw, str) or len(raw.encode('utf8')) > MAX_JSON:
                _refuse('Invalid gallery backup size')
            try:
                rows.update(validate(json.loads(raw)))
            except ValueError:
                _refuse('Invalid gallery backup')
        if len(rows) > MAX_ENTRIES:
            _refuse('Gallery full')
        out = json.dumps(schema(rows), separators=(',', ':'))
        if len(out.encode()) > MAX_JSON:
            _refuse('Gallery too large')
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
                temp = Path(f.name)
                f.write(out)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return {'vehicles': list(rows.values()), 'backup': schema(rows)}
