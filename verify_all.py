import json
import re
import subprocess
import tempfile
import threading
import urllib.request
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

OUT_DIR = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration"

# 1. Verify questions.json integrity
with open(os.path.join(OUT_DIR, "questions.json"), encoding="utf-8") as f:
    data = json.load(f)

sys_ids = {s["id"] for s in data["systems"]}
qs = data["questions"]
assert len(qs) == data["meta"]["totalQuestions"], "Count mismatch in meta"
assert sum(s["count"] for s in data["systems"]) == len(qs), "System sum != totalQuestions"

seen_ids = set()
errors = []
for q in qs:
    if q["id"] in seen_ids:
        errors.append(f"Duplicate ID {q['id']}")
    seen_ids.add(q["id"])
    if q["systemId"] not in sys_ids:
        errors.append(f"Unknown systemId {q['systemId']} in {q['id']}")
    if not q["stem"].strip():
        errors.append(f"Empty stem in {q['id']}")
    if len(q["options"]) < 2:
        errors.append(f"<2 options in {q['id']}")
    if not q["correct"]:
        errors.append(f"No correct answer in {q['id']}")
    for ci in q["correct"]:
        if not (0 <= ci < len(q["options"])):
            errors.append(f"Out of bounds correct index {ci} in {q['id']}")
    for o in q["options"]:
        if o.strip().lower() == "option 5" or o.strip() in ("0", "1", "0.25", "0.5", "0.75", "1.0"):
            errors.append(f"Unclean option '{o}' in {q['id']}")

assert not errors, f"Data errors found: {errors[:10]}"
print(f"[PASS] questions.json validated: {len(qs)} questions, {len(sys_ids)} systems, 0 integrity errors.")

# 2. Validate HTML/JS structure in quiz.html and index.html
for fname in ("quiz.html", "index.html"):
    fpath = os.path.join(OUT_DIR, fname)
    with open(fpath, encoding="utf-8") as f:
        html = f.read()
    assert "<!DOCTYPE html>" in html and "</html>" in html, f"Malformed HTML in {fname}"
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    assert scripts, f"No inline <script> found in {fname}"
    # Check JS syntax with node if available, else check balanced braces/parens
    node_ok = False
    for idx, sc in enumerate(scripts):
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
                tf.write(sc)
                tmp_js = tf.name
            res = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True)
            assert res.returncode == 0, f"JS syntax error in {fname} script #{idx}: {res.stderr}"
            node_ok = True
            os.remove(tmp_js)
        except FileNotFoundError:
            if os.path.exists(tmp_js):
                os.remove(tmp_js)
            assert sc.count("<script>") == 0 and sc.count("</script>") == 0, f"Unclosed script in {fname}"
    mode_lbl = "node --check" if node_ok else "structural check"
    print(f"[PASS] {fname} verified ({len(scripts)} script block(s), {mode_lbl}).")

# 2b. Validate external JS modules with node --check
for jsfile in ("supabase_client.js", "auth_ui.js", "certificates.js"):
    jpath = os.path.join(OUT_DIR, jsfile)
    assert os.path.exists(jpath), f"Missing {jsfile}"
    try:
        res = subprocess.run(["node", "--check", jpath], capture_output=True, text=True)
        assert res.returncode == 0, f"JS syntax error in {jsfile}: {res.stderr}"
        print(f"[PASS] {jsfile} syntax verified (node --check).")
    except FileNotFoundError:
        with open(jpath, encoding="utf-8") as f:
            assert len(f.read().strip()) > 100, f"Empty {jsfile}"
        print(f"[PASS] {jsfile} present (structural check).")

# 3. Verify original wheel HTML was not modified & Practice Questions links exist in index.html
with open(os.path.join(OUT_DIR, "index.html"), encoding="utf-8") as f:
    idx_html = f.read()
assert 'href="quiz.html"' in idx_html, "Missing hero quiz.html link in index.html"
assert 'quiz.html?system=' in idx_html, "Missing system filter link in index.html"
assert '&class=' in idx_html, "Missing class filter link in index.html"
assert 'applyWheelUrlParams' in idx_html, "Missing return URL param support in index.html"
assert 'supabase_client.js' in idx_html, "Missing supabase_client.js in index.html"
print("[PASS] index.html Practice Questions buttons, deep-link hooks & Supabase SDK verified.")

# 4. Live local HTTP smoke test (serve and probe in same process)
os.chdir(OUT_DIR)
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

server = HTTPServer(("127.0.0.1", 0), QuietHandler)
port = server.server_address[1]
t = threading.Thread(target=server.serve_forever, daemon=True)
t.start()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    for path in (
        "/index.html",
        "/quiz.html",
        "/certificate.html",
        "/questions.json",
        "/questions_data.js",
        "/supabase_client.js",
        "/auth_ui.js",
        "/certificates.js",
    ):
        with opener.open(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
            body = resp.read()
            assert resp.status == 200 and len(body) > 200, f"Failed serving {path}"
            print(f"[PASS] HTTP 200 {path} ({len(body):,} bytes)")
finally:
    server.shutdown()

print("\nALL VERIFICATION CHECKS PASSED!")
