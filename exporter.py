"""Build the dictionary from the database, sorted alphabetically, in several formats."""
import csv
import html
import io
import json
import re
import unicodedata

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

APP_NAME = "القاموس المختصر لمصطلحات علوم الرياضيات والحاسوب"
TITLE = {"en": APP_NAME + " (إنجليزي – عربي)", "ar": APP_NAME + " (عربي – إنجليزي)"}
UNVERIFIED = "غير محقّق"


# ---------- data and ordering ----------

def english_key(s):
    s = unicodedata.normalize("NFKD", s).casefold()
    s = "".join(c for c in s if not unicodedata.combining(c))
    letters = re.sub(r"^[^a-z0-9]+", "", s)
    return (0 if letters[:1].isalpha() else 1, letters, s)


def arabic_key(s):
    """Arabic alphabetical order: vowel marks, hamza forms and the article ال are ignored."""
    s = "".join(c for c in s if not unicodedata.combining(c) and c != "ـ")
    s = s.translate(str.maketrans("أإآٱىئؤة", "ااااييوه"))
    s = " ".join(w[2:] if w.startswith("ال") and len(w) > 3 else w for w in s.split())
    first = s[:1]
    return (0 if "\u0621" <= first <= "\u064a" else 1, s.casefold())


def heading(entry, sort):
    group, key = (arabic_key if sort == "ar" else english_key)(entry["arabic"] if sort == "ar" else entry["english"])[:2]
    if group or not key:
        return "#"
    return key[0] if sort == "ar" else key[0].upper()


def load(conn, scope="verified", sort="en", category="", categories=None):
    """scope 'verified': approved translations only. 'all': every term; unapproved ones list all their options.
    sort 'en': one entry per English term. sort 'ar': one entry per Arabic translation."""
    categories = categories or {}
    where, args = ("WHERE category = ?", [category]) if category else ("", [])
    terms = conn.execute(f"SELECT id, english, category, meaning FROM terms {where}", args).fetchall()
    choice = {r[0]: r[1] for r in conn.execute("SELECT term_id, translation_id FROM choices")}
    trs, refs = {}, {}
    for tr_id, term_id, arabic in conn.execute("SELECT id, term_id, arabic FROM translations ORDER BY position, id"):
        trs.setdefault(term_id, []).append((tr_id, arabic))
    for tr_id, code, page, quote in conn.execute("""SELECT r.translation_id, d.code, r.page, r.quote FROM translation_refs r
                                                    JOIN dictionaries d ON d.id=r.dictionary_id ORDER BY d.code"""):
        refs.setdefault(tr_id, []).append({"code": code, "page": page, "quote": quote})
    out = []
    for term_id, english, cat, meaning in terms:
        verified = term_id in choice
        if scope == "verified" and not verified:
            continue
        options = [t for t in trs.get(term_id, []) if not verified or t[0] == choice[term_id]]
        groups = [[o] for o in options] if sort == "ar" else [options]
        for g in groups:
            out.append({"english": english, "arabic": "، ".join(a for _, a in g), "verified": verified,
                        "category": categories.get(cat, cat or ""), "meaning": meaning or "",
                        "refs": [r for tr_id, _ in g for r in refs.get(tr_id, [])]})
    if sort == "ar":
        out.sort(key=lambda e: (arabic_key(e["arabic"]), english_key(e["english"])))
    else:
        out.sort(key=lambda e: english_key(e["english"]))
    return out


def sections(entries, sort):
    result = []
    for e in entries:
        h = heading(e, sort)
        if not result or result[-1][0] != h:
            result.append((h, []))
        result[-1][1].append(e)
    return result


def ref_text(r):
    return r["code"] + (f" ص {r['page']}" if r["page"] else "")


def info(entries):
    n = sum(not e["verified"] for e in entries)
    return f"عدد المداخل: {len(entries)}" + (f" (منها {n} {UNVERIFIED})" if n else "")


# ---------- formats ----------

def to_html(entries, sort, details, printable=False):
    x = html.escape
    parts = []
    for letter, group in sections(entries, sort):
        parts.append(f'<h2>{x(letter)}</h2>')
        for e in group:
            en, ar = f'<b class="en"><bdi>{x(e["english"])}</bdi></b>', f'<b class="arw"><bdi>{x(e["arabic"] or "—")}</bdi></b>'
            first, second = (ar, en) if sort == "ar" else (en, ar)
            mark = "" if e["verified"] else f' <span class="u">{UNVERIFIED}</span>'
            body = f"<p>{first} — {second}{mark}</p>"
            if details:
                if e["category"] or e["meaning"]:
                    body += f'<p class="m">[{x(e["category"])}] <bdi>{x(e["meaning"])}</bdi></p>'
                if e["refs"]:
                    body += f'<p class="r">{x("؛ ".join(map(ref_text, e["refs"])))}</p>'
                body += "".join(f'<blockquote dir="auto">{x(r["quote"])} ({x(ref_text(r))})</blockquote>'
                                for r in e["refs"] if r["quote"])
            parts.append(f'<div class="e">{body}</div>')
    button = '<button onclick="window.print()">طباعة / حفظ PDF</button>' if printable else ""
    return f"""<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{TITLE[sort]}</title>
<style>
body {{ font:12pt/1.6 "Amiri","Noto Naskh Arabic","Traditional Arabic","Segoe UI",serif; max-width:60rem; margin:1.5rem auto; padding:0 1rem; }}
h1 {{ text-align:center; color:#026573; margin-bottom:0; }} .info {{ text-align:center; color:#666; }}
main {{ column-gap:2rem; direction:{"rtl" if sort == "ar" else "ltr"}; }}
h2 {{ color:#026573; border-bottom:2px solid #026573; break-after:avoid; margin:.8rem 0 .3rem; }}
.e {{ break-inside:avoid; margin-bottom:.5rem; direction:{"rtl" if sort == "ar" else "ltr"}; }}
.e p {{ margin:0; }} .m, .r {{ color:#555; font-size:.85em; }} blockquote {{ margin:0; padding-inline-start:.6rem; border-inline-start:3px solid #ccc; font-size:.9em; }}
.u {{ color:#a31f1f; font-size:.75em; }} button {{ font:inherit; display:block; margin:0 auto 1rem; padding:.3rem 1rem; }}
@media print {{ main {{ column-count:2; }} button {{ display:none; }} body {{ margin:0; max-width:none; font-size:10.5pt; }} @page {{ margin:15mm; }} }}
</style></head><body>
<h1>{TITLE[sort]}</h1><p class="info">{info(entries)}</p>{button}
<main>{"".join(parts)}</main>
</body></html>"""


def to_markdown(entries, sort, details):
    def md(s):
        return re.sub(r"([\\`*_\[\]<>#|])", r"\\\1", s)
    lines = [f"# {TITLE[sort]}", "", info(entries), ""]
    for letter, group in sections(entries, sort):
        lines += [f"## {md(letter)}", ""]
        for e in group:
            first, second = (e["arabic"], e["english"]) if sort == "ar" else (e["english"], e["arabic"] or "—")
            mark = "" if e["verified"] else f" _({UNVERIFIED})_"
            lines.append(f"- **{md(first)}** — {md(second)}{mark}")
            if details:
                if e["category"] or e["meaning"]:
                    lines.append(f"  - {md(e['category'])}: {md(e['meaning'])}")
                if e["refs"]:
                    lines.append("  - " + md("؛ ".join(map(ref_text, e["refs"]))))
                lines += [f"  - > {md(r['quote'])} ({md(ref_text(r))})" for r in e["refs"] if r["quote"]]
        lines.append("")
    return "\n".join(lines)


def rows(entries, sort, details):
    head = ["العربية", "English"] if sort == "ar" else ["English", "العربية"]
    head += ["محقّق"] + (["المجال", "المعنى", "المراجع", "الاقتباسات"] if details else [])
    yield head
    for e in entries:
        row = [e["arabic"], e["english"]] if sort == "ar" else [e["english"], e["arabic"]]
        row.append("نعم" if e["verified"] else "لا")
        if details:
            row += [e["category"], e["meaning"], "؛ ".join(map(ref_text, e["refs"])),
                    " | ".join(f"{r['quote']} ({ref_text(r)})" for r in e["refs"] if r["quote"])]
        yield row


def to_csv(entries, sort, details):
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf)
    for row in rows(entries, sort, details):
        # a leading apostrophe stops spreadsheets from reading a cell as a formula
        w.writerow(["'" + c if c[:1] in ("=", "+", "-", "@") else c for c in row])
    return buf.getvalue()


def to_xlsx(entries, sort, details):
    wb = Workbook()
    ws = wb.active
    ws.title = "المعجم"
    ws.sheet_view.rightToLeft = True
    for i, row in enumerate(rows(entries, sort, details), 1):
        for j, value in enumerate(row, 1):
            cell = ws.cell(i, j, value)
            cell.data_type = "s"  # text, never a formula
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if i == 1:
                cell.font = Font(bold=True)
    for col, width in zip("ABCDEFG", [30, 30, 8, 22, 50, 24, 50]):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_json(entries, sort, details):
    keep = None if details else ("english", "arabic", "verified")
    data = [{k: v for k, v in e.items() if keep is None or k in keep} for e in entries]
    return json.dumps({"title": TITLE[sort], "sorted_by": "arabic" if sort == "ar" else "english",
                       "entries": data}, ensure_ascii=False, indent=2)


def to_docx(entries, sort, details):
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.size = Pt(11)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:cs"), "Traditional Arabic")

    def para(parts, rtl, style=None, center=False):
        p = doc.add_paragraph(style=style)
        if rtl:
            p._p.get_or_add_pPr().insert_element_before(OxmlElement("w:bidi"), "w:spacing", "w:ind", "w:jc", "w:rPr")
        p.paragraph_format.space_after = Pt(2)
        if center:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for text, bold, grey in parts:
            run = p.add_run(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
            run.bold = bold
            if bold:
                run.font.cs_bold = True
            if grey:
                run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
            if re.search(r"[\u0600-\u06ff]", text):
                run.font.rtl = True
        return p

    rtl = sort == "ar"
    para([(TITLE[sort], True, False)], True, "Title", center=True)
    para([(info(entries), False, True)], True, center=True)
    for letter, group in sections(entries, sort):
        para([(letter, True, False)], rtl, "Heading 1")
        for e in group:
            first, second = (e["arabic"], e["english"]) if rtl else (e["english"], e["arabic"] or "—")
            parts = [(first, True, False), (" — ", False, False), (second, False, False)]
            if not e["verified"]:
                parts.append((f"  ({UNVERIFIED})", False, True))
            para(parts, rtl)
            if details:
                if e["category"] or e["meaning"]:
                    para([(f"[{e['category']}] ", False, True), (e["meaning"], False, True)], rtl)
                if e["refs"]:
                    para([("؛ ".join(map(ref_text, e["refs"])), False, True)], rtl)
                for r in e["refs"]:
                    if r["quote"]:
                        para([(f"«{r['quote']}» ({ref_text(r)})", False, False)], bool(re.search(r"[\u0600-\u06ff]", r["quote"])))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


TEX = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#", "%": r"\%",
       "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}"}


def to_latex(entries, sort, details):
    def esc(s):
        return "".join(TEX.get(c, r"{\symbolfont " + c + "}" if "\u2100" <= c <= "\u2bff" else c) for c in s)

    # each run of a string gets the font of its script, whatever language surrounds it
    arabic = "\u0600-\u06ff"

    def en(s):
        return "".join(r"\textarabic{" + esc(p) + "}" if re.match(f"[{arabic}]", p) else r"\textenglish{" + esc(p) + "}"
                       for p in re.findall(f"[{arabic}]+(?: +[{arabic}]+)*|[^{arabic}]+", s))

    def mixed(s):  # text inside a right-to-left paragraph
        return "".join(esc(p) if re.match(f"[{arabic} ]", p) else r"\textenglish{" + esc(p.strip()) + "}" + " " * p.endswith(" ")
                       for p in re.findall(f"[{arabic} ]+|[^{arabic}]+", s))

    ltr = sort != "ar"
    if ltr:  # the page, and so the column order, runs left to right
        mixed = en
    ar = (lambda s: r"\textarabic{" + s + "}") if ltr else (lambda s: s)
    out = [r"% Compile with XeLaTeX", r"\documentclass[11pt,a4paper,twocolumn]{article}",
           r"\usepackage[margin=18mm]{geometry}", r"\usepackage{fontspec,amssymb}", r"\usepackage{polyglossia}",
           *([r"\setmainlanguage{english}", r"\setotherlanguage[numerals=maghrib]{arabic}"] if ltr else
             [r"\setmainlanguage[numerals=maghrib]{arabic}", r"\setotherlanguage{english}"]),
           r"\newfontfamily\arabicfont[Script=Arabic]{Amiri}", r"\newfontfamily\englishfont{DejaVu Serif}[Scale=0.85]", r"\newfontfamily\symbolfont{DejaVu Sans}[Scale=0.85]",
           r"\setlength{\parindent}{0pt}", r"\setlength{\parskip}{3pt}", r"\begin{document}",
           r"\begin{center}{\LARGE\bfseries " + ar(TITLE[sort]) + r"}\\[4pt]" + ar(info(entries)) + r"\end{center}"]
    for letter, group in sections(entries, sort):
        out.append(r"\section*{" + (esc(letter) if sort == "ar" else en(letter)) + "}")
        for e in group:
            a, b = r"\textbf{" + mixed(e["arabic"] or "—") + "}", r"\textbf{" + en(e["english"]) + "}"
            first, second = (a, b) if sort == "ar" else (b, a)
            out.append(first + " --- " + second + ("" if e["verified"] else r" {\footnotesize " + ar("(" + UNVERIFIED + ")") + "}"))
            if details:
                if e["category"] or e["meaning"]:
                    out.append(r"\\{\footnotesize [" + mixed(e["category"]) + "] " + en(e["meaning"]) + "}")
                if e["refs"]:
                    out.append(r"\\{\footnotesize " + ar("؛ ").join(en(r["code"]) + (" " + ar(f"ص {r['page']}") if r["page"] else "")
                                                               for r in e["refs"]) + "}")
                out += [r"\begin{quote}\footnotesize " + mixed(r["quote"]) + r"\end{quote}" for r in e["refs"] if r["quote"]]
            out.append("")
    out.append(r"\end{document}")
    return "\n".join(out)


# format -> (builder, media type, file extension)
FORMATS = {
    "docx": (to_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    "xlsx": (to_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "csv": (to_csv, "text/csv; charset=utf-8", "csv"),
    "html": (to_html, "text/html; charset=utf-8", "html"),
    "md": (to_markdown, "text/markdown; charset=utf-8", "md"),
    "tex": (to_latex, "application/x-tex; charset=utf-8", "tex"),
    "json": (to_json, "application/json", "json"),
}
