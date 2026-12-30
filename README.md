# Dennis Trautwein – academic homepage

Static website without a build step. `index.html` can be opened directly in a browser.

| File | Purpose |
|---|---|
| `index.html` | main page |
| `legal.html` | legal notice and privacy policy (Impressum, Datenschutz) |
| `style.css` | layout, colours and fonts |
| `own-bib.bib` | bibliography |
| `make_pubs.py` | generates the publication list in `index.html` from `own-bib.bib` |
| `images/`, `fonts/` | images and locally served fonts |

To add a publication, add an entry to `own-bib.bib` and run `python3 make_pubs.py`.

The research images are subject to the sources and licences given in their captions.
The fonts are licensed under the SIL Open Font License (see `fonts/`).

