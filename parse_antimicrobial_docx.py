import re
import json
import zipfile
import xml.etree.ElementTree as ET

DOCX_PATH = r"C:\Users\hkhal\.gemini\antigravity\brain\6de3e4c8-d36b-4514-bb56-b28a048f58aa\.user_uploaded\media_1798376946741_714d5bc0.docx"
OUT_JSON = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\antimicrobial_62.json"

SECTION_MAP = {
    1: ("Antibacterials — Principles of Therapy", "abx_principles"),
    2: ("Antibacterials — Cell Wall Inhibitors", "abx_cellwall"),
    3: ("Antibacterials — Protein Synthesis Inhibitors", "abx_protein"),
    4: ("Antibacterials — Nucleic Acid, Folate & Urinary Agents", "abx_nucleic"),
    5: ("Antibacterials — Clinical Vignettes & Stewardship", "abx_stewardship"),
}

EXPECTED_KEYS = {
    1:'B', 2:'C', 3:'B', 4:'C', 5:'A', 6:'B', 7:'A', 8:'B', 9:'D', 10:'B', 11:'B', 12:'C', 13:'B', 14:'B',
    15:'B', 16:'C', 17:'A', 18:'A', 19:'C', 20:'C', 21:'C', 22:'A', 23:'B', 24:'C', 25:'D', 26:'B', 27:'D', 28:'B', 29:'A', 30:'B',
    31:'A', 32:'B', 33:'B', 34:'C', 35:'A', 36:'C', 37:'C', 38:'D', 39:'C', 40:'B', 41:'E', 42:'A', 43:'D', 44:'B',
    45:'A', 46:'D', 47:'C', 48:'B', 49:'B', 50:'C', 51:'A', 52:'A', 53:'C', 54:'C', 55:'A', 56:'D', 57:'A',
    58:'D', 59:'C', 60:'B', 61:'B', 62:'B'
}

def extract_paragraphs(docx_path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(docx_path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    paras = []
    # Only top-level body paragraphs (ignore answer-key table at end, or stop before Answer Key at a Glance)
    body = root.find('w:body', ns)
    for child in body:
        tag = child.tag.split('}')[-1]
        if tag == 'p':
            txt = ''.join(t.text or '' for t in child.findall('.//w:t', ns)).strip()
            if txt:
                paras.append(txt)
    return paras

paras = extract_paragraphs(DOCX_PATH)
questions = []
current_section = 1
i = 0
n = len(paras)

while i < n:
    line = paras[i]
    if re.match(r'^Answer Key at a Glance', line, re.I):
        break
    m_sec = re.match(r'^Section\s+(\d+)\.', line)
    if m_sec:
        current_section = int(m_sec.group(1))
        i += 1
        continue
    m_q = re.match(r'^(\d+)\.\s+(.*)$', line)
    if m_q:
        qnum = int(m_q.group(1))
        stem = m_q.group(2).strip()
        i += 1
        # Collect continuation lines of stem until "A. "
        while i < n and not re.match(r'^A\.\s+', paras[i]):
            if re.match(r'^Section\s+\d+\.', paras[i]) or re.match(r'^Answer Key', paras[i], re.I):
                break
            stem += "\n" + paras[i]
            i += 1
        opts = []
        for expected_ltr in ['A', 'B', 'C', 'D', 'E']:
            if i < n:
                m_o = re.match(rf'^{expected_ltr}\.\s+(.*)$', paras[i])
                if m_o:
                    opts.append(m_o.group(1).strip())
                    i += 1
        ans_ltr = None
        if i < n:
            m_ans = re.match(r'^Answer:\s*([A-E])\b', paras[i], re.I)
            if m_ans:
                ans_ltr = m_ans.group(1).upper()
                i += 1
        rationale_parts = []
        while i < n:
            nxt = paras[i]
            if re.match(r'^(\d+)\.\s+', nxt) or re.match(r'^Section\s+\d+\.', nxt) or re.match(r'^Answer Key', nxt, re.I):
                break
            rationale_parts.append(nxt)
            i += 1
        rationale_body = "\n\n".join(rationale_parts).strip()
        rationale = f"Correct Answer: {ans_ltr}. {rationale_body}" if ans_ltr else rationale_body
        topic_label, cls_id = SECTION_MAP[current_section]
        questions.append({
            "qnum": qnum,
            "systemId": "antimicrobials",
            "topic": topic_label,
            "wheelClassId": cls_id,
            "type": "mcq",
            "stem": stem,
            "options": opts,
            "correct": [ord(ans_ltr) - ord('A')] if ans_ltr else [],
            "ansLetter": ans_ltr,
            "rationale": rationale,
            "sourceForm": "Antimicrobial Therapy Review Questions 2026 (Dr. Hasan)",
            "cohort": "2026",
            "sourceRow": qnum,
            "recoveredOptions": False,
            "reviewFlag": ""
        })
    else:
        i += 1

print(f"Parsed {len(questions)} questions.")
errors = []
if len(questions) != 62:
    errors.append(f"Expected 62 questions, got {len(questions)}")
for q in questions:
    qn = q['qnum']
    if len(q['options']) != 5:
        errors.append(f"Q{qn}: expected 5 options, got {len(q['options'])}")
    if q['ansLetter'] != EXPECTED_KEYS.get(qn):
        errors.append(f"Q{qn}: parsed answer {q['ansLetter']} != expected {EXPECTED_KEYS.get(qn)}")
    if len(q['rationale']) < 40:
        errors.append(f"Q{qn}: short rationale ({len(q['rationale'])} chars)")

if errors:
    print("ERRORS FOUND:")
    for e in errors:
        print("  -", e)
else:
    print("ALL 62 QUESTIONS VERIFIED 100% (5 options A-E, exact answer key match, full rationales)!")

from collections import Counter
print("Section breakdown:")
for t, c in Counter(q['topic'] for q in questions).items():
    print(f"  {t}: {c}")

# Strip helper keys before saving
clean_out = []
for q in questions:
    item = {k: v for k, v in q.items() if k not in ('qnum', 'ansLetter')}
    clean_out.append(item)

with open(OUT_JSON, 'w', encoding='utf-8') as f:
    json.dump(clean_out, f, ensure_ascii=False, indent=2)
print("Saved to", OUT_JSON)
