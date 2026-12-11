"""Copy what the public site needs from the local app into this repository. Standard library only.

Reads the database without changing it. Run it through publish.bat, or: python sync.py [path/to/app]
"""
import ast
import json
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "app"


def main():
    db = APP / "data" / "glossary.db"
    if not db.exists():
        sys.exit(f"Database not found: {db}")
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    with open(HERE / "data" / "glossary.sql", "w", encoding="utf-8", newline="\n") as f:  # text, so git shows changes
        for line in conn.iterdump():
            f.write(line + "\n")
    terms, chosen = (conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("terms", "choices"))
    conn.close()

    for node in ast.parse((APP / "app.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CATEGORIES_AR":
            (HERE / "data" / "categories.json").write_text(
                json.dumps(ast.literal_eval(node.value), ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copyfile(APP / "exporter.py", HERE / "exporter.py")
    shutil.copyfile(APP / "static" / "style.css", HERE / "assets" / "style.css")
    print(f"Synced {terms} terms ({chosen} verified).")


if __name__ == "__main__":
    main()
