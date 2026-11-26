"""Static acceptance checks for Part 6 Extended. Does not touch the database or 2FA."""
from pathlib import Path
import ast

ROOT = Path(__file__).resolve().parent

# Syntax-check application Python files without importing the app or running migrations.
for path in ROOT.glob("*.py"):
    if path.name.startswith("test_"):
        continue
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

shop = (ROOT / "shop.py").read_text(encoding="utf-8")
app = (ROOT / "app.py").read_text(encoding="utf-8")
index = (ROOT / "templates/index.html").read_text(encoding="utf-8")
base = (ROOT / "templates/base.html").read_text(encoding="utf-8")
css = (ROOT / "static/style.css").read_text(encoding="utf-8")
assert "per_page = 6" in shop
assert '"This email is already used"' in shop
assert 'app.jinja_env.filters["display_date"]' in app
assert "Hello, {{ current_user['name'] }}" in index
assert "Showing {{ total_books }} books" in index
assert "Cart ({{ cart_count }})" in base
assert "repeat(5, minmax(0, 1fr))" in css
assert "repeat(2, minmax(0, 1fr))" in css
assert "grid-template-columns: minmax(0, 1fr)" in css
assert "def about()" in shop
assert "abort(404)" in shop
print("Part 6 Extended static checks passed. No database or 2FA code was executed.")
