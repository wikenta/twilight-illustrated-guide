"""Rebuild <lang>/data/book.js from the editable HTML chunks/prefaces.

Run after translating any file in ru/chunks/ or ru/prefaces/, or editing structure.js:
    python tools/build.py

The generated data/book.js is a plain JS bundle (no fetch/XHR required), so
en/index.html and ru/index.html work both from file:// and over HTTP.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRUCTURE = os.path.join(ROOT, 'structure.js')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)


def load_structure():
    raw = read(STRUCTURE)
    prefix, js = raw.split('=', 1)
    assert prefix.strip() == 'window.BOOK_STRUCTURE', f'unexpected structure prefix: {prefix!r}'
    return json.loads(js.strip().rstrip(';'))


def walk(node, out):
    if node['id'] != 'index':
        out.append(node)
    for c in node.get('children', []):
        walk(c, out)


def filename(i, nid):
    return f'{i:03d}-{nid}.html'


tree = load_structure()
nodes = []
walk(tree, nodes)

for lang in ('en', 'ru'):
    data = {'index': ''}
    missing = []
    for i, node in enumerate(nodes, 1):
        nid = node['id']
        subdir = 'prefaces' if node.get('children') else 'chunks'
        path = os.path.join(ROOT, lang, subdir, filename(i, nid))
        if not os.path.exists(path):
            missing.append(path)
            continue
        # Keep ../images/ paths: pages live in en/ and ru/, shared images are at repo root /images
        data[nid] = read(path)
    assert not missing, f'missing files in {lang}: {missing[:5]}'
    # Escape '<' so an accidental '</script>' inside prose can never break the bundle.
    bundle = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    write(os.path.join(ROOT, lang, 'data', 'book.js'), 'window.BOOK_DATA = ' + bundle + ';\n')
    total = sum(len(v) for v in data.values())
    print(f'{lang}: {len(data)} sections, {total:,} chars -> {lang}/data/book.js')
