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
                elif t == 'b':
                    v_el = c_el.find('m:v', ns)
                    if v_el is not None and v_el.text is not None:
                        val = 'True' if v_el.text == '1' else 'False'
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

def norm(s):
    s = str(s or '').lower().strip()
    s = re.sub(r'\(select all that apply\)|\(sata\)|\bsata\b', '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    return s

def parse_row(r_num, vals):
    a = str(vals[0]).strip()
    if re.match(r'^20\d{2}(\.0)?$', a):
        form, qnum, qtype, stem = str(vals[1]).strip(), str(vals[2]).strip().replace('.0',''), str(vals[3]).strip(), str(vals[4]).strip()
        opts = [str(vals[i]).strip() for i in range(5, 10)]
        ans, rat = str(vals[10]).strip(), str(vals[11]).strip()
    else:
        form, qnum, qtype, stem = a, str(vals[1]).strip().replace('.0',''), str(vals[2]).strip(), str(vals[3]).strip()
        opts = [str(vals[i]).strip() for i in range(4, 9)]
        ans, rat = str(vals[9]).strip(), str(vals[10]).strip()
    return {'row': r_num, 'form': form, 'qnum': qnum, 'qtype': qtype, 'stem': stem, 'opts': opts, 'ans': ans, 'rationale': rat}

rows = read_xlsx_rows(XLSX_PATH)
parsed = [parse_row(r, v) for r, v in rows[1:] if any(str(x).strip() for x in v)]

# Check near-duplicates with norm()
by_norm = defaultdict(list)
for p in parsed:
    by_norm[norm(p['stem'])].append(p)

print(f"Unique after normalized stem dedup (ignoring punctuation & SATA tag): {len(by_norm)}")
# Show groups where multiple DIFFERENT raw stems collapsed into one norm
for k, grp in by_norm.items():
    raw_stems = set(p['stem'].strip() for p in grp)
    if len(raw_stems) > 1:
        print("  COLLAPSED NEAR-DUP:")
        for p in grp[:4]:
            print(f"    Row {p['row']} ({p['form']} Q{p['qnum']}): {p['stem'][:95]}")

import difflib
items = [grp[0] for grp in by_norm.values()]
stems = [norm(x['stem']) for x in items]
print("\n=== HIGH SIMILARITY PAIRS (>=0.88) ===")
for i in range(len(items)):
    for j in range(i + 1, len(items)):
        if abs(len(stems[i]) - len(stems[j])) <= 20:
            r = difflib.SequenceMatcher(None, stems[i], stems[j]).ratio()
            if r >= 0.88:
                print(f"{r:.2f} | R{items[i]['row']} ({items[i]['form']} Q{items[i]['qnum']}) vs R{items[j]['row']} ({items[j]['form']} Q{items[j]['qnum']})")
                print("   1:", items[i]['stem'][:110].replace('\n', ' '))
                print("   2:", items[j]['stem'][:110].replace('\n', ' '))

