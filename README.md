# القاموس المختصر لمصطلحات علوم الرياضيات والحاسوب — الموقع العام

The public, read-only version of the local app, published with GitHub Pages.
Every push to `main` rebuilds and publishes the site (`.github/workflows/pages.yml`).

This is a repository of its own, kept next to the `app` folder:

```
ArabicLean/
  app/             the local app (editing)
  glossary-site/   this repository (publishing)
```

## First time

1. Create an empty **public** repository on GitHub, for example `ArabicComputerScience/arabic-glossary`.
2. In that repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Put the workflow file `pages.yml` (sent separately) in `.github\workflows\` inside this folder.
   Without it nothing is published.
4. In a terminal, in this folder:

```
docker run --rm -v "%cd%\..:/w" -w /w/glossary-site python:3.12-slim python -B sync.py
git init -b main
git add -A
git commit -m "First version"
git remote add origin https://github.com/ArabicComputerScience/arabic-glossary.git
git push -u origin main
```

(The first line is for the Windows Command Prompt; it copies the latest data.)

## Each time after

Double-click `publish.bat` (Docker Desktop must be running). It copies the latest data, commits and pushes.

## What is published

Everything in the glossary database: terms, translations, references, quotations, reasons for choices and the
library list. Do not type private notes into those fields.

## Files

- `sync.py` copies data, `exporter.py`, `style.css` and the category names from `../app`
- `build.py` + `templates/` + `assets/` build the site into `_site/`
- `data/glossary.sql` is a text snapshot of the database, so git shows what changed

To preview locally: `pip install -r requirements.txt`, `python build.py`, then open `_site/index.html`.

## License — الرخصة

- **Code** (Python files, templates, scripts, styles): MIT, see `LICENSE`.
- **Dictionary content** (terms, translations, meanings, notes; `data/` and the published pages and downloads):
  [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/),
  © Zouhair El Hadiq, see `LICENSE-DATA`.
- **Not covered:** quotations from books remain the property of their authors and publishers.
- Dictionary data comes in part from [arabterm](https://github.com/forzagreen/arabterm) (CC BY 4.0); it has been
  selected and edited here.

محتوى القاموس مرخّص برخصة CC BY 4.0: يجوز لكل شخص نسخه وتعديله ونشره مع ذكر المصدر.
الاقتباسات من الكتب ملك لأصحابها ولا تشملها الرخصة.
