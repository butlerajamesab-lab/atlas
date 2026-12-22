"""Shared reader for the national slices (plain bundle folders or compact folders holding bundle.zip). Read-only. No network."""
import hashlib, json, os, zipfile
BUNDLES = '/mnt/project-files/export-format/bundles'
def _zip(folder):
    p = f'{BUNDLES}/{folder}/bundle.zip'
    return zipfile.ZipFile(p) if os.path.exists(p) else None
def seal_of(folder):
    z = _zip(folder)
    if z: return hashlib.sha256(z.read('SHA256SUMS')).hexdigest()
    return hashlib.sha256(open(f'{BUNDLES}/{folder}/bundle/SHA256SUMS', 'rb').read()).hexdigest()
def read_json(folder, name):
    z = _zip(folder)
    if z: return json.loads(z.read(f'data/{name}'))
    return json.load(open(f'{BUNDLES}/{folder}/bundle/data/{name}'))
def read_records(folder): return read_json(folder, 'records.json')
def read_entities(folder): return read_json(folder, 'entities.json')
