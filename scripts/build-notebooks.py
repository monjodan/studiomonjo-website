#!/usr/bin/env python3
"""One page for each notebook: its letter, or the story of its paper, in every language it exists in.

The list is content/notebooks.json: one entry per notebook we make. Its code is its address,
studiomonjo.com/n/<code>/, the one printed on the card. The words are in content/notebooks/<code>.json
(brought from the cards by scripts/import-notebook-texts.py), the pictures in media/web/monjo/n.

    python3 scripts/build-notebooks.py --check          # the list against the website: what has a page, what is missing
    python3 scripts/build-notebooks.py --qr             # draws the code to print for each page, content/notebooks/qr/<code>.svg (needs segno)
    python3 scripts/build-notebooks.py --preview DIR    # the pages and the list as a folder to look at, nothing published
    python3 scripts/build-notebooks.py                  # writes /n/<code>/ into _site, after build-monjo.py

The pages are not linked from the website and ask search engines not to index them: a letter is read by the
person who holds the card. Each page ends with one way on: the shop. Needs only Python's standard library,
except --qr. A page without its code stops the build, so a new notebook means: its entry, its words, --qr.
"""
from datetime import date
from html import escape
from pathlib import Path
import argparse
import json
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / 'content' / 'notebooks.json'
WORDS = ROOT / 'content' / 'notebooks'
CODES = WORDS / 'qr'
PICTURES = ROOT / 'media' / 'web' / 'monjo' / 'n'
PARTS = ROOT / 'monjo' / 'notebook'
SRC = ROOT / 'monjo' / 'src'
SITE = ROOT / '_site'
BASE = 'https://studiomonjo.com'
BRAND = 'Studio Monjo'
INSTAGRAM = 'https://www.instagram.com/studio.monjo/'
FONTS = 'https://fonts.googleapis.com/css2?family=Gowun+Batang:wght@400;700&family=Gowun+Dodum&family=Nanum+Pen+Script&family=Noto+Serif+KR:wght@400;600&display=swap'
LATE_FONTS = {'zh-Hans': 'https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;600&display=swap',
              'zh-Hant': 'https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@400;600&display=swap',
              'ja': 'https://fonts.googleapis.com/css2?family=Shippori+Mincho:wght@400;600&family=Yomogi&display=swap',
              'ru': 'https://fonts.googleapis.com/css2?family=Caveat:wght@400&family=Spectral:wght@400;600&display=swap'}
# The few words of the page itself. The letters and paper stories come from the cards; these are the page's own.
BUY = {'ko': '노트 한 권 더 구매하기', 'en': 'Buy another notebook', 'fr': 'Acheter un autre cahier', 'zh-Hans': '再买一本笔记本', 'zh-Hant': '再買一本筆記本',
       'ja': 'ノートをもう一冊買う', 'ru': 'Купить ещё одну тетрадь'}
PAINTED = '그림 몬조단 · Illustration by Jordan Monnet'
SIGNED = re.compile(r'Robey|Roby|러비|Роби')
STATES = {'printed': 'printed', 'approved': 'approved', 'review': 'to review'}


def load():
    listing = json.loads(LIST.read_text(encoding='utf-8'))
    for book in listing['notebooks']:
        path = WORDS / f'{book["code"]}.json'
        book['words'] = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
        book['langs'] = [l for l in listing['languages'] if book['words'] and l in book['words']]
    return listing


def shown_on_site(route):
    """The notebooks the website's page for a line shows: every section that presents one."""
    doc = (SRC / f'{route}.src.html').read_text(encoding='utf-8')
    return re.findall(r'<(?:section|figure) class="[^"]*\b(?:place|old|paper)\b[^"]*" id="([^"]+)"', doc)


def check(listing):
    """What stops a build, and what is worth knowing."""
    problems, notes, seen = [], [], set()
    books = listing['notebooks']
    for book in books:
        code = book['code']
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', code):
            problems.append(f'{code}: an address is lower-case letters, figures and hyphens only')
        if code in seen:
            problems.append(f'{code}: used twice in the list')
        seen.add(code)
        if book['line'] not in listing['lines']:
            problems.append(f'{code}: the line “{book["line"]}” is not in the list’s lines')
            continue
        if book['words'] is None:
            notes.append(f'{book["name"]} has no page. {book.get("no_page", "Its words are not written yet.")}')
            continue
        if book.get('note'):
            notes.append(book['note'])
        if not address_in_code(code):
            problems.append(f'{code}: no code to print in content/notebooks/qr, or one that holds another address. Run build-notebooks.py --qr')
        for must in ('ko', 'en'):
            if must not in book['langs']:
                problems.append(f'{code}: no {listing["languages"][must]} text')
        if book.get('picture') and not (PICTURES / book['picture']).is_file():
            problems.append(f'{code}: the picture {book["picture"]} is not in media/web/monjo/n')
    for line, about in listing['lines'].items():
        shown = shown_on_site(about['page'])
        claimed = {b['site']: b for b in books if b['line'] == line and b.get('site')}
        left_out = listing.get('shown_without_a_page', {}).get(line, {})
        for anchor in shown:
            if anchor not in claimed and anchor not in left_out:
                problems.append(f'The website shows “{anchor}” on its {about["name"]} page and the list has no notebook for it')
        for anchor, book in claimed.items():
            if anchor not in shown:
                problems.append(f'{book["code"]}: the list says it is at #{anchor} on the {about["name"]} page, and that page has no such place')
    for file in sorted(WORDS.glob('*.json')):
        if file.stem not in seen:
            problems.append(f'content/notebooks/{file.name} belongs to no notebook in the list')
    for file in sorted(CODES.glob('*.svg')):
        if file.stem not in seen:
            problems.append(f'content/notebooks/qr/{file.name} belongs to no notebook in the list')
    waiting = [b for b in books if b['words'] and not b.get('site')]
    if waiting:
        notes.append('Page ready, not shown on the website yet: ' + ', '.join(b['name'] for b in waiting) + '.')
    linked = sum(1 for b in books if b.get('sheet'))
    if linked < len(books):
        notes.append(f'{linked} of the {len(books)} notebooks name their line in the product sheet (Product Operations, Editions). '
                     f'The other {len(books) - linked} are not linked to it yet.')
    review = sum(1 for b in books for l in b['langs'] if b['words'][l]['state'] == 'review')
    total = sum(len(b['langs']) for b in books)
    if review:
        notes.append(f'{review} of the {total} texts wait for a review: new translations, and the paper cards, which are still proofs.')
    return problems, notes


def address(code):
    """What the code on the card opens. Written with its last stroke, so the reader's phone is not sent round once more."""
    return f'{BASE}/n/{code}/'


def address_in_code(code):
    """True when the drawing kept for this notebook says it holds this notebook's address."""
    file = CODES / f'{code}.svg'
    return file.is_file() and f'<desc>{address(code)}</desc>' in file.read_text(encoding='utf-8')


def draw_codes(listing):
    """One drawing per page, for the people and agents who lay out the cards. Navy on white, four modules of margin."""
    try:
        import segno
    except ImportError:
        sys.exit('The codes need the segno package: python3 -m pip install segno')
    CODES.mkdir(parents=True, exist_ok=True)
    books = [b for b in listing['notebooks'] if b['words']]
    for book in books:
        url = address(book['code'])
        code = segno.make(url, error='q', version=4, micro=False)    # one size for all: 33 modules, room for a code of 19 letters
        code.save(str(CODES / f'{book["code"]}.svg'), scale=10, border=4, dark='#0D1E33', light='#ffffff', omitsize=True,
                  xmldecl=True, svgns=True, nl=True, title=f'{BRAND} · {book["name"]}', desc=url)
    for file in CODES.glob('*.svg'):
        if file.stem not in {b['code'] for b in books}:
            file.unlink()
    width = max(len(b['code']) for b in books)
    lines = ['The codes to print, one per notebook page. Made by scripts/build-notebooks.py --qr from content/notebooks.json.',
             'Do not edit by hand, and never print a code for an address that is not in this list.',
             '',
             'Each file is a drawing (SVG): navy #0D1E33 on white, 41 modules across with its margin of four modules, error level Q.',
             'Every code is the same size. Print it at 18 mm across or more, margin included, and keep the white margin.',
             'The address inside ends with a stroke (/n/jamsil/); on the card it is written studiomonjo.com/n/jamsil.',
             '']
    for line, about in listing['lines'].items():
        lines.append(about['name'])
        for book in (b for b in books if b['line'] == line):
            lines.append(f'  {book["code"] + ".svg":{width + 4}}  {address(book["code"]):46}  {book["name"]} · {book["name_ko"]}')
        lines.append('')
    (CODES / 'README.txt').write_text('\n'.join(lines), encoding='utf-8')
    print(f'\nCodes: {len(books)} drawings in {CODES.relative_to(ROOT)}')


def report(listing, problems, notes):
    width = max(len(b['name']) for b in listing['notebooks'])
    for line, about in listing['lines'].items():
        print(f'\n{about["name"]}')
        for book in (b for b in listing['notebooks'] if b['line'] == line):
            page = f'/n/{book["code"]}/' if book['words'] else 'no page'
            langs = ' '.join(book['langs']) or '-'
            print(f'  {book["name"]:{width}}  {book["status"]:22}  {page:18}  {langs}')
    print()
    for note in notes:
        print('To look at: ' + note)
    for problem in problems:
        print('PROBLEM: ' + problem)


def chooser(langs):
    """Runs before the page is drawn: the language in the address (?l=fr), else the one chosen last time, else the phone's."""
    return ('<script>(function(){var have=%s,d=document.documentElement,s="";'
            'function fit(t){t=String(t||"");var c=/^zh/i.test(t)?(/hant|tw|hk|mo/i.test(t)?"zh-Hant":"zh-Hans"):t.toLowerCase().split("-")[0];'
            'if(have.indexOf(c)>=0)return c;if(c==="zh-Hant"&&have.indexOf("zh-Hans")>=0)return"zh-Hans";if(c==="zh-Hans"&&have.indexOf("zh-Hant")>=0)return"zh-Hant";return""}'
            'try{s=localStorage.getItem("monjo-reading")}catch(e){}'
            'var q=(location.search.match(/[?&]l=([^&]+)/)||[])[1],h=location.hash.slice(1);'
            'var l=fit(q&&decodeURIComponent(q))||fit(h&&decodeURIComponent(h))||fit(s),n=navigator.languages||[navigator.language];'
            'for(var i=0;!l&&i<n.length;i++)l=fit(n[i]);'
            'l=l||(have.indexOf("en")>=0?"en":have[0]);d.setAttribute("data-l",l);d.lang=l})();</script>') % json.dumps(langs)


def set_type(text, lang):
    """The spaces print takes care of by hand: none may break before French punctuation or a Russian dash, nor between a figure and its unit."""
    if lang == 'fr':
        text = re.sub(r'« ', '«\u00a0', text)
        text = re.sub(r' »', '\u00a0»', text)
        text = re.sub(r' ([?!;])', '\u202f\\1', text)
        text = re.sub(r' :', '\u00a0:', text)
    if lang == 'ru':                                     # a Russian dash never starts a line, and 384 400 stays in one piece
        text = text.replace(' —', '\u00a0—').replace('№ ', '№\u00a0')
        text = re.sub(r'(\d) (?=\d{3}\b)', '\\1\u00a0', text)
    return re.sub(r'(\d) (g/m²|г/м²|мм|mm|cm)', '\\1\u00a0\\2', text)


def short_name(name, lang, langs):
    """The Chinese names are long: on a phone, where every language should be in sight, only the part that tells them apart is shown."""
    if lang not in ('zh-Hans', 'zh-Hant') or len(name) != 4:
        return escape(name)
    script, chinese = escape(name[:2]), escape(name[2:])
    both = 'zh-Hans' in langs and 'zh-Hant' in langs
    return f'{script}<b>{chinese}</b>' if both else f'<b>{script}</b>{chinese}'


def words_block(book, lang):
    words = book['words'][lang]
    out = [f'<article class="text" id="{lang}" lang="{lang}">',
           f'<p class="eye">{escape(words["label"])}</p>',
           f'<h2>{escape(words["title"])}</h2>']
    body = words['body']
    for i, para in enumerate(body):
        kind = ''
        if book['words']['kind'] == 'letter':
            if i == 0:
                kind = ' class="hello"'
            elif i == len(body) - 1 and len(para) < 40 and SIGNED.search(para):
                kind = ' class="sign"'
        out.append(f'<p{kind}>{escape(set_type(para, lang))}</p>')
    if words.get('facts'):
        out.append('<dl class="facts">' + ''.join(f'<div><dt>{escape(a)}</dt><dd>{escape(set_type(b, lang))}</dd></div>' for a, b in words['facts']) + '</dl>')
    out.append('</article>')
    return '\n'.join(out)


def size_of(picture):
    """Width and height of a WebP, read from its header, so the page keeps its place while the picture loads."""
    data = (PICTURES / picture).read_bytes()[:40]
    if data[12:16] == b'VP8 ':
        return int.from_bytes(data[26:28], 'little') & 0x3fff, int.from_bytes(data[28:30], 'little') & 0x3fff
    if data[12:16] == b'VP8L':
        bits = int.from_bytes(data[21:25], 'little')
        return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
    if data[12:16] == b'VP8X':
        return int.from_bytes(data[24:27], 'little') + 1, int.from_bytes(data[27:30], 'little') + 1
    return 0, 0


def card(book, media):
    words = book['words']
    picture = ''
    if book.get('picture'):
        w, h = size_of(book['picture'])
        piece = ' class="piece"' if words['kind'] == 'paper' else ''
        picture = f'<img{piece} src="{media}/{book["picture"]}" width="{w}" height="{h}" alt="{escape(book["alt"])}" lang="en">'
    if words['kind'] == 'paper':
        front = words['front']
        return (f'<figure class="card{"" if picture else " bare"}">\n<span class="where">{escape(front["place"])}</span>\n{picture}\n'
                f'<figcaption><h1 lang="ko">{escape(front["name"])}<span lang="en">{escape(front["latin"])}</span></h1>'
                f'<span class="by">{escape(front["maker"])}</span></figcaption>\n</figure>')
    return (f'<figure class="card">\n<p class="house">STUDIO MONJO</p>\n{picture}\n'
            f'<figcaption><span class="where">{escape(book["where"])}</span>'
            f'<h1 lang="ko">{escape(words["ko"]["title"])}<span lang="en">{escape(words["en"]["title"])}</span></h1>'
            f'<span class="by">{PAINTED}</span></figcaption>\n</figure>')


def page(book, listing, preview=False):
    code, words, langs = book['code'], book['words'], book['langs']
    names = listing['languages']
    line = listing['lines'][book['line']]
    home = BASE if preview else ''                       # in a preview the rest of the website is the live one
    media = '../img' if preview else '/media/web/monjo/n'
    url = address(code)
    shop = listing['shop']
    titles = {l: f'{words[l]["title"]} · {words[l]["label"]} | {BRAND}' for l in langs}
    start = 'en' if 'en' in langs else langs[0]
    show = ''.join(f'html[data-l="{l}"] .text[id="{l}"]{{display:block}}' for l in langs)
    image = f'{BASE}/media/web/monjo/n/{book["picture"]}' if book.get('picture') else f'{BASE}/media/web/monjo/og/{line["page"]}.jpg'
    bar = (f'<div class="preview"><div class="wrap">The studio’s copy. <a href="../index.html">Back to the list</a> · '
           f'the page itself is at <a href="{url}">studiomonjo.com/n/{code}</a></div></div>\n') if preview else ''
    found = ('\n<meta name="claude:search" content="A preview of one notebook page: the card that travels with the notebook, then its letter or '
             'the story of its cover paper. Choose a language in the row under the card. Dark navy page, white card, a painting or a piece of paper.">') if preview else ''
    script = (PARTS / 'notebook.js').read_text(encoding='utf-8').replace('/*TITLES*/', json.dumps(titles, ensure_ascii=False)) \
        .replace('/*BUYS*/', json.dumps({l: BUY[l] for l in langs}, ensure_ascii=False)).replace('/*LATE_FONTS*/', json.dumps(LATE_FONTS))
    return f'''<!doctype html>
<html lang="{start}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titles[start])}</title>{found}
<meta name="description" content="{escape(words[start]["label"])} · {escape(words[start]["title"])}. {BRAND}, Seoul.">
<meta name="robots" content="noindex, follow">
<meta name="theme-color" content="#0b1322">
<link rel="canonical" href="{url}">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{escape(titles[start])}">
<meta property="og:description" content="{escape(words[start]["label"])} · {escape(words[start]["title"])}. {BRAND}, Seoul.">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="32x32" href="{home}/media/web/branding/favicon-32.png">
<link rel="apple-touch-icon" href="{home}/media/web/branding/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<style>
{(PARTS / 'notebook.css').read_text(encoding='utf-8')}{show}
</style>
{chooser(langs)}
</head>
<body>
{bar}<header class="top"><div class="wrap">
<a class="mark" href="{home}/">{BRAND}</a>
<a class="line" href="{home}/en/{line["page"]}/"><span class="full">{escape(line["name"])}</span><span class="short">{escape(line["short"])}</span></a>
</div></header>
<main class="wrap page">
{card(book, media)}
<div class="read">
<nav class="langs" aria-label="Languages">
{chr(10).join(f'<a href="#{l}" lang="{l}" hreflang="{l}" data-l="{l}"><span>{short_name(names[l], l, langs)}</span></a>' for l in langs)}
</nav>
{chr(10).join(words_block(book, l) for l in langs)}
<p class="after"><a class="go" href="{shop}" rel="noopener"><span>{BUY[start]}</span><i aria-hidden="true">→</i></a>
<a class="sp" href="{INSTAGRAM}">Instagram</a></p>
</div>
</main>
<script>
{script}
</script>
</body>
</html>
'''


def qr(code):
    """The kept drawing of a page's code, to set in the list."""
    file = CODES / f'{code}.svg'
    if not file.is_file():
        return ''
    drawing = file.read_text(encoding='utf-8')
    return drawing[drawing.index('<svg'):]


def overview(listing, notes):
    """The list as a page to look at: each notebook, its address, the code to print, its languages. The studio's own; not on the website."""
    names, rows = listing['languages'], []
    books = listing['notebooks']
    for line, about in listing['lines'].items():
        rows.append(f'<h2>{escape(about["name"])}</h2>')
        for book in (b for b in books if b['line'] == line):
            code, words = book['code'], book['words']
            address = f'studiomonjo.com/n/{code}'
            thumb = f'<img src="img/{book["picture"]}" alt="" loading="lazy">' if book.get('picture') else ''
            card_title = ''
            if words and words['kind'] == 'letter':
                card_title = f'<p class="sub">On the card: {escape(words["en"]["title"])} · <span lang="ko">{escape(words["ko"]["title"])}</span></p>'
            where = (f'<a href="{BASE}/en/{about["page"]}/#{book["site"]}">{escape(about["name"])}, “{escape(book["name"])}”</a>'
                     if book.get('site') else 'not shown yet')
            facts = [('Status', escape(book['status']) + (f' · {escape(book["sold"])}' if book.get('sold') else '')),
                     ('On the website', where),
                     ('Product sheet', escape(book['sheet']) if book.get('sheet') else '<span class="gap">no line named yet</span>'),
                     ('Card', escape(words['card']) if words else '<span class="gap">earlier insert only</span>')]
            if words:
                chips = ''.join(f'<span class="chip {words[l]["state"]}" title="{STATES[words[l]["state"]]}">{escape(names[l])}</span>' for l in book['langs'])
                right = f'<a class="qr" href="n/{code}.html" aria-label="Open the page of {escape(book["name"])}">{qr(code)}</a>'
                head = f'<a class="open" href="n/{code}.html">{address}</a>'
            else:
                chips = f'<span class="gap">{escape(book.get("no_page", "No page yet."))}</span>'
                right, head = '', '<span class="open none">no page yet</span>'
            rows.append(f'''<article class="row{'' if words else ' missing'}">
<div class="thumb">{thumb}</div>
<div class="main"><h3>{escape(book["name"])} <span lang="ko">{escape(book["name_ko"])}</span></h3>{card_title}
<p class="addr">{head}</p><p class="chips">{chips}</p>
<dl>{''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in facts)}</dl></div>
<div class="side">{right}</div>
</article>''')
    pages = sum(1 for b in books if b['words'])
    look = ''.join(f'<li>{escape(n)}</li>' for n in notes)
    today = date.today()
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Notebook Pages</title>
<meta name="claude:search" content="A preview list of notebook pages: each notebook with its web address, the code to print on its card, and the languages its letter or paper story exists in. Tap an address to open that notebook's page and read it in Korean, English, French or Chinese. Dark navy pages with white cards, paintings and paper samples.">
<meta name="robots" content="noindex, nofollow">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<style>
{(PARTS / 'list.css').read_text(encoding='utf-8')}
</style>
</head>
<body>
<header class="wrap head">
<p class="eye">{BRAND} · the list on {today.day} {today.strftime("%B %Y")}</p>
<h1>One page for each notebook</h1>
<p class="lead">Robey’s letter, or the story of the cover’s paper, in every language it exists in. The card carries one address, and the page opens in the language of the reader’s phone. The pages are on studiomonjo.com, linked from nowhere: only the card leads to them.</p>
<p class="count"><span><b>{len(books)}</b> notebooks</span><span><b>{pages}</b> pages</span><span><b>{len(names)}</b> languages</span></p>
<p class="key"><span class="chip printed">printed or approved</span><span class="chip review">to review</span> Tap an address, or the code, to open its page.</p>
</header>
<main class="wrap">
<section class="look"><h2>To look at</h2><ul>{look}</ul></section>
{chr(10).join(rows)}
</main>
<footer class="wrap foot">This list is content/notebooks.json in the website’s code, and the codes to print are in content/notebooks/qr. A notebook shown on the website without a line here stops the build.</footer>
</body>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true', help='only compare the list with the website and say what is missing')
    parser.add_argument('--preview', metavar='DIR', help='write the pages and the list into DIR to look at; nothing goes into _site')
    parser.add_argument('--qr', action='store_true', help='draw the code to print for each page into content/notebooks/qr (needs segno)')
    args = parser.parse_args()
    listing = load()
    if args.qr:
        draw_codes(listing)
    problems, notes = check(listing)
    report(listing, problems, notes)
    if problems:
        sys.exit(1)
    if args.check or args.qr:
        return
    books = [b for b in listing['notebooks'] if b['words']]
    if args.preview:
        out = Path(args.preview)
        shutil.rmtree(out, ignore_errors=True)
        (out / 'n').mkdir(parents=True)
        shutil.copytree(PICTURES, out / 'img')
        for book in books:
            (out / 'n' / f'{book["code"]}.html').write_text(page(book, listing, preview=True), encoding='utf-8')
        (out / 'index.html').write_text(overview(listing, notes), encoding='utf-8')
        print(f'\nPreview: {len(books)} pages and the list, in {out}')
        return
    if not (SITE / 'en' / 'index.html').is_file():
        sys.exit('Run build-studio.py, package-pages.py and build-monjo.py first: _site is not there.')
    shutil.rmtree(SITE / 'n', ignore_errors=True)
    for book in books:
        out = SITE / 'n' / book['code'] / 'index.html'
        out.parent.mkdir(parents=True)
        out.write_text(page(book, listing), encoding='utf-8')
    (SITE / 'n' / 'index.html').write_text(
        '<!doctype html>\n<meta charset="utf-8">\n<meta name="robots" content="noindex, follow">\n<title>Studio Monjo</title>\n'
        '<meta http-equiv="refresh" content="0; url=/">\n<link rel="canonical" href="https://studiomonjo.com/">\n', encoding='utf-8')
    print(f'\nNotebook pages: {", ".join("/n/" + b["code"] + "/" for b in books)}')


if __name__ == '__main__':
    main()
