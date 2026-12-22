"""One-time conversion of the original single-file HTML into a hierarchical
tree of atomic chunks + TOC + language folders.

Run: python tools/parse_source.py
Does NOT overwrite existing translations in ru/ (only creates missing files).
"""
import html
import json
import os
import re
import shutil
import sys
from bs4 import BeautifulSoup, Tag

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, 'source', 'original.html')
STRUCTURE = os.path.join(ROOT, 'source', 'structure.json')

soup = BeautifulSoup(open(SOURCE, encoding='utf-8').read(), 'html.parser')
blocks = []
for sec in soup.body.find_all('section'):
    sp = sec.find('span') or sec
    for c in sp.children:
        if isinstance(c, Tag):
            blocks.append(c)


def text(i):
    return ' '.join(blocks[i].get_text(' ', strip=True).split())


def full_bold(i):
    t = text(i)
    bold = ' '.join(''.join(x.get_text() for x in blocks[i].find_all('strong')).split())
    return bool(t) and t == bold


def raw(i):
    return str(blocks[i]).strip()


def slug(s):
    s = s.lower()
    s = s.replace('‘', '').replace('’', '').replace('"', '').replace('“', '').replace('”', '')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'section'


ACRONYMS = {'AMG', 'BMW', 'S55', 'S60R', 'V12', 'M3', 'XL250', 'F430', 'III', 'II', 'IV', 'VI', 'VII', 'VIII'}


def smart_title(s):
    s = ' '.join(s.split())
    if any(c.islower() for c in s if c.isalpha()):
        return s
    s = re.sub(r"(?<![\w‘’'])([a-z])", lambda m: m.group(1).upper(), s.lower())
    return ' '.join(w.upper() if w.upper() in ACRONYMS else w for w in s.split())


# ---------------------------------------------------------------------------
# Heading list: (block_index, level, title)
# level 1 = part, 2 = section, 3 = subsection, 4 = atomic item (deepest)
# ---------------------------------------------------------------------------
H = []


def add(i, level, title, printed=True):
    title = smart_title(' '.join(title.split()))
    H.append((i, level, title, printed))


# --- Part 1: front matter & introduction (0..29) ---
add(0, 1, 'Cover & Introduction', printed=False)
add(8, 2, smart_title(text(8)))
add(14, 2, text(14))

# --- Part 2: interview (30..942) ---
add(30, 1, 'Interview with Stephenie Meyer and Shannon Hale', printed=False)
add(31, 2, smart_title(text(31)))
for i in range(32, 943):
    t = text(i)
    if t.startswith('On ') and full_bold(i) and len(t) < 60 and not t.endswith(':'):
        add(i, 2, smart_title(t))

# --- Part 3: Vampires (943..4470) ---
add(943, 1, 'Vampires', printed=False)
add(945, 2, 'Vampire Nature', printed=False)
for i, title in [
    (948, 'PHYSICAL CHARACTERISTICS'),
    (996, 'ABILITIES AND LIMITATIONS'),
    (1011, 'SUPERNATURAL ABILITIES'),
    (1023, 'NEWBORN VAMPIRES'),
    (1030, 'THE TRANSFORMATION PROCESS'),
    (1047, 'VAMPIRE HISTORY'),
    (1063, 'VAMPIRE LAW'),
    (1106, 'VAMPIRE MYTHS'),
    (1148, 'VAMPIRE LIFESTYLES AND PSYCHOLOGY'),
    (1167, 'VAMPIRE HYBRIDS'),
]:
    assert text(i) == title, (i, text(i))
    add(i, 3, title)

COVEN_RANGES = [
    (1184, 2105, 'The Cullen Coven'),
    (2106, 2654, 'The Volturi Coven'),
    (2655, 2751, 'The Amazon Coven'),
    (2752, 3038, 'The Denali Coven'),
    (3039, 3241, 'The Egyptian Coven'),
    (3242, 3387, 'The Irish Coven'),
    (3388, 3627, 'James‘s Coven'),
    (3628, 3736, 'The Mexican Coven'),
    (3737, 3955, 'Riley‘s Coven'),
    (3956, 4053, 'The Romanian Coven'),
    (4054, 4316, 'The Nomads'),
    (4317, 4470, 'Joham and the Vampire Hybrids'),
]
for start, end, title in COVEN_RANGES:
    assert text(start) == title, (start, text(start), title)
    add(start, 2, title)

# Named character profiles: explicit short all-caps headings OR "NAME: ..." fields.
# Where both exist (Volturi, packs, humans), the explicit heading wins; the
# NAME field is kept inside the chunk and used to derive a readable title.
NAME_RE = re.compile(r'^NAME\s*:\s*(.+)$', re.I)


def name_field_title(i):
    t = text(i)
    m = NAME_RE.match(t)
    if not m:
        return None
    val = m.group(1)
    # Some lines concatenate the next field without an empty line.
    val = re.split(r'\s+(?:DATE OF BIRTH|DATE OF TRANSFORMATION|PLACE OF ORIGIN|HAIR COLOR|EYE COLOR|HEIGHT|QUILEUTE STATUS)\s*:', val)[0]
    val = re.sub(r'\s+', ' ', val).strip().rstrip(',;')
    # Strip parenthetical aliases and birth names for a clean TOC label.
    val = re.sub(r'\s*\([^)]*\)', '', val).strip()
    val = re.sub(r',\s*born\s+.*$', '', val, flags=re.I).strip()
    preferred = re.search(r';\s*preferred name:\s*([^;]+)', val, re.I)
    if preferred:
        primary = val.split(';')[0].strip().split()
        surname = primary[-1] if len(primary) > 1 else ''
        val = (preferred.group(1).strip() + (' ' + surname if surname else '')).strip()
    else:
        val = val.split(';')[0].strip()
    return val if val and len(val) < 60 else None


EXCLUDE_HEADING = re.compile(
    r'^(FAMOUS QUOTE|OTHER |OTHERS |BY THE |Q\.|HEIGHT|DATE OF|NAME|COLOR|ENGINE|HORSEPOWER|TORQUE|REDLINE|PHYSICAL|EDUCATION|SPECIAL|HOBBIES|VEHICLE|FAMILY|PERSONAL)\b',
    re.I)


def add_characters(start, end, level):
    """Find character starts inside [start+1, end]."""
    cands = []
    for i in range(start + 1, end + 1):
        t = text(i)
        if not t:
            continue
        nft = name_field_title(i)
        if nft:
            cands.append((i, 'name', nft))
        elif (full_bold(i) and t.isupper() and len(t) <= 32
              and re.fullmatch(r"[A-Z0-9 ‘’\-\.]+", t)
              and not EXCLUDE_HEADING.match(t)
              and any(name_field_title(j) or text(j).startswith('DATE OF BIRTH')
                      for j in range(i + 1, min(i + 9, end + 1)))):
            cands.append((i, 'heading', smart_title(t)))
    # Merge NAME fields that immediately follow an explicit name heading.
    merged = []
    for c in cands:
        if merged and c[1] == 'name' and merged[-1][1] == 'heading' and c[0] - merged[-1][0] <= 8:
            continue
        merged.append(c)
    for i, kind, title in merged:
        add(i, level, title)


# Cullens: profiles start with NAME: fields, level 3
add_characters(1184, 2086, 3)
assert text(2087) == 'The Cullen Home'
add(2087, 3, text(2087))

# Volturi coven: Aro/Caius/Marcus + other members (L3), Guard as L3 with L4 characters
for i, level, title in [
    (2143, 3, smart_title(text(2143))),
    (2219, 3, smart_title(text(2219))),
    (2270, 3, smart_title(text(2270))),
    (2308, 3, smart_title(text(2308))),
    (2314, 3, text(2314)),
]:
    assert text(i) == title or text(i) == title.upper(), (i, text(i))
    add(i, level, title)
add_characters(2314, 2585, 4)
for i, title in [
    (2586, 'OTHER MEMBERS OF THE VOLTURI GUARD'),
    (2606, 'OTHERS WHO SERVE THE VOLTURI'),
    (2629, 'The Volturi Lair'),
]:
    assert text(i) == title, (i, text(i))
    add(i, 3, smart_title(title))

# Other covens: characters as L3
for start, end, title in COVEN_RANGES[2:]:
    add_characters(start, end, 3)

# --- Part 4: Werewolves (4471..5387) ---
add(4471, 1, 'Werewolves', printed=False)
add(4474, 2, text(4474))
add(4494, 2, text(4494))
for i, title in [
    (4504, 'INHERITANCE'),
    (4528, 'PHYSICAL CHARACTERISTICS'),
    (4538, 'ABILITIES'),
    (4570, 'LIFESTYLE AND BEHAVIOR'),
    (4605, 'ANCIENT QUILEUTE HISTORY'),
    (4613, 'HISTORY WITH THE CULLENS'),
]:
    assert text(i) == title
    add(i, 3, title)
for start, end, title in [
    (4638, 4947, 'The Black Pack'),
    (4948, 5160, 'The Uley Pack'),
    (5161, 5387, 'The Tribe'),
]:
    assert text(start) == title
    add(start, 2, title)
    add_characters(start, end, 3)

# --- Part 5: Humans (5388..5863) ---
add(5388, 1, 'Humans of Forks and Beyond', printed=False)
add(5390, 2, text(5390))
add_characters(5390, 5863, 3)
for i, title in [
    (5745, 'Teachers at Forks High School'),
    (5761, 'Other Students at Forks High School'),
    (5773, 'Other Residents of Forks'),
    (5797, 'Residents of Seattle'),
    (5852, 'Residents of Brazil'),
]:
    assert text(i) == title
    # remove NAME-based headings already added inside these mini-sections
    H[:] = [h for h in H if not (i < h[0] < (5749 if i == 5745 else 5761 if i == 5761 else 5773 if i == 5773 else 5852 if i == 5797 else 5864))]
    add(i, 2, title)

# --- Part 6: Timeline (5864..5889) ---
add(5864, 1, 'Timeline')

# --- Part 7: Chapter-by-chapter guide (5890..7121) ---
add(5890, 1, 'Chapter-by-Chapter Guide', printed=False)
BOOK_STARTS = [(5893, 'Twilight', 6128), (6129, 'New Moon', 6407),
               (6408, 'Eclipse', 6692), (6693, 'Breaking Dawn', 7121)]
for start, title, end in BOOK_STARTS:
    assert text(start) == title
    add(start, 2, title)
    for i in range(start + 1, end + 1):
        t = text(i)
        if re.match(r'^CHAPTER\s+\d+(?:,\s*BOOK\s+\w+\s*[—-]\s*\w+)?$', t, re.I) or t.upper() == 'EPILOGUE':
            add(i, 3, t.title() if t.isupper() else t)

# --- Part 8: Cars (7122..7441) ---
add(7122, 1, 'Cars', printed=False)
CAR_STARTS = [7126, 7148, 7173, 7198, 7226, 7253, 7280, 7306, 7329, 7354, 7378]
for i in CAR_STARTS:
    add(i, 2, smart_title(text(i)))
add(7406, 2, 'Jacob and Bella: Harley Sprint/Honda XL250')

# --- Part 9: Playlist (7442..8357) ---
add(7442, 1, 'The Twilight Saga Playlist', printed=False)
for i, title in [
    (7450, 'Twilight'),
    (7546, 'New Moon'),
    (7685, 'New Moon ALTERNATES'),
    (7774, 'Eclipse'),
    (7939, 'Breaking Dawn BOOK ONE'),
    (8018, 'Breaking Dawn BOOK TWO'),
    (8136, 'Breaking Dawn BOOK THREE'),
    (8271, 'The Short Second Life of Bree Tanner'),
]:
    assert text(i) == title
    add(i, 2, title)

# --- Part 10: Fan Art (8358..8448) ---
add(8358, 1, 'Fan Art', printed=False)
FAN_ART = [8360, 8366, 8373, 8377, 8384, 8388, 8395, 8399, 8406, 8410,
           8417, 8421, 8428, 8432, 8439, 8443]
for i in FAN_ART:
    add(i, 2, smart_title(text(i)))

# --- Part 11: International Covers (8449..8521) ---
add(8449, 1, 'International Covers', printed=False)
for i in [8453, 8458, 8464, 8471, 8477, 8484, 8503, 8509, 8515]:
    add(i, 2, smart_title(text(i)))

# --- Part 12: Deleted Scenes (8522..8798) ---
add(8522, 1, 'Deleted Scenes', printed=False)
for i in [8525, 8558, 8600, 8749]:
    add(i, 2, smart_title(text(i).strip('―"“').rstrip('‖”"')))

# --- Part 13: Trivia & Q&A (8799..end) ---
add(8799, 1, 'Trivia & Q&A', printed=False)
QA_STARTS = [i for i in range(8799, len(blocks)) if text(i).startswith('Q.')]
for idx, i in enumerate(QA_STARTS):
    end = QA_STARTS[idx + 1] if idx + 1 < len(QA_STARTS) else len(blocks)
    first_answer = next((j for j in range(i + 1, end) if text(j).startswith('A.')), end)
    qtitle = ' '.join(text(j) for j in range(i, first_answer))
    qtitle = re.sub(r'^Q\.\s*', '', qtitle)
    qtitle = re.sub(r'\s+([?.!,;])', r'\1', qtitle)
    add(i, 2, smart_title(qtitle))

# ---------------------------------------------------------------------------
# Build tree
# ---------------------------------------------------------------------------
# Standalone "other members" / group subheadings
for i, title in [
    (3033, 'OTHER MEMBERS OF THE DENALI COVEN'),
    (3937, 'OTHERS MEMBERS OF RILEY‘S COVEN'),
    (4311, 'OTHER NOMADS'),
    (5359, 'OTHER TRIBE MEMBERS'),
]:
    assert text(i) == title, (i, text(i))
    add(i, 3, title)

H.sort(key=lambda h: (h[0], h[1]))
seen = {i for i, _, _, printed in H if printed}
assert len(seen) == sum(1 for h in H if h[3])

root = {'id': 'index', 'title': 'The Twilight Saga: The Official Illustrated Guide',
        'depth': 0, 'start': 0, 'children': []}
stack = [root]
ids = {'index'}
used_titles = {}


def make_id(title, index):
    base = slug(title) or f'part-{index}'
    cand = base
    n = 2
    while cand in ids:
        cand = f'{base}-{n}'
        n += 1
    ids.add(cand)
    return cand


nodes = [root]
for i, level, title, printed in H:
    while len(stack) > level:
        stack.pop()
    assert len(stack) == level, (i, level, title, len(stack))
    node = {'id': make_id(title, i), 'title': title, 'depth': level,
            'start': i, 'printed': printed, 'children': []}
    stack[-1]['children'].append(node)
    stack.append(node)
    nodes.append(node)

for pos, node in enumerate(nodes[1:]):
    nxt = next((h for h in H[pos + 1:] if h[1] <= node['depth'] and (h[0], h[1]) > (H[pos][0], H[pos][1])), None)
    node['end'] = (nxt[0] - 1) if nxt else len(blocks) - 1
root['end'] = len(blocks) - 1
assert root['end'] == len(blocks) - 1

# ---------------------------------------------------------------------------
# Render HTML blocks (image paths relative to chunks/ and prefaces/)
# ---------------------------------------------------------------------------
def fix_paths(html):
    return html.replace('src="images/', 'src="../images/').replace('xlink:href="images/', 'xlink:href="../images/')


def render_blocks(a, z):
    return ''.join(fix_paths(raw(i)) for i in range(a, z + 1))


def tag_for(depth):
    return f'h{min(depth + 1, 6)}'


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)


# Create en/ and ru/ folders (full independent copies, including images)
for lang in ('en', 'ru'):
    d = os.path.join(ROOT, lang)
    os.makedirs(os.path.join(d, 'chunks'), exist_ok=True)
    os.makedirs(os.path.join(d, 'prefaces'), exist_ok=True)
    os.makedirs(os.path.join(d, 'data'), exist_ok=True)
    imgs = os.path.join(d, 'images')
    if not os.path.exists(imgs):
        shutil.copytree(os.path.join(ROOT, 'images'), imgs)

leaves = 0
prefaces = 0
covered = set()
for node in nodes:
    if node['id'] == 'index':
        continue
    has_heading = node['printed']
    content_end = node['children'][0]['start'] - 1 if node['children'] else node['end']
    assert node['start'] <= content_end + 1, (node['id'], node['start'], content_end)
    covered.update(range(node['start'], content_end + 1))
    # A printed heading lives inside the first block and must be kept verbatim;
    # a virtual (synthetic) node gets its own visible heading.
    heading_html = '' if has_heading else f'<{tag_for(node["depth"])} class="toc-heading">{html.escape(node["title"])}</{tag_for(node["depth"])}>\n'
    content = heading_html + render_blocks(node['start'], content_end)
    if node['children']:
        write(os.path.join(ROOT, 'en', 'prefaces', node['id'] + '.html'), content)
        prefaces += 1
    else:
        write(os.path.join(ROOT, 'en', 'chunks', node['id'] + '.html'), content)
        leaves += 1
assert covered == set(range(len(blocks))), 'not all source blocks covered exactly once'

# Copy chunks/prefaces to ru only if missing (never overwrite translation work)
for sub in ('chunks', 'prefaces'):
    for fn in os.listdir(os.path.join(ROOT, 'en', sub)):
        dst = os.path.join(ROOT, 'ru', sub, fn)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(ROOT, 'en', sub, fn), dst)

# structure.json (shared skeleton, no prose)
def skeleton(node):
    return {'id': node['id'], 'title': node['title'], 'depth': node['depth'],
            'start': node['start'], 'end': node['end'],
            'children': [skeleton(c) for c in node['children']]}


write(STRUCTURE, json.dumps(skeleton(root), ensure_ascii=False, indent=2))

# toc.js per language (edit titles in ru/toc.js when translating)
def toc_entries(node):
    return [{'id': c['id'], 'title': c['title'], 'children': toc_entries(c)}
            for c in node['children']]


for lang in ('en', 'ru'):
    path = os.path.join(ROOT, lang, 'toc.js')
    if lang == 'ru' and os.path.exists(path):
        continue
    write(path, 'window.BOOK_TOC = ' + json.dumps(toc_entries(root), ensure_ascii=False, indent=2) + ';\n')

print(f'blocks={len(blocks)} headings={len(H)} leaves={leaves} prefaces={prefaces}')
print('top-level parts:')
for c in root['children']:
    print(f'  {c["id"]:40s} blocks {c["start"]:5d}..{c["end"]:5d}  children={len(c["children"])}')
