import json, re

d = json.load(open(r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\questions.json", encoding="utf-8"))
qs = d["questions"]
valid_classes = {s["id"]: {c["id"] for c in s["classes"]} for s in d["systems"]}

errs = []
for q in qs:
    if q["systemId"] not in valid_classes:
        errs.append(f"{q['id']}: unknown systemId {q['systemId']}")
    elif q["wheelClassId"] not in valid_classes[q["systemId"]]:
        errs.append(f"{q['id']}: unknown wheelClassId {q['wheelClassId']} for {q['systemId']}")
    if "**" in q["stem"] or any("**" in o for o in q["options"]):
        errs.append(f"{q['id']}: leftover markdown ** in stem/options")
    if len(q["options"]) < 2:
        errs.append(f"{q['id']}: <2 options")
    if not q["correct"] or any(c < 0 or c >= len(q["options"]) for c in q["correct"]):
        errs.append(f"{q['id']}: invalid correct index {q['correct']}")

print(f"Deep QA checked {len(qs)} questions across {len(d['systems'])} systems -> {len(errs)} errors")
for e in errs[:20]:
    print("  ERR:", e)

print("\n=== SPOT CHECK (1 NEW SAMPLE PER SPECIALTY) ===")
seen_sys = set()
for q in qs:
    if q["systemId"] in seen_sys:
        continue
    if q["sourceForm"].startswith("Dr. Hasan") or q["sourceForm"].startswith("Antimicrobial"):
        seen_sys.add(q["systemId"])
        ans_ltr = ",".join(chr(65+c) for c in q["correct"])
        print(f"[{q['id']} | {q['systemId']} / {q['wheelClassId']}] ({len(q['options'])} opts, Ans={ans_ltr}) {q['stem'][:105]}...")
