import json
from collections import Counter
import build_questions as bq

rows = bq.read_xlsx_rows(bq.XLSX_PATH)
parsed = [bq.parse_row(r, v) for r, v in rows[1:] if any(str(x).strip() for x in v)]

print("=== ALL UNIQUE SOURCE FORMS IN EXCEL (RAW ROW COUNT vs UNIQUE STEMS) ===")
form_raw = Counter(p['form'] for p in parsed)
form_unique = {}
for form_name in sorted(form_raw.keys()):
    stems = set(bq.norm_stem(p['stem']) for p in parsed if p['form'] == form_name)
    form_unique[form_name] = len(stems)
    print(f"  {form_raw[form_name]:4d} raw | {len(stems):3d} unique | {form_name}")

print("\n=== CHECKING ALL EXCEL QUESTIONS FOR CNS KEYWORDS ===")
cns_kw = ['alzheimer', 'donepezil', 'memantine', 'parkinson', 'levodopa', 'selegiline', 'opioid', 'morphine', 'fentanyl', 'naloxone', 'baclofen', 'tizanidine', 'dantrolene', 'cyclobenzaprine', 'spasm', 'lidocaine', 'bupivacaine', 'anesthetic', 'seizure', 'epilep', 'phenytoin', 'valpro', 'carbamazepine', 'benzodiazep', 'diazepam', 'ssri', 'fluoxetine', 'antidepressant', 'antipsychotic', 'haloperidol', 'lithium']
with open(r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\questions.json", encoding='utf-8') as f:
    data = json.load(f)

cns_qs = [q for q in data['questions'] if q['systemId'] == 'cns']
print(f"\nCurrently in CNS: {len(cns_qs)} questions")
for t, c in Counter(q['topic'] for q in cns_qs).items():
    print(f"  {t}: {c}")
print("Source forms in CNS:")
for sf, c in Counter(q['sourceForm'] for q in cns_qs).items():
    print(f"  {sf}: {c}")

print("\nNon-CNS questions containing CNS keywords (checking for any misclassified CNS items):")
for q in data['questions']:
    if q['systemId'] == 'cns':
        continue
    txt = (q['stem'] + ' ' + ' '.join(q['options'])).lower()
    hits = [k for k in cns_kw if k in txt]
    if hits:
        print(f"  [{q['id']} | {q['systemId']} | {q['sourceForm']}] hits={hits} | {q['stem'][:95]}")
