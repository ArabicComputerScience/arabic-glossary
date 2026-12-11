"""Build the public, read-only site in _site/ from data/glossary.sql. GitHub Actions runs this after every push."""
import json
import shutil
import sqlite3
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

import exporter

HERE = Path(__file__).resolve().parent
OUT = HERE / "_site"
FORMATS = [("docx", "Word"), ("xlsx", "Excel"), ("csv", "CSV"), ("html", "HTML"), ("md", "Markdown"),
           ("tex", "LaTeX"), ("json", "JSON")]


def load_db():
    conn = sqlite3.connect(":memory:")
    conn.executescript((HERE / "data" / "glossary.sql").read_text(encoding="utf-8"))
    conn.row_factory = sqlite3.Row
    return conn


def web_link(link, page=None, offset=None):
    if not link or not link.startswith(("http://", "https://")):
        return None
    if page is not None and offset is not None and "archive.org" in link:
        return f"{link}/page/n{page + offset - 1}/mode/1up"
    return link


def main():
    conn = load_db()
    categories = json.loads((HERE / "data" / "categories.json").read_text(encoding="utf-8"))
    env = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]))
    env.filters["cat_ar"] = lambda c: categories.get(c, c or "")

    terms = [dict(r) for r in conn.execute("SELECT id, english, category, meaning FROM terms")]
    terms.sort(key=lambda t: exporter.english_key(t["english"]))
    choices = {r["term_id"]: dict(r) for r in conn.execute("SELECT * FROM choices")}
    flagged = {r[0] for r in conn.execute("SELECT term_id FROM todo")}
    books = [dict(r) for r in conn.execute("SELECT * FROM dictionaries ORDER BY code")]
    trs, refs, used = {}, {}, {}
    for r in conn.execute("SELECT * FROM translations ORDER BY position, id"):
        trs.setdefault(r["term_id"], []).append(dict(r))
    english = {t["id"]: t["english"] for t in terms}
    for r in conn.execute("""SELECT r.translation_id, r.page, r.quote, d.id AS book_id, d.code, d.title, d.link,
                                    d.page_offset, x.term_id, x.arabic
                             FROM translation_refs r JOIN dictionaries d ON d.id=r.dictionary_id
                             JOIN translations x ON x.id=r.translation_id ORDER BY d.code"""):
        ref = dict(r, url=web_link(r["link"], r["page"], r["page_offset"]), english=english[r["term_id"]])
        refs.setdefault(r["translation_id"], []).append(ref)
        used.setdefault(r["book_id"], []).append(ref)

    rows = []
    for t in terms:
        options = trs.get(t["id"], [])
        choice = choices.get(t["id"])
        chosen = next((o for o in options if choice and o["id"] == choice["translation_id"]), None)
        rows.append({
            "id": t["id"], "en": t["english"], "cat": t["category"] or "",
            "catAr": categories.get(t["category"], t["category"] or ""), "meaning": t["meaning"] or "",
            "options": [o["arabic"] for o in options], "chosen": chosen["arabic"] if chosen else "",
            "reason": (choice or {}).get("reason") or "", "date": ((choice or {}).get("chosen_at") or "")[:10],
            "red": not choice and t["id"] in flagged,
            "confirmed": any(refs.get(o["id"]) for o in options),
            "refs": [r["code"] + (f" ص {r['page']}" if r["page"] else "") + (f": {r['quote']}" if r["quote"] else "")
                     for r in refs.get(chosen["id"], [])] if chosen else [],
        })
    counts = {"total": len(rows), "red": sum(r["red"] for r in rows), "green": len(choices),
              "confirmed": sum(r["confirmed"] for r in rows)}
    used_cats = sorted({r["cat"] for r in rows if r["cat"]})

    if OUT.exists():
        shutil.rmtree(OUT)
    for sub in ("assets", "term", "book", "download"):
        (OUT / sub).mkdir(parents=True)
    for name in ("style.css", "site.css", "site.js"):
        shutil.copyfile(HERE / "assets" / name, OUT / "assets" / name)
    data = json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    (OUT / "assets" / "terms.js").write_text("window.TERMS=" + data + ";", encoding="utf-8")

    def page(path, template, root="", **context):
        html = env.get_template(template).render(root=root, name=exporter.APP_NAME, counts=counts, **context)
        (OUT / path).write_text(html, encoding="utf-8")

    page("index.html", "list.html", view="all", cats=used_cats)
    page("red.html", "list.html", view="red", cats=used_cats)
    page("green.html", "list.html", view="green", cats=used_cats)
    for t in terms:
        page(f"term/{t['id']}.html", "term.html", "../", term=t, trs=trs.get(t["id"], []), refs=refs,
             choice=choices.get(t["id"]), flagged=t["id"] in flagged)
    page("library.html", "library.html", books=books, used=used)
    for b in books:
        page(f"book/{b['id']}.html", "book.html", "../", book=b, url=web_link(b["link"]),
             cites=sorted(used.get(b["id"], []), key=lambda r: exporter.english_key(r["english"])))

    downloads = []
    for sort, sort_label in (("en", "إنجليزي – عربي"), ("ar", "عربي – إنجليزي")):
        for scope, scope_label in (("verified", "المحقّقة فقط"), ("all", "كل المصطلحات")):
            entries = exporter.load(conn, scope, sort, "", categories)
            files = []
            printable = f"dictionary-{sort}-{scope}-print.html"
            (OUT / "download" / printable).write_text(
                exporter.to_html(entries, sort, True, printable=True), encoding="utf-8")
            files.append((printable, "PDF (معاينة وطباعة)", False))
            for key, label in FORMATS:
                build, _, ext = exporter.FORMATS[key]
                content = build(entries, sort, True)
                name = f"dictionary-{sort}-{scope}.{ext}"
                (OUT / "download" / name).write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
                files.append((name, label, True))
            downloads.append({"title": f"{sort_label} — {scope_label}", "count": len(entries), "files": files})
    page("export.html", "export.html", downloads=downloads)
    page("404.html", "404.html")
    print(f"Built {len(terms)} term pages, {len(books)} book pages in {OUT}")


if __name__ == "__main__":
    main()
