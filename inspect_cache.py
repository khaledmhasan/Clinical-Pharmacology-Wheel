import os
import zipfile
import xml.etree.ElementTree as ET

CACHE = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_cache"
OUT = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_banks_preview.txt"

def read_docx_info(path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    paras = []
    for p in root.findall('.//w:p', ns):
        txt = ''.join(t.text or '' for t in p.findall('.//w:t', ns)).strip()
        if not txt:
            continue
        # Detect bold or colored runs or numbering
        numPr = p.find('.//w:numPr', ns)
        is_num = numPr is not None
        runs = p.findall('.//w:r', ns)
        bold_chars = 0
        total_chars = 0
        colors = set()
        for r in runs:
            rt = ''.join(t.text or '' for t in r.findall('.//w:t', ns))
            total_chars += len(rt)
            rPr = r.find('w:rPr', ns)
            if rPr is not None:
                b = rPr.find('w:b', ns)
                if b is not None and b.attrib.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '1') not in ('0', 'false'):
                    bold_chars += len(rt)
                col = rPr.find('w:color', ns)
                if col is not None:
                    cv = col.attrib.get('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '')
                    if cv and cv.lower() not in ('auto', '000000'):
                        colors.add(cv)
        tag = ''
        if is_num: tag += 'N'
        if total_chars > 0 and bold_chars >= total_chars * 0.8: tag += 'B'
        if colors: tag += 'C(' + ','.join(sorted(colors)) + ')'
        paras.append((tag, txt))
    return paras

lines = []
for fn in sorted(os.listdir(CACHE)):
    if not fn.endswith('.docx'): continue
    p = os.path.join(CACHE, fn)
    paras = read_docx_info(p)
    lines.append(f"\n==================== {fn} ({len(paras)} paras) ====================")
    for i, (tag, txt) in enumerate(paras[:28]):
        lines.append(f"  [{i:03d}][{tag:10s}] {txt[:175]}")
    if len(paras) > 28:
        lines.append("  --- LAST 12 PARAS ---")
        for i in range(max(28, len(paras)-12), len(paras)):
            tag, txt = paras[i]
            lines.append(f"  [{i:03d}][{tag:10s}] {txt[:175]}")
    print(f"  {fn:16s} | {len(paras):4d} paras")

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print(f"Wrote {len(lines)} lines to {OUT}")
