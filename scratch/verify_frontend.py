import re
import urllib.request
from pathlib import Path

BASE = Path(r"d:\Lutter\Kuliah\Kuliah\Dasar Pemrograman Jaringan\TR Mikrotik")

# 1. Check CSS syntax (braces & media queries)
css = (BASE / "static/css/style.css").read_text(encoding="utf-8")
# Strip comments before counting braces
css_no_comments = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
open_braces = css_no_comments.count("{")
close_braces = css_no_comments.count("}")
assert open_braces == close_braces, f"Brace mismatch in CSS: {{={open_braces}, }}={close_braces}"
print(f"[OK] CSS braces balanced: {open_braces} pairs")

# Check @media queries
media_queries = re.findall(r"@media\s*\(([^)]+)\)", css_no_comments)
print(f"[OK] CSS @media rules: {media_queries}")

# Check no .hide-on-mobile display: none exists
assert not re.search(r"\.hide-on-mobile\s*\{[^}]*display\s*:\s*none", css_no_comments), \
    "Found display:none on .hide-on-mobile!"
print("[OK] No display:none on .hide-on-mobile")

# 2. Check HTML tables & IDs
html = (BASE / "templates/index.html").read_text(encoding="utf-8")
app_js = (BASE / "static/js/app.js").read_text(encoding="utf-8")

assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in html, "Missing clean viewport meta!"
print("[OK] Clean viewport meta present")

tables = re.findall(r'<table\s+class="([^"]*)"', html)
print(f"[OK] Found {len(tables)} tables: {tables}")
for idx, tcls in enumerate(tables, 1):
    assert "glass-table" in tcls, f"Table {idx} missing glass-table"

# Verify every getElementById in app.js exists in html
js_ids = set(re.findall(r"document\.getElementById\(['\"]([^'\"]+)['\"]\)", app_js))
html_ids = set(re.findall(r'\bid=["\']([^"\']+)["\']', html))
missing_ids = js_ids - html_ids
assert not missing_ids, f"IDs in app.js missing from index.html: {missing_ids}"
print(f"[OK] All {len(js_ids)} getElementById targets exist in index.html")

# Verify every onsubmit / onclick function name called in index.html exists in app.js
handlers = set(re.findall(r'on(?:click|submit|change|input)=["\']([a-zA-Z0-9_]+)\(', html))
js_defs = set(re.findall(r'(?:async\s+)?function\s+([a-zA-Z0-9_]+)\s*\(', app_js))
missing_handlers = handlers - js_defs
assert not missing_handlers, f"Event handlers in index.html missing in app.js: {missing_handlers}"
print(f"[OK] All {len(handlers)} event handlers in index.html exist in app.js")

import sys
sys.path.insert(0, str(BASE))
from app import app

# 3. Verify Flask HTTP responses via test client
client = app.test_client()
for path in ["/", "/static/css/style.css", "/static/js/app.js", "/static/js/api.js"]:
    resp = client.get(path)
    assert resp.status_code == 200, f"HTTP {resp.status_code} on {path}"
    body = resp.get_data(as_text=True)
    assert len(body) > 100
    if path == "/static/css/style.css":
        assert "wide-table" in body and "flex-direction: column" in body
    print(f"[OK] HTTP 200 {path} ({len(body)} bytes)")

print("ALL FRONTEND INTEGRITY & SERVER ASSET CHECKS PASSED!")
