import re
import json
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter

WHEEL_PATH = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\wheel_original.html"
XLSX_PATH = r"C:\Users\hkhal\.gemini\antigravity\brain\6de3e4c8-d36b-4514-bb56-b28a048f58aa\.user_uploaded\media_1798375146636_a433fadb.xlsx"


def col_to_idx(col_str):
    idx = 0
    for ch in col_str:
        idx = idx * 26 + (ord(ch.upper()) - ord('A') + 1)
    return idx - 1


def read_xlsx_rows(path):
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(path) as z:
        # Shared strings
        sst = []
        if 'xl/sharedStrings.xml' in z.namelist():
            root = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall('m:si', ns):
                parts = []
                for t in si.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t'):
                    if t.text:
                        parts.append(t.text)
                sst.append(''.join(parts))

        # First worksheet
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


with open(WHEEL_PATH, encoding="utf-8") as f:
    html = f.read()

m = re.search(r"const UNITS = (\[.*?\]);\n", html)
units = json.loads(m.group(1))
print(f"=== WHEEL UNITS ({len(units)}) ===")
for i, u in enumerate(units, 1):
    print(f"{i:2d}. {u['id']} | {u['name']} ({u['short']}) | color={u['color']}")
    for c in u["classes"]:
        tag = " [CASE]" if c.get("isCase") else ""
        print(f"      - {c['id']}: {c['name']}{tag}")

rows = read_xlsx_rows(XLSX_PATH)
print(f"\n=== EXCEL ROWS: {len(rows)} ===")
print("Header (row 1):", rows[0][1])

shifted_rows = []
normal_rows = []
other_rows = []
forms = Counter()

for r_num, vals in rows[1:]:
    if all(str(v).strip() == "" for v in vals):
        continue
    a = str(vals[0]).strip()
    if a.isdigit() and len(a) == 4:
        shifted_rows.append(r_num)
        forms[str(vals[1]).strip()] += 1
    elif str(vals[2]).strip() in ("MCQ", "Checkbox"):
        normal_rows.append(r_num)
        forms[a] += 1
    else:
        other_rows.append((r_num, vals[:5]))

print(f"Normal-aligned rows: {len(normal_rows)}")
print(f"Shifted-by-1-col (Year in Col A) rows: {len(shifted_rows)} (range: {min(shifted_rows) if shifted_rows else None}-{max(shifted_rows) if shifted_rows else None})")
print(f"Other rows: {len(other_rows)}", other_rows[:5])

print(f"\n=== UNIQUE FORM NAMES ({len(forms)}) ===")
for name, cnt in sorted(forms.items()):
    print(f"  {cnt:4d}  {name}")
