#!/usr/bin/env python3
"""The last step of the build: every page of _site gets the few lines that count a visit.

The studio counts its visits itself. Each page sends one short note (which page, the site the visitor came from, their
language, phone or computer) to a small Apps Script that writes it as a row of the studio's own Google Sheet. No cookie,
nothing kept on the visitor's device, no name and no address. The three parts are in scripts/visits:

    visits.js          what runs on the pages
    Code.gs            the collector, pasted in the Sheet's Apps Script editor (its header says how)
    collector.qa.mjs   the collector's checks: node scripts/visits/collector.qa.mjs

content/visits.json holds the collector's address. While it is empty nothing is added and nothing is counted.

Run it after every other build step, because it must see every page:

    python3 scripts/count-visits.py

A page that only forwards (the bare address, /calendar/, the addresses that moved) carries the lines inside itself,
ahead of the forwarding, so the place a visitor came from is noted before they are sent on. Every other page loads
/js/visits.js once it has been read.
"""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / '_site'
SOURCE = ROOT / 'scripts' / 'visits' / 'visits.js'
WHERE = ROOT / 'content' / 'visits.json'
ADDRESS = re.compile(r'https://script\.google\.com/macros/s/[A-Za-z0-9_-]{20,120}/exec')
MARK = 'data-visits'


def main():
    if not SITE.is_dir():
        sys.exit('Run the other build steps first: _site is not there.')
    address = json.loads(WHERE.read_text(encoding='utf-8')).get('collector', '') if WHERE.is_file() else ''
    if not address:
        print('Visits are not counted: content/visits.json names no collector.')
        return
    if not ADDRESS.fullmatch(address):
        sys.exit(f'content/visits.json: the collector must be an Apps Script web app address ending in /exec, not {address!r}')
    code = SOURCE.read_text(encoding='utf-8')
    if code.count("'/*ENDPOINT*/'") != 1:
        sys.exit('scripts/visits/visits.js no longer has the one place for the collector address.')
    code = code.replace("'/*ENDPOINT*/'", json.dumps(address))
    (SITE / 'js').mkdir(exist_ok=True)
    (SITE / 'js' / 'visits.js').write_text(code, encoding='utf-8')
    version = sha256(code.encode('utf-8')).hexdigest()[:10]
    inside = code.replace('</', '<\\/')                      # safe between <script> and </script>
    pages = doors = 0
    problems = []
    for path in sorted(SITE.rglob('*.html')):
        doc = path.read_text(encoding='utf-8')
        rel = '/' + path.relative_to(SITE).as_posix()
        if MARK in doc:
            problems.append(f'{rel}: already counted')
            continue
        if 'location.replace(' in doc or 'http-equiv="refresh"' in doc:
            first = re.search(r'<script\b|<noscript\b|<meta http-equiv="refresh"', doc)
            doc = doc[:first.start()] + f'<script {MARK} data-door>\n{inside}</script>\n' + doc[first.start():]
            doors += 1
        else:
            if doc.count('</head>') != 1:
                problems.append(f'{rel}: no single </head> to put the line before')
                continue
            page = ' data-page="/404"' if rel == '/404.html' else ''
            doc = doc.replace('</head>', f'<script {MARK}{page} src="/js/visits.js?v={version}" defer></script>\n</head>')
            pages += 1
        path.write_text(doc, encoding='utf-8')
    for path in sorted(SITE.rglob('*.html')):                # every page is counted, once
        if path.read_text(encoding='utf-8').count(f'<script {MARK}') != 1:
            problems.append(f'/{path.relative_to(SITE).as_posix()}: not counted exactly once')
    if problems:
        print('\n'.join('PROBLEM: ' + p for p in problems))
        sys.exit(1)
    print(f'Visits are counted on {pages} pages and {doors} forwarding pages, and sent to the studio\'s own sheet.')


if __name__ == '__main__':
    main()
