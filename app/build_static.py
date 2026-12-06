"""Copy the map page and its forecast data into docs/ so GitHub Pages can host the prototype."""
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
(DOCS / "data").mkdir(parents=True, exist_ok=True)
shutil.copy(HERE / "static" / "index.html", DOCS / "index.html")
for f in (HERE / "data").glob("*.json"):
    shutil.copy(f, DOCS / "data" / f.name)
(DOCS / ".nojekyll").touch()
print("static site written to", DOCS)
