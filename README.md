# Studio Monjo Website

Static multilingual website for [studiomonjo.com](https://studiomonjo.com). The production repository uses GitHub Pages. Development and design reviews run locally; no hosted preview service or deployment is needed.

## Local preview

From this directory:

```sh
python3 scripts/serve.py
```

Open [the local site](http://127.0.0.1:8794/en/). This concurrent server disables caching and supports video byte-range requests. Use one server at a time on port 8794; the older single-threaded parent-directory server is superseded. Root-relative links require HTTP rather than opening HTML files directly.

## The new pages, in English and Korean (since 26 November 2026)

The English and Korean pages are the new design: the desk film on the home page, then Robey Notebooks, Unique and Limited editions, Accessories and Unique Objects, Our story and the calendar ("Find us"). French keeps its earlier pages until the new ones are translated, and the company page is unchanged in every language. The new pages sell nothing: they link to the Naver shop, to the dates and to Instagram.

- `scripts/build-monjo.py` lays the new pages over the packaged site. Run it after the usual two steps; the GitHub Pages workflow does the same.

  ```sh
  python3 scripts/build-studio.py
  python3 scripts/package-pages.py
  python3 scripts/build-monjo.py
  python3 scripts/serve.py --packaged --port 8796    # then open http://127.0.0.1:8796/en/
  ```

- `monjo/src/`: the page sources (`home`, `robey`, `editions`, `objects`, `story`, `dates`), the shared stylesheet, the film player and the small page script. They are written in the design workspace (`../prototypes/monjo-notebook-3d`, outside this repository) and brought here with `python3 scripts/build-monjo.py --sync ../prototypes/monjo-notebook-3d`, which needs Pillow. Edit there, sync, build.
- `media/web/monjo/`: the film (`film/d` for wide screens, `film/p` for phones, four pictures to a file), the photographs resized for the new pages, and the three door pictures.
- The calendar's month sheets are drawn again at every build from `content/events.json` by `scripts/dates.py`, as before: confirm a date there and it appears on the new page too. `/calendar/` and the calendar files are unchanged, so the short address shared on Instagram keeps working.
- Korean: `monjo/ko.json` holds every sentence of the new pages in Korean, keyed by its English. The build writes each page once in English and once in Korean (`/ko/…`), replacing each piece of text by its Korean; a piece with no Korean stays in English and the build lists it. `monjo/strings.en.json` is the list the translation was made from. After changing English words, add their Korean to `monjo/ko.json`.
- The short lists of coming dates on the home page and at the foot of other pages are drawn from `content/events.json` at each build, like the calendar.
- Old addresses lead to their new page, in English and in Korean: `/notebooks/` to `/robey/`, `/about/` and `/workshops/` to `/story/`.
- The build ends with checks: every address used by a new page exists in `_site`, the film has all its files, and every picture the Naver shop uses (`content/naver-media.json`) is still there. `python3 scripts/check-naver-media.py --base-url http://127.0.0.1:8796` compares those pictures byte for byte against a local server.

Not done: a French version of the new pages, share cards for them, and `llms.txt`, which still describes the earlier pages. The name is Studio Monjo on every page.

## One page for each notebook (live since 10 December 2026)

Each notebook has its own page at `studiomonjo.com/n/<code>/`: Robey's letter, or the story of the cover's paper, in every language it exists in. The address is printed on the card, so a code never changes. A paper that comes in several colours has one page for all of them.

- `content/notebooks.json`: the list of the notebooks we make. One entry per notebook, with its code, its line, its status, where the website shows it and its line in the product sheet. `shop` is where each page sends on ("Buy another notebook"): the Naver shop for now.
- `content/notebooks/<code>.json`: the words of one page, one block per language, each marked `printed`, `approved` or `review`. `python3 scripts/import-notebook-texts.py` brings the missing ones from the card layouts on the shared drive and leaves written pages alone (`--again <code>` replaces one; `--pictures` also cuts the paintings and paper pieces into `media/web/monjo/n/`). Papers without a card yet are written by hand in the same folder, and so are the Japanese and Russian of every page (16 December 2026).
- `content/notebooks/qr/<code>.svg`: the code to print on each card, and a `README.txt` that lists them. `python3 scripts/build-notebooks.py --qr` draws them (needs the `segno` package). A copy is kept for the card layouts on the shared drive, in `03 Products/Notebooks/Print Layouts/QR codes — notebook pages`.
- `monjo/notebook/`: the page's stylesheet and script, and the stylesheet of the list.
- `python3 scripts/build-notebooks.py --check` compares the list with the Robey and editions pages. A notebook shown on the website without an entry in the list stops the build; so does a page without its code.
- `python3 scripts/build-notebooks.py --preview <folder>` writes the pages and the studio's list to look at. Without `--preview` it writes `/n/<code>/` into `_site`; the deploy runs it after `build-monjo.py`.

The pages are not linked from the other pages, are not in the sitemap and ask search engines not to index them: only the card leads to them.

To add a notebook: its entry in the list, its words, `--qr`, then `--check`.

## Pages

Each of `/en/`, `/fr/` and `/ko/` contains:

- The homepage, **a walk with Robey**: scrolling walks Robey across a drawn map of Seoul, from Namsan in the morning to the orange balloon at dusk. At each of the six places, his painting inks itself in and the first lines of his letter appear. The page then goes on to one lit window at night, the studio (folded, sewn, stamped, with a letter), the six notebooks (each opens up close), Robey's visit for companies, cafés and shops, and where to find the notebooks. A **Skip** pill jumps straight to the notebooks.
- `notebooks/`: the six Robey covers, the writing experience with the size guide, individual pieces, questions and how to buy.
- `about/`: Jordan's writing background, handmaking, Robey and encounters at markets.
- `company-editions/`: Brand and Illustration editions, practical details and an enquiry form.
- `dates/`: **a wall calendar** of the markets, fairs, workshops and meet-ups where the notebooks leave the studio. One sheet per month, from the current month to the last booked date (at least three months); the first day of each date is circled in red pen, a line runs through the days that follow, and the kind of event is written beside it in Robey's hand. The details sit as notes beside each sheet, with a map link and "Add to your calendar". Past dates are listed under "Where we have been".

The former localized `workshops/` URLs redirect to the story page. The root `/` chooses the saved or browser language, and so does `/calendar/`, which opens the dates page: that short address is the one to share when someone asks for a calendar link. `/404.html` answers missing addresses in the three languages. `sitemap.xml` lists the current public pages.

The walk's motion is calm by construction: the camera follows the scroll through a critically damped spring with a speed limit (Robey's walking pace), and pan and zoom travel together along the smoothest path between two views. The dotted route is drawn on a canvas, which keeps Safari at 60 frames per second. When the reader's hand comes to rest near a place, the page settles on it: a short overshoot goes back, anything further walks on to the next place, and a reader leaving a place is never pulled back to it. With reduced motion, or without JavaScript, the walk becomes a quiet sequence of the six places. Changing language keeps the reader's place on the page.

## Editing

The site is ordinary static HTML generated from locale copy. No JavaScript framework or runtime build step is required.

- `content/events.json`: the dates, with their names, places and notes in the three languages. **A date is published only when its `status` is `confirmed`**, meaning the organiser has confirmed the place or the booth; applications stay `pending` and never reach the pages or the calendar files. The build prints the pending ids it left out. `updated` is the day the dates last changed; it stamps the calendar files.
- `content/en.json`, `content/fr.json`, `content/ko.json`: reviewed page and ordering copy. The dates page's words, month and weekday names are under `dates`. The walk's words are under `world`; they may use `<p>`, `<br>` and `<b>`, and prices are written as `{pocket_krw}`, `{standard_eur}` and so on, filled from `content/pricing-reference.json`.
- `scripts/build-studio.py`: writes the fifteen pages, the root language entry and the 404 page. `scripts/dates.py` draws the calendar sheets and writes `calendar/`: the `/calendar/` language entry, one `.ics` feed per language (`studio-monjo-en.ics` and so on) and one file per published date, all generated, so edit `content/events.json` rather than these files. Set `DATES_TODAY=YYYY-MM-DD` to build as of another day; `DATES_PREVIEW=1` shows pending dates for a design look and must never be committed or deployed.
- `css/base.css`: shared paper, ink, type, header, postcard, prints, drawn windows and footer. `css/walk.css`, `js/walk.js`: the walk. `css/pages.css`: the notebooks, story, company and dates pages, including the calendar sheets. `css/buy.css`, `js/studio.js`: ordering, the size guide, the company form and the drawn windows, on every page.
- `media/web/world/`: the walk's map tiles, paintings with their line layers, Robey, landmarks, photographs and films. `media/web/studio/`: photographs of the notebooks, the studio and the markets.

Keep the copy close to Robey’s letters: concrete things he notices, small questions and things he is still trying to understand. Use ordinary, conversational sentences; avoid abstract slogans such as “A notebook is not empty. It is waiting.” Robey speaks in the walk and letters; Jordan speaks about making the notebooks, and ordering copy names the studio clearly. Preserve the supplied story excerpts and keep repeated captions consistent across pages and languages.

After editing copy or templates:

```sh
python3 scripts/build-studio.py
```

Raise `VERSION` in `scripts/build-studio.py` whenever a stylesheet or script changes, so returning visitors never mix versions. The fonts are self-hosted subsets of Nanum Pen Script (Robey's pen), Gowun Batang and Gowun Dodum, all under the SIL Open Font License. The build warns when copy uses a character the subsets do not have; then run `python3 scripts/subset-fonts.py` in an environment with `fonttools` and `brotli`, and build again. Korean pages load every Korean syllable the site uses; English and French pages load only the few Korean words they show. Nanum Pen Script has no accented Latin letters, so the subset script draws them from the font's own strokes. Original font files stay in `assets/fonts/`. Commit the generated HTML and font files together with the source changes.

Share cards (`media/web/og/`, 1200 × 630, one per page and language) are drawn by `python3 scripts/render-share-cards.py`, which needs Playwright with Chrome and Pillow. Run it after changing a headline or the walk's opening, and after confirming a date, since the dates' card carries the first calendar sheet with a date marked on it.

The walk's five films (`media/web/world/video/`) are cut and graded by `python3 scripts/render-films.py`, which needs ffmpeg, numpy and Pillow, plus macOS `avconvert` to tone-map the iPhone's HDR clips. It reads the originals from the studio's shared drive (`04 Media Library/Originals/Video`) and Jordan's Desktop, crops each film to its window (4:5 for the studio steps, 9:16 for the night), plays it at 24 frames a second, loops it with a soft crossfade, brings each to the same warm paper white and gives all five one shared look. Cuts and crops are listed at the top of the script; run it only when a film changes.

The map was painted from OpenStreetMap geometry by the renderer kept with the design prototype (`../prototypes/monjo-slow/tools/`). Its credit, map data © OpenStreetMap contributors, appears in the walk's footer.

## Buying and enquiries

On the inner pages, a native dialog offers Korea (Naver), international orders (Instagram) and company enquiries (form or LinkedIn). The walk ends with the same routes as plain links. It keeps the selected notebook visible. All Korea purchases, including individual pieces, lead to Naver. International individual-piece enquiries lead to Instagram. The initial route follows the page language; a visitor’s explicit region choice is remembered locally. There is no IP geolocation or automatic message sending.

Direct Naver and Instagram links remain in the notebook page’s ordering section as a fallback without JavaScript. Company enquiries preserve the existing Formspree endpoint and POST fields. Tests must mock submission rather than send live enquiries.

Prices appear only at the buying moment: in the dialog's routes and, on the walk, inside each route's closed "Prices" note. In every language the Korea route shows KRW and the international route shows EUR plus shipping. EUR prices are rounded upward to the next €5 from the [ECB reference rate of 21 September 2026](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/eurofxref-graph-krw.en.html); the calculation is recorded in `content/pricing-reference.json`, which is the only place prices are written. No live exchange-rate request is made by the website.

## GitHub Pages

The existing workflow builds the HTML and packages public pages, their referenced assets, and protected Naver shop media:

```sh
python3 scripts/build-studio.py
python3 scripts/check-seo.py
python3 scripts/test-package-pages.py
python3 scripts/package-pages.py
```

The `_site/` output is the complete deployment artifact. The packager checks local links, anchors, missing assets and exposed email addresses, including asset metadata. Copy sources, research notes, scripts and media without a website or Naver dependency are excluded. GitHub Pages serves ordinary static files; Python runs only during preparation. The root-relative URLs target the existing `studiomonjo.com` custom domain in `CNAME`.

`calendar/` is generated by the build (see Editing) and published whole: the language entry and the `.ics` files, which the pages link to. `printing-templates/` holds printable PDFs shared by direct link, such as the house box template. Every PDF in that folder is published at `https://studiomonjo.com/printing-templates/<name>.pdf` even before a page links to it. Names are lowercase with hyphens, and the packager runs the same email check on each file. Other files in the folder stay private.

### Naver shop image hosting

Naver product descriptions embed images directly from `https://studiomonjo.com/media/web/notebooks/`. These URLs are a public dependency even when no website page uses the image. Never delete or rename them merely because they appear unused on the website.

`content/naver-media.json` protects all 58 image paths found in the 15 HTML sources in [the maintained Naver Store folder](https://drive.google.com/drive/folders/14f5y4LsqxAwwKXP6J94k_A2OrTlXrnr0), audited on 27 September 2026. This includes 44 paths used by the nine documented live listing sources and preserves legacy/prototype URL compatibility. The original JPEGs and animated GIFs stay in `media/web/notebooks/`; the private listing documents and dependency manifest are not published. Packaging fails if the manifest or any protected asset is missing or unsafe.

When a listing adds a website-hosted image, commit its approved public asset and add its exact repository-relative path to this manifest before publishing the listing. Keep existing paths until every external reference has been deliberately retired. After deploying, verify HTTP responses, media content types and original file bytes:

```sh
python3 scripts/check-naver-media.py
```

The same check accepts `--base-url http://127.0.0.1:8795` to verify a local server serving `_site/`.

## Search and AI discovery

`scripts/seo.py` generates search titles, descriptions, social previews (a share card per page and language) and a consistent Organization, Person, WebSite and page graph from the locale copy. Notebook collections use ItemList data with links to the six visible covers; company editions describe a Service. No stock status, ratings or studio street coordinates are invented. Customer questions are rendered as ordinary visible HTML.

The sitemap contains the 15 canonical pages and reciprocal language alternates. The dates page carries Event structured data for the published dates still to come, with no offers. The root language entry remains crawlable and carries the shared site-name graph, while preserving language routing and the English canonical target. Retired workshop URLs are noindex redirects. Set `CONTENT_MODIFIED` in `scripts/seo.py` only when published page content changes. `scripts/check-seo.py` runs in CI before packaging and verifies canonical URLs, language clusters, metadata, structured data, images, guides and privacy.

`robots.txt` permits search crawlers, including AI search crawlers. `/llms.txt` is an optional factual guide; `/llms-full.txt` is generated from visible editorial page text so it stays in sync. These files are conveniences for systems that use them, not a Google ranking feature: [Google’s current AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide) applies ordinary search fundamentals. Publishing does not guarantee indexing or AI citations. The deployed sitemap can also be submitted in the studio’s verified webmaster accounts.

## Counting visits

The studio counts its visits itself, with no outside service. Each page sends one short note (the page, the site the visitor came from, their language and time zone, phone or computer) to a small Apps Script that writes it as a row of the studio's own Google Sheet, where a tab adds the rows up week by week. No cookie, nothing kept on the visitor's device, no name and no address.

- `scripts/visits/visits.js`: what runs on the pages. It also notes a link followed out of the site (the Naver shop, Instagram), a date added to a calendar, a company enquiry sent, and an address that was not found.
- `scripts/visits/Code.gs`: the collector. It lives in the Sheet's own Apps Script project, apart from the Control Room, with access to that one spreadsheet only. Its header says how to install it; a change to it has to be pasted there and deployed again, a push does not do it.
- `scripts/visits/collector.qa.mjs`: the collector's checks (`node scripts/visits/collector.qa.mjs`), run at each deploy.
- `scripts/count-visits.py`: the last build step. It adds the lines to every page of `_site`; a page that only forwards carries them inside itself, ahead of the forwarding.
- `content/visits.json`: the collector's address. While it is empty nothing is added and nothing is counted.

A visit is counted when someone arrives from elsewhere; it counts arrivals, not people. Weeks run Monday to Sunday, Seoul time. To keep a device of the studio out of the count, open any page on it once with `?count=off` (`?count=on` to be counted again). Automated browsers and search robots are not counted.

## Design and content references

The walk with Robey (28 September 2026) replaced the filmed homepage and gave every page its paper, navy linen and pen hand; the design prototype and its review notes are in `../prototypes/monjo-slow/`. The earlier September 2026 revision draws on the approved 15 September Incheon Illustration Korea copy, the September LinkedIn visual system, July partner/corporate decks, and the studio’s writing platform. The palette is navy `#16243F`, white `#FFFFFF`, deep ink `#131A2A` and restrained red `#B0392E`, on paper and navy linen textures. Robey speaks in Nanum Pen Script; the studio speaks in Gowun Batang, with Gowun Dodum for small labels.

The current notebooks have **blank 105gsm pages with removable lined and grid guides**. Individual-piece photographs illustrate examples, not guaranteed stock. Company imagery shows Studio Monjo samples, not claimed client commissions. Raw photography and videos are kept outside this repository and were not modified.
