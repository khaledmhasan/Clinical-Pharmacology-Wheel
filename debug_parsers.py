import re, json
from parse_onedrive_banks import read_docx_lines

print("=== cns_dep.docx headings ===")
for i, l in enumerate(read_docx_lines('cns_dep.docx')):
    if re.search(r'case|scenario|question|answer', l, re.I) and len(l) < 100:
        print(f"  [{i:03d}] {l}")

print("\n=== onc.docx missed MCQs (lines 145-320) ===")
onc = read_docx_lines('onc.docx')
for i in range(145, min(320, len(onc))):
    if re.match(r'^(?:MCQ|###|##|\*\*\d+\.|\d+\.|Part|Correct Answer)', onc[i], re.I):
        print(f"  [{i:03d}] {onc[i][:115]}")

print("\n=== cns_park.docx around empty stem ===")
pk = read_docx_lines('cns_park.docx')
for i, l in enumerate(pk):
    if re.match(r'^Question\s+\d+', l, re.I):
        nxt = pk[i+1][:90] if i+1 < len(pk) else ''
        nxt2 = pk[i+2][:90] if i+2 < len(pk) else ''
        if nxt == 'A' or 'refer to' in nxt.lower() or len(nxt) < 25:
            print(f"  [{i:03d}] {l} | +1: {nxt} | +2: {nxt2}")

print("\n=== cns_mig.docx Question headers that failed ===")
mg = read_docx_lines('cns_mig.docx')
for i, l in enumerate(mg):
    if re.match(r'^Question\s+\d+', l, re.I):
        # check next 10 lines for 'The correct answer is'
        block = mg[i:i+20]
        has_ans = any('the correct answer is' in x.lower() for x in block)
        if not has_ans:
            print(f"  [{i:03d}] {l} | +1: {mg[i+1][:80] if i+1<len(mg) else ''}")

print("\n=== ra_oa.docx Case lines ===")
ra = read_docx_lines('ra_oa.docx')
cases = [(i, l[:95]) for i, l in enumerate(ra) if re.match(r'^Case:', l, re.I)]
print(f"Total 'Case:' lines: {len(cases)}")
for i, l in cases[:5]: print(f"  [{i:03d}] {l}")
for i, l in cases[18:24]: print(f"  [{i:03d}] {l}")
