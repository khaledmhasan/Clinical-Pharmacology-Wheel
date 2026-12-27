import zipfile
import xml.etree.ElementTree as ET
import re

PPTX_PATH = r"c:\Users\hkhal\OneDrive - University of Maryland Eastern Shore\PA Pharmacology 2020 OneDrive\PHAS 620\Antiviral Drugs\Antiviral Drugs.2025.Dr.Hasan.V6.pptx"

with zipfile.ZipFile(PPTX_PATH) as z:
    slide_names = sorted(
        [n for n in z.namelist() if re.match(r'^ppt/slides/slide\d+\.xml$', n)],
        key=lambda x: int(re.search(r'(\d+)', x).group(1))
    )
    print(f"Total slides: {len(slide_names)}")
    for sname in slide_names:
        num = int(re.search(r'(\d+)', sname).group(1))
        root = ET.fromstring(z.read(sname))
        texts = [t.text.strip() for t in root.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}t') if t.text and t.text.strip()]
        if texts:
            print(f"\n--- SLIDE {num} ---")
            print(" | ".join(texts[:30]))
