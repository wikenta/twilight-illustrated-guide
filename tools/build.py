"""Rebuild <lang>/data/book.js from editable HTML chunks and prefaces.

Usage:
    python tools/build.py

English ('en') acts as the single source of truth. If a chunk or preface is
missing in any target language (e.g., 'ru'), the English version is used as a
fallback. The output is a standalone JS bundle that works both via file://
and HTTP.
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

# Конфигурация проекта
ROOT = Path(__file__).resolve().parent.parent
STRUCTURE_FILE = ROOT / 'structure.js'

SOURCE_LANG = 'en'
TARGET_LANGS = ['ru']  # Новые языки достаточно просто добавить в этот список


def load_structure() -> dict:
    """Читает structure.js и извлекает JSON-дерево оглавления."""
    raw = STRUCTURE_FILE.read_text(encoding='utf-8')
    prefix, js_payload = raw.split('=', 1)
    assert prefix.strip() == 'window.BOOK_STRUCTURE', f'Unexpected prefix: {prefix!r}'
    return json.loads(js_payload.strip().rstrip(';'))


def flatten_nodes(node: dict) -> list[dict]:
    """Превращает вложенное дерево разделов в плоский список."""
    nodes = []
    if node['id'] != 'index':
        nodes.append(node)
    for child in node.get('children', []):
        nodes.extend(flatten_nodes(child))
    return nodes


def get_relative_chunk_path(index: int, node: dict) -> Path:
    """Определяет относительный путь до HTML-файла (prefaces или chunks)."""
    subdir = 'prefaces' if node.get('children') else 'chunks'
    filename = f'{index:03d}-{node["id"]}.html'
    return Path(subdir) / filename


def build_language_bundle(lang: str, nodes: list[dict]) -> None:
    """Собирает data/book.js для конкретного языка с фолбэком на SOURCE_LANG."""
    data = {'index': ''}
    missing_in_source = []
    fallbacks_used = 0

    for i, node in enumerate(nodes, start=1):
        rel_path = get_relative_chunk_path(i, node)
        lang_file = ROOT / lang / rel_path
        source_file = ROOT / SOURCE_LANG / rel_path

        if lang_file.exists():
            data[node['id']] = lang_file.read_text(encoding='utf-8')
        elif lang != SOURCE_LANG and source_file.exists():
            data[node['id']] = source_file.read_text(encoding='utf-8')
            fallbacks_used += 1
        else:
            missing_in_source.append(str(rel_path))

    if missing_in_source:
        raise FileNotFoundError(
            f'Missing required {SOURCE_LANG!r} files: {missing_in_source[:5]}'
        )

    # Экранируем '<', чтобы случайный тег '</script>' в тексте не сломал JS-бандл
    json_str = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    safe_bundle = json_str.replace('<', '\\u003c')

    output_file = ROOT / lang / 'data' / 'book.js'
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(f'window.BOOK_DATA = {safe_bundle};\n', encoding='utf-8', newline='\n')

    # Вывод статистики
    total_chars = sum(len(text) for text in data.values())
    fallback_note = f' (fallback to {SOURCE_LANG}: {fallbacks_used})' if fallbacks_used else ''
    print(f'{lang}: {len(data)} sections, {total_chars:,} chars -> {lang}/data/book.js{fallback_note}')


def main() -> None:
    tree = load_structure()
    nodes = flatten_nodes(tree)

    # Всегда собираем эталонный язык первым, затем все целевые
    all_langs = [SOURCE_LANG, *TARGET_LANGS]
    for lang in all_langs:
        build_language_bundle(lang, nodes)


if __name__ == '__main__':
    main()
