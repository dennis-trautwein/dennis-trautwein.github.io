#!/usr/bin/env python3
"""
make_pubs.py – erzeugt die Publikationsliste der Homepage aus own-bib.bib.

Aufruf (im Homepage-Ordner):
    python3 make_pubs.py

Das Skript ersetzt in index.html alles zwischen
    <!-- PUBLICATIONS:START -->  und  <!-- PUBLICATIONS:END -->
sowie das Datum zwischen
    <!-- UPDATED:START -->  und  <!-- UPDATED:END -->.
Nummerierung: durchgehend absteigend; die Dissertation steht am Ende und ist [1],
die älteste Arbeit [2]. Innerhalb eines Jahres gilt die Reihenfolge in der .bib (neueste zuerst).

Verweise unter "Research" stehen als
    <p class="key-papers" data-keys="schluessel1 schluessel2"></p>
in index.html; das Skript setzt dort die passenden Nummern [n] ein.
Es braucht nur die Python-Standardbibliothek (Python 3.8+).

Ausgewertete Zusatzfelder in der .bib:
    themes   = {bio, twophase, visco}   -> Filter auf der Seite
    status   = {submitted}              -> Artikel erscheint unter "Preprints"
    status   = {accepted | toappear}    -> Kennzeichnung "to appear"
    category = {abstract}               -> Extended Abstract, wird nicht angezeigt
    eprint   = {2512.22831}             -> arXiv-Link
"""

import datetime
import html
import re
import unicodedata
from pathlib import Path

# ------------------------------------------------------------------ Einstellungen
BIB_FILE = Path(__file__).with_name("own-bib.bib")
HTML_FILE = Path(__file__).with_name("index.html")

# Eigener Name, wie er in der .bib steht (Nachname, Initialen) -> wird fett gesetzt
OWN_NAMES = {("Trautwein", "D.")}

# Reihenfolge und Überschriften der Gruppen
GROUPS = [
    ("preprint", "Preprints"),
    ("refereed", "Refereed articles"),
    ("thesis", "Thesis"),
]

THEME_LABELS = {
    "bio": "Phase-field models in biology",
    "twophase": "Two-phase flow",
    "visco": "Viscoelastic fluids",
}


# ------------------------------------------------------------------ BibTeX lesen
def parse_bib(text):
    """Sehr kleiner, aber robuster BibTeX-Parser für einfache Einträge."""
    entries = []
    i = 0
    while True:
        m = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,").search(text, i)
        if not m:
            break
        etype, key = m.group(1).lower(), m.group(2)
        pos = m.end()
        depth = 1
        j = pos
        while j < len(text) and depth > 0:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        body = text[pos : j - 1]
        fields = parse_fields(body)
        if "type" in fields:  # Feld "type" (z.B. "Ph.D. Thesis") nicht mit dem Eintragstyp verwechseln
            fields["typelabel"] = fields.pop("type")
        entries.append({**fields, "type": etype, "key": key})
        i = j
    return entries


def parse_fields(body):
    fields = {}
    i = 0
    n = len(body)
    while i < n:
        m = re.compile(r"\s*,?\s*([A-Za-z_\-]+)\s*=\s*").match(body, i)
        if not m:
            break
        name = m.group(1).lower()
        i = m.end()
        if i >= n:
            break
        if body[i] == "{":
            depth, j = 1, i + 1
            while j < n and depth > 0:
                if body[j] == "{":
                    depth += 1
                elif body[j] == "}":
                    depth -= 1
                j += 1
            value = body[i + 1 : j - 1]
        elif body[i] == '"':
            j = i + 1
            while j < n and body[j] != '"':
                j += 1
            value = body[i + 1 : j]
            j += 1
        else:
            j = i
            while j < n and body[j] not in ",\n":
                j += 1
            value = body[i:j]
        fields[name] = " ".join(value.split())
        i = j
    return fields


# ------------------------------------------------------------------ LaTeX -> Unicode
ACCENTS = {
    "'": "\u0301", '"': "\u0308", "`": "\u0300", "^": "\u0302",
    "~": "\u0303", "=": "\u0304", ".": "\u0307", "v": "\u030C",
    "u": "\u0306", "H": "\u030B", "c": "\u0327", "k": "\u0328",
}


def latex_to_text(s):
    s = s.replace(r"\i", "i").replace(r"\&", "&")

    def accent(m):
        return m.group(2) + ACCENTS[m.group(1)]

    s = re.sub(r"\\([\'\"`^~=.vuHck])\s*\{?\s*([A-Za-z])\s*\}?", accent, s)
    s = s.replace("---", "\u2014").replace("--", "\u2013")
    s = re.sub(r"(?<!\\)~", "\u00A0", s)
    s = s.replace("{", "").replace("}", "")
    s = re.sub(r"\\[A-Za-z]+\s*", "", s)  # übrige Makros entfernen
    return unicodedata.normalize("NFC", " ".join(s.split()))


# ------------------------------------------------------------------ Formatierung
def format_authors(raw):
    people = [p.strip() for p in raw.split(" and ") if p.strip()]
    out = []
    for p in people:
        if "," in p:
            last, first = [x.strip() for x in p.split(",", 1)]
        else:  # "H. Garcke"
            parts = p.split()
            first, last = " ".join(parts[:-1]), parts[-1]
        last_t, first_t = latex_to_text(last), latex_to_text(first)
        name = html.escape(f"{first_t}\u00A0{last_t}" if first_t else last_t)
        if (last_t, first_t) in OWN_NAMES:
            name = f'<strong class="me">{name}</strong>'
        out.append(name)
    if len(out) <= 2:
        return " and ".join(out)
    return ", ".join(out[:-1]) + ", and " + out[-1]


def esc(e, field):
    return html.escape(latex_to_text(e.get(field, "")))


def venue_line(e):
    t, year, status = e["type"], esc(e, "year"), e.get("status", "")
    if t == "article":
        if status == "submitted":
            return f"Submitted, {year}"
        v = f"<em>{esc(e, 'journal')}</em>"
        if status in ("accepted", "toappear"):
            return v + ", to appear"
        bits = ""
        if e.get("volume"):
            bits += f" <b>{esc(e, 'volume')}</b>"
            if e.get("number"):
                bits += f"({esc(e, 'number')})"
        if e.get("pages"):
            bits += (":" if e.get("volume") else ", ") + esc(e, "pages")
        return f"{v}{bits}, {year}"
    if t == "inproceedings":
        v = f"In: <em>{esc(e, 'booktitle')}</em>"
        if e.get("series"):
            v += f", {esc(e, 'series')} {esc(e, 'volume')}"
        elif e.get("volume"):
            v += f" <b>{esc(e, 'volume')}</b>"
        if status == "submitted":
            return v + ", submitted"
        if status in ("accepted", "toappear"):
            return v + ", to appear"
        if e.get("pages"):
            v += f", {esc(e, 'pages')}"
        return f"{v}, {year}"
    if t == "phdthesis":
        return f"{esc(e, 'typelabel') or 'Ph.D. thesis'}, {esc(e, 'school')}, {year}"
    return year


def links(e):
    out = []
    if e.get("doi") and "arxiv" not in e["doi"].lower():
        out.append(("DOI", "https://doi.org/" + e["doi"]))
    if e.get("eprint"):
        out.append(("arXiv:" + e["eprint"], "https://arxiv.org/abs/" + e["eprint"]))
    if e.get("url") and not e.get("doi"):
        out.append(("Link", e["url"]))
    return "".join(
        f'<a class="pub-link" href="{html.escape(u)}">{html.escape(label)}</a>'
        for label, u in out
    )


def group_of(e):
    """Gruppe eines Eintrags; None = wird nicht angezeigt (z.B. Extended Abstracts)."""
    if e.get("category") == "abstract":
        return None
    if e["type"] == "phdthesis":
        return "thesis"
    if e["type"] == "article" and e.get("status") == "submitted":
        return "preprint"
    if e["type"] in ("article", "inproceedings"):
        return "refereed"
    return None


def render(entries):
    by_group = {g: [] for g, _ in GROUPS}
    for e in entries:
        g = group_of(e)
        if g:
            by_group[g].append(e)
    for g in by_group:  # sort() ist stabil: bei gleichem Jahr bleibt die Reihenfolge der .bib
        by_group[g].sort(key=lambda e: -int(e.get("year", "0") or 0))
    keys = [e["key"] for g, _ in GROUPS for e in by_group[g]]
    labels = {key: len(keys) - i for i, key in enumerate(keys)}  # von unten nach oben gezählt
    titles = {e["key"]: esc(e, "title") for e in entries}

    total = sum(len(v) for v in by_group.values())
    lines = [f'<p class="pub-count" aria-live="polite"><span id="pub-shown">{total}</span> of {total} shown</p>']
    for g, heading in GROUPS:
        items = by_group[g]
        if not items:
            continue
        lines.append(f'<section class="pub-group" data-group="{g}">')
        lines.append(f"  <h3>{heading}</h3>")
        lines.append('  <ol class="pub-list">')
        for e in items:
            themes = " ".join(t.strip() for t in e.get("themes", "").split(",") if t.strip())
            theme_names = ", ".join(THEME_LABELS.get(t, t) for t in themes.split())
            lines.append(
                f'    <li class="pub" id="pub-{html.escape(e["key"])}" data-themes="{themes}">\n'
                f'      <span class="pub-num">[{labels[e["key"]]}]</span>\n'
                f'      <p class="pub-title">{esc(e, "title")}</p>\n'
                f'      <p class="pub-authors">{format_authors(e.get("author", ""))}</p>\n'
                f'      <p class="pub-venue">{venue_line(e)}</p>\n'
                f'      <p class="pub-meta">{links(e)}'
                f'<span class="pub-themes" title="Research themes">{html.escape(theme_names)}</span></p>\n'
                f"    </li>"
            )
        lines.append("  </ol>")
        lines.append("</section>")
    return "\n".join(lines), total, labels, titles


def fill_key_papers(page, labels, titles):
    """Setzt in allen <p class="key-papers" data-keys="..."> die Nummern [n] ein (aufsteigend)."""

    def fill(m):
        keys = m.group(1).split()
        missing = [k for k in keys if k not in labels]
        if missing:
            raise SystemExit(f"Key papers: Schlüssel nicht in der Publikationsliste: {', '.join(missing)}")
        refs = ", ".join(
            f'<a href="#pub-{html.escape(k)}" title="{titles[k]}">[{labels[k]}]</a>' for k in sorted(keys, key=labels.get)
        )
        return f'<p class="key-papers" data-keys="{m.group(1)}">Key papers: {refs}</p>'

    return re.sub(r'<p class="key-papers" data-keys="([^"]*)">.*?</p>', fill, page, flags=re.S)


def replace_between(text, tag, new):
    pattern = re.compile(rf"(<!-- {tag}:START -->)(.*?)(<!-- {tag}:END -->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"Marker <!-- {tag}:START/END --> nicht in {HTML_FILE.name} gefunden.")
    return pattern.sub(lambda m: m.group(1) + "\n" + new + "\n" + m.group(3), text)


def main():
    entries = parse_bib(BIB_FILE.read_text(encoding="utf-8"))
    block, total, labels, titles = render(entries)
    page = HTML_FILE.read_text(encoding="utf-8")
    page = replace_between(page, "PUBLICATIONS", block)
    page = fill_key_papers(page, labels, titles)
    today = datetime.date.today().strftime("%B %Y")
    page = replace_between(page, "UPDATED", today)
    HTML_FILE.write_text(page, encoding="utf-8")
    print(f"{total} Publikationen nach {HTML_FILE.name} geschrieben ({len(entries)} Einträge in der .bib).")


if __name__ == "__main__":
    main()
