import json, re
from parse_onedrive_banks import read_docx_lines

d = json.load(open(r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_extra_questions.json", encoding="utf-8"))
print("BAD ITEM 286:", json.dumps(d[286], indent=2))

ra = read_docx_lines("ra_oa.docx")
print("\n=== ra_oa headings ===")
for i, l in enumerate(ra):
    if any(k in l.lower() for k in ["rheumatoid", "osteoarthritis"]) and len(l) < 95 and not l.startswith("Case:"):
        print(f"  [{i:03d}] {l}")

mg = read_docx_lines("cns_mig.docx")
qs = [(i, l) for i, l in enumerate(mg) if re.match(r"^Question\s+\d+", l, re.I)]
print(f"\n=== cns_mig ({len(qs)} headers) ===")
parsed_stems = set(q["stem"][:30] for q in d if "Migraine" in q["sourceForm"])
for i, l in qs:
    nxt = mg[i+1] if i+1 < len(mg) else ""
    if nxt[:30] not in parsed_stems:
        nxt2 = mg[i+2][:70] if i+2 < len(mg) else ""
        print(f"  MISSED [{i:03d}] {l} | +1={nxt[:80]} | +2={nxt2}")
