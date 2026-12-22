"""Rebuild <lang>/data/book.js from the editable HTML chunks/prefaces.

Run after translating any file in ru/chunks/, ru/prefaces/ or ru/toc.js:
    python tools/build.py

The generated data/book.js is a plain JS bundle (no fetch/XHR required), so
en/index.html and ru/index.html work both from file:// and over HTTP.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STRUCTURE = os.path.join(ROOT, 'source', 'structure.json')


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)


def flatten(node, out, order):
    out.append(node)
    order.append(node['id'])
    for c in node['children']:
        flatten(c, out, order)


tree = json.loads(read(STRUCTURE))
nodes = []
order = []
flatten(tree, nodes, order)

for lang in ('en', 'ru'):
    data = {}
    missing = []
    for node in nodes:
        nid = node['id']
        if nid == 'index':
            data[nid] = ''
            continue
        subdir = 'prefaces' if node['children'] else 'chunks'
        path = os.path.join(ROOT, lang, subdir, nid + '.html')
        if not os.path.exists(path):
            missing.append(path)
            continue
        html = read(path).replace('src="../images/', 'src="images/')
        html = html.replace('xlink:href="../images/', 'xlink:href="images/')
        data[nid] = html
    assert not missing, f'missing files in {lang}: {missing[:5]}'
    # Escape '<' so an accidental '</script>' inside prose can never break the bundle.
    bundle = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    write(os.path.join(ROOT, lang, 'data', 'book.js'), 'window.BOOK_DATA = ' + bundle + ';\n')
    total = sum(len(v) for v in data.values())
    print(f'{lang}: {len(data)} sections, {total:,} chars -> {lang}/data/book.js')
