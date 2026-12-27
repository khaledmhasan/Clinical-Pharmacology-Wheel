import re
import json
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

XLSX_PATH = r"C:\Users\hkhal\.gemini\antigravity\brain\6de3e4c8-d36b-4514-bb56-b28a048f58aa\.user_uploaded\media_1798375146636_a433fadb.xlsx"


def col_to_idx(col_str):
    idx = 0
    for ch in col_str:
        idx = idx * 26 + (ord(ch.upper()) - ord('A') + 1)
    return idx - 1


def read_xlsx_rows(path):
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        sst = []
        if 'xl/sharedStrings.xml' in z.namelist():
            root = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall('m:si', ns):
                parts = [t.text for t in si.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t') if t.text]
                sst.append(''.join(parts))

        sheet_xml = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
        rows = []
        for row_el in sheet_xml.findall('.//m:sheetData/m:row', ns):
            r_num = int(row_el.attrib.get('r', len(rows) + 1))
            row_vals = {}
            max_c = 0
            for c_el in row_el.findall('m:c', ns):
                ref = c_el.attrib.get('r', '')
                m_ref = re.match(r'([A-Z]+)(\d+)', ref)
                c_idx = col_to_idx(m_ref.group(1)) if m_ref else max_c
                max_c = max(max_c, c_idx)
                t = c_el.attrib.get('t', '')
                val = ''
                if t == 's':
                    v_el = c_el.find('m:v', ns)
                    if v_el is not None and v_el.text is not None:
                        val = sst[int(v_el.text)]
                elif t == 'inlineStr':
                    parts = [el.text for el in c_el.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t') if el.text]
                    val = ''.join(parts)
                else:
                    v_el = c_el.find('m:v', ns)
                    if v_el is not None and v_el.text is not None:
                        val = v_el.text
                row_vals[c_idx] = val
            arr = [row_vals.get(i, '') for i in range(max(max_c + 1, 14))]
            rows.append((r_num, arr))
        return rows


def normalize_text(s):
    s = str(s or '').strip().lower()
    s = re.sub(r'\s+', ' ', s)
    return s


def parse_row(r_num, vals):
    a = str(vals[0]).strip()
    # Check if shifted by 1 column (Col A is year like 2028.0 or 2027.0)
    if re.match(r'^20\d{2}(\.0)?$', a):
        year = a.replace('.0', '')
        form = str(vals[1]).strip()
        qnum = str(vals[2]).strip().replace('.0', '')
        qtype = str(vals[3]).strip()
        stem = str(vals[4]).strip()
        opts = [str(vals[i]).strip() for i in range(5, 10)]
        ans = str(vals[10]).strip()
        rationale = str(vals[11]).strip()
        inc_rationale = str(vals[12]).strip()
        points = str(vals[13]).strip() if len(vals) > 13 else ''
        shifted = True
    else:
        year = ''
        form = a
        qnum = str(vals[1]).strip().replace('.0', '')
        qtype = str(vals[2]).strip()
        stem = str(vals[3]).strip()
        opts = [str(vals[i]).strip() for i in range(4, 9)]
        ans = str(vals[9]).strip()
        rationale = str(vals[10]).strip()
        inc_rationale = str(vals[11]).strip()
        points = str(vals[12]).strip()
        shifted = False
    return {
        'row': r_num,
        'shifted': shifted,
        'year': year,
        'form': form,
        'qnum': qnum,
        'qtype': qtype,
        'stem': stem,
        'opts': opts,
        'ans': ans,
        'rationale': rationale,
        'inc_rationale': inc_rationale,
        'points': points,
    }


rows = read_xlsx_rows(XLSX_PATH)
parsed = [parse_row(r, v) for r, v in rows[1:] if any(str(x).strip() for x in v)]
print(f"Total non-empty data rows: {len(parsed)}")
print(f"Shifted rows fixed: {sum(1 for p in parsed if p['shifted'])}")

# Deduplicate by normalized stem + normalized options
seen = {}
exact_dups = 0
unique_items = []
for p in parsed:
    key = normalize_text(p['stem'])
    if key in seen:
        exact_dups += 1
        # Keep the one with more rationale if existing has none
        existing = seen[key]
        if len(p['rationale']) > len(existing['rationale']):
            seen[key] = p
    else:
        seen[key] = p

unique_items = list(seen.values())
print(f"Exact stem duplicates removed: {exact_dups}")
print(f"Unique questions by stem: {len(unique_items)}")

# Audit issues among unique items
no_answer = []
beyond_e = []
opt5_placeholder = []
type_mismatch = []
empty_stem = []
pct_options = []

for q in unique_items:
    if not q['stem']:
        empty_stem.append(q)
    if not q['ans']:
        no_answer.append(q)
    # Check answers referencing F, G, H, I, J
    ans_parts = [x.strip() for x in q['ans'].split('|') if x.strip()]
    letters = []
    for part in ans_parts:
        m = re.match(r'^([A-Z]):\s*(.*)$', part)
        if m:
            letters.append((m.group(1), m.group(2).strip()))
    if any(ltr > 'E' for ltr, _ in letters):
        beyond_e.append((q, letters))
    if any(normalize_text(o) == 'option 5' for o in q['opts']):
        opt5_placeholder.append(q)
    if len(letters) > 1 and q['qtype'] == 'MCQ':
        type_mismatch.append((q, letters))
    if any(o in ('0.25', '0.5', '0.75', '1') for o in q['opts']):
        pct_options.append(q)

print(f"\n=== QUALITY AUDIT ON {len(unique_items)} UNIQUE QUESTIONS ===")
print(f"Empty stem: {len(empty_stem)}")
print(f"Missing Correct Answer: {len(no_answer)}")
for q in no_answer:
    print(f"  Row {q['row']} | {q['form']} Q{q['qnum']} | {q['stem'][:90]}")

print(f"\nCorrect Answer references Option F-J (beyond Excel's A-E columns): {len(beyond_e)}")
for q, letters in beyond_e:
    extra = [f"{l}:{t}" for l, t in letters if l > 'E']
    print(f"  Row {q['row']} | {q['form']} Q{q['qnum']} ({q['qtype']}) | Extra: {extra} | Stem: {q['stem'][:70]}")

print(f"\nHas 'Option 5' placeholder text: {len(opt5_placeholder)}")
for q in opt5_placeholder:
    print(f"  Row {q['row']} | {q['form']} Q{q['qnum']} | {q['stem'][:70]}")

print(f"\nMarked MCQ but has multiple correct answers: {len(type_mismatch)}")
for q, letters in type_mismatch:
    print(f"  Row {q['row']} | {q['form']} Q{q['qnum']} | {[l for l,_ in letters]} | {q['stem'][:70]}")

print(f"\nPercentage decimal options (0.25/0.5/0.75/1 -> 25%/50%/75%/100%): {len(pct_options)}")
for q in pct_options:
    print(f"  Row {q['row']} | {q['form']} Q{q['qnum']} | opts={q['opts']} | ans={q['ans']}")

print(f"\nUnique questions with rationale: {sum(1 for q in unique_items if q['rationale'])}")
print(f"Unique questions without rationale: {sum(1 for q in unique_items if not q['rationale'])}")

print("\n=== UNIQUE COUNTS BY FORM ===")
fc = Counter(q['form'] for q in unique_items)
for k, v in sorted(fc.items()):
    print(f"  {v:3d}  {k}")
