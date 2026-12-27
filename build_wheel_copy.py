import json

OUT_DIR = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration"
SRC_WHEEL = f"{OUT_DIR}\\wheel_original.html"
DEST_WHEEL = f"{OUT_DIR}\\index.html"
QJSON_PATH = f"{OUT_DIR}\\questions.json"

with open(QJSON_PATH, encoding="utf-8") as f:
    qdata = json.load(f)

sys_counts = {}
sys_quiz_map = {}
sys_label_map = {}
cls_counts = {}
for s in qdata["systems"]:
    sys_counts[s["id"]] = s["count"]
    sys_quiz_map[s["id"]] = s["id"]
    sys_label_map[s["id"]] = s["short"]
    for wid in s.get("wheelIds", []):
        sys_counts[wid] = s["count"]
        sys_quiz_map[wid] = s["id"]
        sys_label_map[wid] = s["short"]
    for c in s.get("classes", []):
        if c.get("count", 0) > 0:
            cls_counts[c["id"]] = c["count"]
total_q = qdata["meta"]["totalQuestions"]

with open(SRC_WHEEL, encoding="utf-8") as f:
    html = f.read()

# 1. Add sleek CSS for Practice Questions buttons + prominent Author Byline below title
EXTRA_CSS = """
  .hero { flex-direction: column !important; align-items: stretch !important; gap: 11px !important; padding: 18px 22px !important; }
  .hero h1 { font-size: 26px !important; font-weight: 900 !important; letter-spacing: -0.02em !important; line-height: 1.2 !important; text-shadow: 0 2px 6px rgba(0,0,0,0.22); }
  .hero-kicker span { letter-spacing: 0.12em; color: #fde68a; font-weight: 800; }
  .hero-top-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    width: 100%;
  }
  .hero-left { flex: 1 1 380px !important; }
  .author-byline {
    margin: 2px 0 0;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 10px;
    padding: 8px 14px;
    border-radius: 10px;
    background: rgba(15, 23, 42, 0.28);
    border-left: 4px solid #fbbf24;
    border-top: 1px solid rgba(255, 255, 255, 0.18);
    border-right: 1px solid rgba(255, 255, 255, 0.18);
    border-bottom: 1px solid rgba(255, 255, 255, 0.18);
  }
  .author-byline .author-name {
    font-size: 21px;
    font-weight: 900;
    color: #fde047;
    letter-spacing: 0.015em;
    text-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
  }
  .author-byline .author-role {
    font-size: 14.5px;
    font-weight: 600;
    color: #ffffff;
  }
  .free-access-banner {
    display: block;
    width: 100%;
    padding: 8px 14px;
    border-radius: 10px;
    background: linear-gradient(90deg, rgba(16, 185, 129, 0.28) 0%, rgba(13, 148, 136, 0.24) 100%);
    border: 1px solid rgba(110, 231, 183, 0.62);
    color: #ecfdf5;
    font-size: 13.8px;
    font-weight: 700;
    letter-spacing: 0.01em;
    line-height: 1.45;
  }
  .btn-nav-active {
    background: #ffffff;
    color: #6e1e2b;
    border-color: #ffffff;
    font-weight: 800;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.16);
  }
  .btn-nav-active:hover { background: #fdf2f4; }
  .btn-quiz-hero {
    background: rgba(255, 255, 255, 0.16);
    color: #ffffff;
    border: 1.5px solid rgba(255, 255, 255, 0.55);
    font-weight: 800;
  }
  .btn-quiz-hero:hover { background: #ffffff; color: #6e1e2b; }
  .practice-strip {
    margin-top: 8px;
    padding: 8px 12px;
    border-radius: 10px;
    background: var(--ui-surface);
    border: 1px solid var(--ui-border);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
  }
  .practice-strip-label {
    font-size: 12.5px;
    font-weight: 700;
    color: var(--ui-muted);
  }
  .practice-strip-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 7px;
    align-items: center;
  }
  .practice-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 12px;
    border-radius: 8px;
    font-size: 12.5px;
    font-weight: 700;
    text-decoration: none;
    color: #ffffff;
    background: var(--ui-navy);
    border: 1px solid transparent;
    transition: transform 0.14s, filter 0.14s;
  }
  .practice-btn:hover { transform: translateY(-1px); filter: brightness(1.08); }
  .practice-btn.class-btn { background: var(--ui-maroon); }
  .practice-btn.subtle-btn {
    background: var(--ui-surface-alt);
    color: var(--ui-text);
    border-color: var(--ui-border);
  }
</style>"""

assert "</style>" in html, "Missing </style>"
html = html.replace("</style>", EXTRA_CSS, 1)

# 1b. Update hero layout: Title + Nav Buttons on top row; prominent gold Dr. Khaled Muhsen Hasan + Free-Access Banner directly underneath
OLD_HERO_LEFT = """    <div class="hero-left">
      <div class="hero-kicker">
        <span>GLOBAL CLINICAL PHARMACOLOGY EDUCATION</span>
        <span class="faculty-badge" style="cursor:default">
          Dr. Khaled M. Hasan — Professor of Clinical Pharmacology, Clinical Drug Therapy &amp; Clinical Research
        </span>
      </div>
      <h1>Clinical Pharmacology — Interactive Drug Wheel</h1>"""

NEW_HERO_LEFT = """    <div class="hero-top-row">
    <div class="hero-left">
      <div class="hero-kicker">
        <span>GLOBAL CLINICAL PHARMACOLOGY EDUCATION</span>
      </div>
      <h1>Clinical Pharmacology — Interactive Drug Wheel</h1>"""

assert OLD_HERO_LEFT in html, "Missing hero-left block"
html = html.replace(OLD_HERO_LEFT, NEW_HERO_LEFT, 1)

HERO_END_ANCHOR = '      <button class="btn btn-ghost" id="theme-btn" onclick="toggleTheme()">🌙 Dark Mode</button>\n    </div>\n  </header>'
HERO_END_REPLACE = (
    '      <button class="btn btn-ghost" id="theme-btn" onclick="toggleTheme()">🌙 Dark Mode</button>\n'
    '    </div>\n'
    '    </div>\n'
    '    <div class="author-byline">\n'
    '      <span class="author-name">Dr. Khaled Muhsen Hasan</span>\n'
    '      <span class="author-role">— Professor of Clinical Pharmacology, Clinical Drug Therapy &amp; Clinical Research</span>\n'
    '    </div>\n'
    '    <div class="free-access-banner">✓ 100% Free Courses, Drug Wheel &amp; Practice Questions Worldwide • Optional Signed Unit Certificates ($10 / Unit) — Earn All 10 &amp; Receive the Comprehensive Certificate FREE</div>\n'
    '  </header>'
)
assert HERO_END_ANCHOR in html, "Missing hero-end anchor"
html = html.replace(HERO_END_ANCHOR, HERO_END_REPLACE, 1)
html = html.replace("Dr. Khaled M. Hasan", "Dr. Khaled Muhsen Hasan")

# 2. Add side-by-side Drug Wheel (active) + Practice Quiz buttons in hero-actions
HERO_ANCHOR = '<a class="btn btn-yt" href="https://www.youtube.com/@AcdemicEducation"'
HERO_INJECT = (
    '<a class="btn btn-nav-active" id="hero-wheel-btn" href="index.html" '
    'title="Clinical Pharmacology Interactive Drug Wheel (Current Page)">'
    '🎡 Drug Wheel</a>\n      '
    f'<a class="btn btn-quiz-hero" id="hero-quiz-btn" href="quiz.html" '
    f'title="Open the Full Clinical Pharmacology Practice Question Bank ({total_q} Questions)">'
    f'📝 Practice Quiz ({total_q})</a>\n      '
    + HERO_ANCHOR
)
assert HERO_ANCHOR in html, "Missing hero-actions anchor"
html = html.replace(HERO_ANCHOR, HERO_INJECT, 1)

# 3. Add a sleek, single-row context-aware Practice Questions strip right below .class-bar
CLASS_BAR_ANCHOR = '<div class="class-bar" id="class-bar"></div>'
PRACTICE_STRIP_HTML = (
    CLASS_BAR_ANCHOR
    + '\n  <div class="practice-strip" id="practice-strip"></div>'
)
assert CLASS_BAR_ANCHOR in html, "Missing class-bar anchor"
html = html.replace(CLASS_BAR_ANCHOR, PRACTICE_STRIP_HTML, 1)

# 4. Inject dynamic Practice Questions updater + URL param deep-linking (?system=...&class=...)
INIT_ANCHOR = "renderAll();\nselectDrug(state.drugIdx, true, false);"
assert INIT_ANCHOR in html, "Missing init anchor"

INJECTED_JS = f"""
// === Practice Question Bank Integration (reads live counts from questions.json) ===
const QUIZ_META = {{
  total: {total_q},
  sysCounts: {json.dumps(sys_counts)},
  sysQuizMap: {json.dumps(sys_quiz_map)},
  sysLabelMap: {json.dumps(sys_label_map)},
  clsCounts: {json.dumps(cls_counts)}
}};

function renderPracticeStrip() {{
  const strip = document.getElementById("practice-strip");
  if (!strip) return;
  const u = currentUnit();
  const c = currentClass();
  const quizSysId = QUIZ_META.sysQuizMap[u.id] || u.id;
  const quizSysLabel = QUIZ_META.sysLabelMap[u.id] || u.short;
  const sysCnt = QUIZ_META.sysCounts[u.id] || 0;
  const clsCnt = (!c.isCase && !c.isCombo) ? (QUIZ_META.clsCounts[c.id] || 0) : 0;

  let btns = "";
  if (clsCnt > 0) {{
    btns += `<a class="practice-btn class-btn" href="quiz.html?system=${{encodeURIComponent(quizSysId)}}&class=${{encodeURIComponent(c.id)}}">🎯 Practice ${{escapeXml(c.name)}} (${{clsCnt}}) →</a>`;
  }}
  if (sysCnt > 0) {{
    btns += `<a class="practice-btn" style="background:${{u.color}}" href="quiz.html?system=${{encodeURIComponent(quizSysId)}}">📝 Practice All ${{escapeXml(quizSysLabel)}} (${{sysCnt}}) →</a>`;
  }} else {{
    btns += `<a class="practice-btn subtle-btn" href="quiz.html">📝 Practice Full Quiz Bank (${{QUIZ_META.total}}) →</a>`;
  }}
  if (sysCnt > 0) {{
    btns += `<a class="practice-btn subtle-btn" href="quiz.html">All 10 Units (${{QUIZ_META.total}})</a>`;
  }}

  const labelText = sysCnt > 0
    ? `Board-Style Practice Questions for ${{quizSysLabel}}:`
    : `${{u.name}} practice bank coming soon — explore other systems in the Quiz Bank:`;

  strip.innerHTML =
    `<span class="practice-strip-label">${{escapeXml(labelText)}}</span>` +
    `<div class="practice-strip-actions">${{btns}}</div>`;
}}

// Wrap renderAll so the Practice Questions bar always stays in sync with the active tab/class
const _origRenderAll = renderAll;
renderAll = function() {{
  _origRenderAll();
  renderPracticeStrip();
}};

// Refresh counts dynamically from questions.json when hosted on GitHub Pages
fetch("questions.json")
  .then(r => r.ok ? r.json() : null)
  .then(d => {{
    if (!d || !d.systems) return;
    QUIZ_META.total = d.meta && d.meta.totalQuestions ? d.meta.totalQuestions : QUIZ_META.total;
    const sc = {{}}, sqm = {{}}, slm = {{}}, cc = {{}};
    d.systems.forEach(s => {{
      sc[s.id] = s.count || 0;
      sqm[s.id] = s.id;
      slm[s.id] = s.short || s.name;
      (s.wheelIds || []).forEach(wid => {{
        sc[wid] = s.count || 0;
        sqm[wid] = s.id;
        slm[wid] = s.short || s.name;
      }});
      (s.classes || []).forEach(c => {{ if (c.count > 0) cc[c.id] = c.count; }});
    }});
    QUIZ_META.sysCounts = sc;
    QUIZ_META.sysQuizMap = sqm;
    QUIZ_META.sysLabelMap = slm;
    QUIZ_META.clsCounts = cc;
    const hb = document.getElementById("hero-quiz-btn");
    if (hb) hb.textContent = `📝 Practice Quiz (${{QUIZ_META.total}})`;
    renderPracticeStrip();
  }})
  .catch(() => {{}});

// Support returning from quiz.html via ?system=<id>&class=<id>
(function applyWheelUrlParams() {{
  try {{
    const p = new URLSearchParams(location.search);
    const sysId = (p.get("system") || "").trim().toLowerCase();
    const clsId = (p.get("class") || "").trim().toLowerCase();
    if (sysId) {{
      const uIdx = ALL_UNITS.findIndex(u => u.id.toLowerCase() === sysId);
      if (uIdx >= 0) {{
        state.unitIdx = uIdx;
        state.classIdx = 0;
        state.drugIdx = 0;
        if (clsId) {{
          const cIdx = ALL_UNITS[uIdx].classes.findIndex(c => c.id.toLowerCase() === clsId);
          if (cIdx >= 0) state.classIdx = cIdx;
        }}
      }}
    }}
  }} catch(e) {{}}
}})();

renderAll();
selectDrug(state.drugIdx, true, false);
"""

html = html.replace(INIT_ANCHOR, INJECTED_JS, 1)

# 5. Include Supabase JS SDK + Shared Supabase Client + Account UI + 10-Unit Certificate Engine
if 'auth_ui.js' not in html:
    html = html.replace(
        '</body>',
        '<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>\n'
        '<script src="supabase_client.js"></script>\n'
        '<script src="auth_ui.js"></script>\n'
        '<script src="certificates.js"></script>\n</body>',
        1
    )

with open(DEST_WHEEL, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Created upgraded wheel copy: {DEST_WHEEL} ({len(html):,} bytes)")
