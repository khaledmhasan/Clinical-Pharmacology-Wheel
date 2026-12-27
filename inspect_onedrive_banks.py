import zipfile
import xml.etree.ElementTree as ET
import os

ROOT = r"C:\Users\hkhal\OneDrive - University of Maryland Eastern Shore\PA Pharmacology 2020 OneDrive"

FILES = [
    # Missing 5 + Respiratory
    ("immuno", r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2025\Multiple-choice questions of immunopharmacology .docx"),
    ("derm",   r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2025\Dermatology Case study with MCQs and Answers.docx"),
    ("eent1",  r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\EENT\EENT_MCQ_Bank-Answers.docx"),
    ("eent2",  r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\EENT\Glaucoma_PreClass_Readiness_Quiz.docx"),
    ("resp",   r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\Respiratory Asthma & COPD 2026\Board Style Clinical Case Studies Questions.docx"),
    ("heme1",  r"PHAS 626 PA-Spring\PHAS 626 Spring 2027\Claude\Anemia_20_MCQs_Answers_Rationales.docx"),
    ("heme2",  r"PHAS 626 PA-Spring\PHAS 626 Spring 2023\Questions\Antiplatelets anticoagulants Thrombolytics Qs .docx"),
    ("heme3",  r"PHAS 626 PA-Spring\PHAS 626 Spring 2023\Questions\Anemia Qs.docx"),
    ("onc",    r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\ANTICANCER DRUGS Exam style MCQs.docx"),
    # 8 CNS topic banks
    ("cns_chal", r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2026\CNS\CNS Therapeutics Challenge MCQs.docx"),
    ("cns_alz",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Alzheimer’s disease Questions.docx"),
    ("cns_park", r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Parkinson’s Disease Questions.docx"),
    ("cns_mig",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Migraine Questions 2025.docx"),
    ("cns_epi",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\MCQ questions and answers Epilepsy.docx"),
    ("cns_dep",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Case studies with MCQs Antidepressants.docx"),
    ("cns_psy",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Antipsychotic Agents Study Questions.docx"),
    ("cns_anes", r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Anesthetics Questions.docx"),
    # Option 2 Bonus 2026 banks
    ("endo100",  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2026\Endocrine\Endocrine_100_Board_MCQs_5Options_Hasan_2026_v2.docx"),
    ("ans40",    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\ANS_40_MCQ_Bank_Hasan.docx"),
    ("ra_oa",    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\Osteoarthritis & Rheumatoid Arthritis\Interactive MCQs (10 for Rheumatoid Arthritis and 10 for Osteoarthritis).docx"),
    ("arrh25",   r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\Cardiology\Cardio Claude PPT\Cardiac_Arrhythmias_Quiz25.docx"),
]

def read_docx_paras(path):
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    paras = []
    for p in root.findall('.//w:p', ns):
        txt = ''.join(t.text or '' for t in p.findall('.//w:t', ns)).strip()
        if txt:
            paras.append(txt)
    return paras

out_lines = []
for key, rel in FILES:
    full = os.path.join(ROOT, rel)
    if not os.path.exists(full):
        out_lines.append(f"=== {key} | MISSING: {full} ===")
        continue
    try:
        paras = read_docx_paras(full)
        out_lines.append(f"\n==================== {key} ({len(paras)} paras) | {os.path.basename(full)} ====================")
        out_lines.append("--- FIRST 22 PARAS ---")
        for i, p in enumerate(paras[:22]):
            out_lines.append(f"  [{i:03d}] {p[:180]}")
        out_lines.append("--- LAST 12 PARAS ---")
        start = max(22, len(paras) - 12)
        for i in range(start, len(paras)):
            out_lines.append(f"  [{i:03d}] {paras[i][:180]}")
    except Exception as e:
        out_lines.append(f"=== {key} | ERROR: {e} ===")

out_path = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_banks_preview.txt"
with open(out_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(out_lines))
print(f"Wrote preview ({len(out_lines)} lines) to {out_path}")
for key, rel in FILES:
    full = os.path.join(ROOT, rel)
    exists = os.path.exists(full)
    if exists:
        paras = read_docx_paras(full)
        print(f"  {key:10s} | {len(paras):4d} paras | {os.path.basename(full)}")
    else:
        print(f"  {key:10s} | MISSING | {rel}")
