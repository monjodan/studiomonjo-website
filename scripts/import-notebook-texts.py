#!/usr/bin/env python3
"""Bring the words printed on the cards into the website, one file per notebook.

Each notebook leaves with a card: Robey's letter, or the story of the cover's paper. The same words
are shown on the notebook's own page (studiomonjo.com/n/<code>/), in every language they exist in.
This script reads them where the cards are made, on the shared drive, and writes
content/notebooks/<code>.json. A page that already has its words is left alone: several were revised after the
layouts below were made (the Korean of 11 December 2026, the COEX and Namsan letters of 15 December). Name a code
to bring its words in again from the layout:

    python3 scripts/import-notebook-texts.py            # writes the pages that have no words yet
    python3 scripts/import-notebook-texts.py --again tea  # replaces that page's words by the layout's
    python3 scripts/import-notebook-texts.py --pictures # also cuts the paintings and the paper pieces (needs Pillow and pdftoppm)
    python3 scripts/import-notebook-texts.py --pictures wall   # only that notebook's picture

Nothing here is published by itself: scripts/build-notebooks.py makes the pages.

Where the words come from (9 December 2026):
  Robey, eight letters   Print Layouts/Robey/Winter editions — production print kit — 2026-12-07/Start here.html
  Robey, Jamsil          Print Layouts/Robey/Story Card/Jamsil — … /source/*.py (the card he called "perfect" on 2 December)
  Robey, fortress wall   Stories/Sketch_Insert_FR-KO.txt: the landscape notebook's insert, French and Korean in Jordan's
                         words of 16 October. Its English and Chinese are kept by hand in content/notebooks/wall.json.
  Paper notebooks        Print Layouts/Studio Monjo/Paper Card/Paper cards — multilingual reprints — 2026-12-08/source/texts

Three papers have no card yet (10 December 2026): baegunji-200, linen-red and leather. Their words were written
for the page and are kept by hand in content/notebooks; this script leaves them alone.
"""
from html import unescape
from pathlib import Path
import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'content' / 'notebooks'
PICTURES = ROOT / 'media' / 'web' / 'monjo' / 'n'
DRIVE = Path.home() / 'Library/CloudStorage/GoogleDrive-jordan@studiomonjo.com/Shared drives/Studio Monjo — Operations/03 Products/Notebooks/Print Layouts'
KIT = DRIVE / 'Robey' / 'Winter editions — production print kit — 2026-12-07'
JAMSIL = DRIVE / 'Robey' / 'Story Card'
SKETCH = DRIVE.parent / 'Stories' / 'Sketch_Insert_FR-KO.txt'
SKETCH_COVERS = KIT / 'Notebook covers' / 'Sketch — landscape — two painting-only covers.pdf'
PAPERS = DRIVE / 'Studio Monjo' / 'Paper Card' / 'Paper cards — multilingual reprints — 2026-12-08' / 'source'

# the name in the print kit -> the notebook's code, and how far each language has got.
#   printed   on cards that have been printed
#   approved  approved by Jordan
#   review    written, waiting for his eye or a native reader's
WINTER = dict(ko='review', en='approved', fr='review', **{'zh-Hans': 'review'})      # English approved 27 Nov and 5 Dec; the rest are new
EARLIER = dict(ko='printed', en='review', fr='printed', **{'zh-Hans': 'review'})     # Korean and French from the earlier print layouts
LETTERS = {
    'Christmas at Gwanghwamun': ('gwanghwamun', WINTER, 'Christmas at Gwanghwamun'),
    'The Last Rice Cake': ('rice-cake', WINTER, 'The Last Rice Cake'),
    'While the Ink Dried': ('ink-dried', WINTER, 'While the Ink Dried'),
    'Petals at the Window': ('petals', EARLIER, '001 — Petals at the Window'),
    'The Orange Balloon': ('balloon', EARLIER, '002 — The Orange Balloon'),
    'COEX Starfield Library': ('coex', EARLIER, '003 — COEX Starfield Library'),
    'Under the Tree': ('tree', EARLIER, '004 — Under the Tree'),
    'Namsan Seoul Tower': ('namsan', EARLIER, '006 — Namsan Seoul Tower'),
}
LABEL = {'ko': '러비의 편지', 'en': 'A letter from Robey', 'fr': 'La lettre de Roby', 'zh-Hans': 'Robey 的信'}
# a card's own name for its paper -> the notebook's code, where the two differ. There are two Baegunji papers:
# the card of 26 November is the 170 g/m² one, in every colour.
PAPER_CODES = {'baegunji': 'baegunji-170'}
# cards that exist and have no page: Jordan, 10 December 2026, "Eungyong Hanji is not necessary now".
NO_PAGE = {'eungyong'}
PAPER_LANGS = {'ko': 'ko', 'en': 'en', 'fr': 'fr', 'zh': 'zh-Hans', 'zh-hant': 'zh-Hant'}
# 26 November 2026: on the website the hanji is not called by its trade name. The card still prints it.
ON_THE_WEB = {
    ('hanji', 'ko', 'fact1'): '표지 | 한지 · 240 g/m²',
    ('hanji', 'en', 'fact1'): 'Cover | Hanji · 240 g/m²',
    ('hanji', 'fr', 'fact1'): 'Couverture | Hanji · 240 g/m²',
    ('hanji', 'zh', 'fact1'): '封面 | 韩纸 · 240 g/m²',
    ('hanji', 'zh-hant', 'fact1'): '封面 | 韓紙 · 240 g/m²',
}


def paragraph(markup, keep_breaks=True):
    """One paragraph of a card as plain text; a line break stays a line break."""
    text = re.sub(r'<br\s*/?>', '\n' if keep_breaks else '', markup)
    text = unescape(re.sub(r'<[^>]+>', '', text))
    return '\n'.join(line.strip() for line in text.split('\n')).strip()


def kit_letters():
    doc = (KIT / 'Start here.html').read_text(encoding='utf-8')
    found = {}
    for name, block in re.findall(r'<details><summary>(.*?)</summary>(.*?)</details>', doc, flags=re.S):
        name = unescape(name)
        if name not in LETTERS:
            sys.exit(f'The print kit has a letter this script does not know: {name}')
        code, states, folder = LETTERS[name]
        letter = {'kind': 'letter', 'source': f'Print kit of 7 December 2026, “{name}”', 'card': folder}
        for lang, section in re.findall(r'<section lang="([^"]+)">(.*?)</section>', block, flags=re.S):
            lang = 'zh-Hans' if lang == 'zh' else lang
            title = unescape(re.search(r'<h4>.*?·\s*(.*?)</h4>', section).group(1)).strip()
            letter[lang] = {'title': title, 'label': LABEL[lang], 'state': states[lang],
                            'body': [paragraph(p) for p in re.findall(r'<p>(.*?)</p>', section, flags=re.S)]}
        found[code] = letter
    return found


def literal(path, name):
    """A list or tuple written in one of the card's Python files, read without running the file."""
    tree = ast.parse(path.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == name:
            return ast.literal_eval(node.value)
    sys.exit(f'{name} is not in {path}')


def jamsil():
    first = JAMSIL / 'Jamsil — story card — 2026-11-16' / 'source' / 'build.py'
    test = JAMSIL / 'Jamsil — print test — 2026-12-01' / 'source' / 'translation_sheets.py'
    kit = JAMSIL / 'Jamsil — production print kit — 2026-12-02' / 'source' / 'language_cards.py'
    ko, fr = literal(first, 'KO')[3], literal(first, 'FR')[3]
    en, zh = literal(test, 'ENGLISH'), literal(kit, 'MANDARIN')
    letter = {'kind': 'letter', 'source': 'Jamsil card, production print kit of 2 December 2026', 'card': '005 — Jamsil'}
    for lang, title, paras in (('ko', '잠실', ko), ('en', 'Jamsil', en), ('fr', 'Jamsil', fr), ('zh-Hans', '蚕室', zh)):
        # the Chinese card breaks its lines by hand to fit 70 mm; only the greeting's break is part of the letter
        body = [paragraph(p, keep_breaks=(lang != 'zh-Hans' or i == 0)) for i, p in enumerate(paras)]
        letter[lang] = {'title': title, 'label': LABEL[lang], 'state': 'printed', 'body': body}
    return {'jamsil': letter}


def wall():
    """The landscape notebook: Robey on the old fortress wall. Korean and French as printed on its insert."""
    text = SKETCH.read_text(encoding='utf-8')
    french = text.split('FRANÇAIS — PAGE 2', 1)[1].split('한국어 — PAGE 3', 1)[0]
    korean = text.split('한국어 — PAGE 3', 1)[1]
    file = OUT / 'wall.json'
    kept = json.loads(file.read_text(encoding='utf-8')) if file.is_file() else {}
    letter = {'kind': 'letter', 'source': 'Insert of the landscape notebook, Jordan’s text of 16 October 2026 (Stories/Sketch_Insert_FR-KO.txt)',
              'card': 'A6 landscape insert · Comme je la vois'}
    for lang, title, body in (('ko', '러비, 그림을 배우다', korean), ('fr', 'Comme je la vois', french)):
        lines = [line.strip() for line in body.strip().splitlines() if line.strip()]
        # his own words, so approved; the greeting is two lines of one paragraph, as on every letter
        letter[lang] = {'title': title, 'label': LABEL[lang], 'state': 'approved', 'body': [lines[0] + '\n' + lines[1]] + lines[2:]}
    ordered = {k: letter[k] for k in ('kind', 'source', 'card', 'ko')}
    for lang in ('en', 'fr', 'ja', 'zh-Hans', 'ru'):
        if lang in letter or lang in kept:
            ordered[lang] = letter.get(lang) or kept[lang]
    return {'wall': ordered}


def papers():
    found = {}
    for path in sorted((PAPERS / 'texts').glob('*.txt')):
        part, parts = None, {}
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[') and line.endswith(']'):
                part = parts.setdefault(line[1:-1], {})
            elif '=' in line and part is not None:
                key, value = line.split('=', 1)
                part[key.strip()] = value.strip()
        paper_id = parts['paper']['id']
        if paper_id in NO_PAGE:
            continue
        code = PAPER_CODES.get(paper_id, paper_id)
        front = parts['front']
        paper = {'kind': 'paper', 'source': f'Paper card texts of 8 December 2026, {path.name}', 'card': parts['paper']['folder'],
                 'front': {'place': front['place'], 'name': front['name'], 'latin': front['latin'], 'maker': front['maker']}}
        for section, lang in PAPER_LANGS.items():
            if section not in parts:
                continue
            words = {k: ON_THE_WEB.get((paper_id, section, k), v) for k, v in parts[section].items()}
            facts = [[side.strip() for side in words[k].split('|', 1)] for k in sorted(words) if k.startswith('fact')]
            paper[lang] = {'title': words['lead'], 'label': words['label'], 'state': 'review',
                           'body': [words[k] for k in sorted(words) if re.fullmatch(r'p\d', k)], 'facts': facts}
        found[code] = paper
    return found


def trimmed(image, pad=0.035):
    """Cut the white margin of a sheet away, leaving a little air around the drawing."""
    from PIL import Image, ImageChops
    image = image.convert('RGB')
    box = ImageChops.difference(image, Image.new('RGB', image.size, (255, 255, 255))).point(lambda v: 255 if v > 10 else 0).getbbox()
    if not box:
        return image
    air = int(max(image.size) * pad)
    return image.crop((max(0, box[0] - air), max(0, box[1] - air), min(image.width, box[2] + air), min(image.height, box[3] + air)))


def pictures(only=()):
    from PIL import Image
    PICTURES.mkdir(parents=True, exist_ok=True)
    names = {code: folder for code, _, folder in LETTERS.values()} | {'jamsil': '005 — Jamsil'}
    with tempfile.TemporaryDirectory() as scratch:
        if not only or 'wall' in only:
            # the landscape cover sheet carries the painting twice, one above the other: the upper one
            subprocess.run(['pdftoppm', '-r', '400', '-png', '-f', '1', '-l', '1', '-singlefile', str(SKETCH_COVERS), f'{scratch}/wall'], check=True)
            sheet = Image.open(f'{scratch}/wall.png')
            image = trimmed(sheet.crop((0, 0, sheet.width, sheet.height // 2)))
            image.thumbnail((1500, 1100), Image.LANCZOS)
            image.save(PICTURES / 'wall.webp', quality=84, method=6)
            print(f'  painting  wall.webp  {image.width} × {image.height}')
        for code, name in sorted(names.items()):
            if only and code not in only:
                continue
            sheet = KIT / 'A6 artwork prints' / f'{name}.pdf'
            subprocess.run(['pdftoppm', '-r', '300', '-png', '-f', '1', '-l', '1', '-singlefile', str(sheet), f'{scratch}/{code}'], check=True)
            image = trimmed(Image.open(f'{scratch}/{code}.png'))
            image.thumbnail((1100, 1500), Image.LANCZOS)
            image.save(PICTURES / f'{code}.webp', quality=84, method=6)
            print(f'  painting  {code}.webp  {image.width} × {image.height}')
    for piece in sorted((PAPERS / 'specimens').glob('*.png')):
        if piece.stem == 'seal' or (only and piece.stem not in only):
            continue
        image = Image.open(piece)
        image.thumbnail((900, 900), Image.LANCZOS)
        image.save(PICTURES / f'{piece.stem}.webp', quality=86, method=6)
        print(f'  paper     {piece.stem}.webp  {image.width} × {image.height}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--pictures', nargs='*', metavar='CODE', help='also cut the paintings and the paper pieces; with codes, only those')
    parser.add_argument('--again', nargs='+', metavar='CODE', default=[], help='replace the words of these pages by the layout’s')
    args = parser.parse_args()
    if not KIT.is_dir():
        sys.exit(f'The shared drive is not there: {KIT}')
    OUT.mkdir(parents=True, exist_ok=True)
    found = {**kit_letters(), **jamsil(), **wall(), **papers()}
    for code, words in sorted(found.items()):
        if (OUT / f'{code}.json').is_file() and code not in args.again:
            print(f'{code:12} kept as it is')
            continue
        if (OUT / f'{code}.json').is_file():             # Japanese and Russian exist only here, not on the card layouts
            kept = json.loads((OUT / f'{code}.json').read_text(encoding='utf-8'))
            words.update({lang: kept[lang] for lang in ('ja', 'ru') if lang in kept and lang not in words})
        (OUT / f'{code}.json').write_text(json.dumps(words, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        langs = [k for k in words if isinstance(words[k], dict) and 'body' in words[k]]
        print(f'{code:12} {words["kind"]:7} {", ".join(f"{l} ({words[l]['state']})" for l in langs)}')
    if args.pictures is not None:
        pictures(tuple(args.pictures))


if __name__ == '__main__':
    main()
