import os
import zipfile
import xml.etree.ElementTree as ET

CACHE = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_cache"
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'

def docx_lines(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    out = []
    for p in root.findall(f'.//{W}p'):
        buf = []
        for el in p.iter():
            if el.tag == f'{W}t' and el.text:
                buf.append(el.text)
            elif el.tag in (f'{W}br', f'{W}cr'):
                buf.append('\n')
            elif el.tag == f'{W}tab':
                buf.append(' ')
        full = ''.join(buf)
        for line in full.split('\n'):
            s = line.strip()
            if s:
                out.append(s)
    return out

for fn in ['immuno.docx', 'heme2.docx', 'heme4.docx', 'onc.docx', 'resp.docx']:
    lines = docx_lines(os.path.join(CACHE, fn))
    print(f"\n=== {fn} ({len(lines)} lines) ===")
    # Show transitions/headings/answer markers
    for i, l in enumerate(lines):
        if any(k in l.lower() for k in ['answer', 'mcq ', '###', 'case ', 'section', 'part ', 'copd', 'asthma', 'quiz', 'correct', 'explanations']):
            if i < 40 or i > len(lines) - 40 or '###' in l or 'part ' in l.lower() or 'copd' in l.lower() or 'answer key' in l.lower() or 'mcq ' in l.lower():
                print(f"  [{i:04d}] {l[:130]}")
