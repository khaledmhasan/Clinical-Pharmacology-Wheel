import os
import shutil

ROOT = r"C:\Users\hkhal\OneDrive - University of Maryland Eastern Shore\PA Pharmacology 2020 OneDrive"
DEST = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_cache"
os.makedirs(DEST, exist_ok=True)

FILES = {
    "immuno.docx":   r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2025\Multiple-choice questions of immunopharmacology .docx",
    "derm.docx":     r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2025\Dermatology Case study with MCQs and Answers.docx",
    "eent1.docx":    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\EENT\EENT_MCQ_Bank-Answers.docx",
    "eent2.docx":    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\EENT\Glaucoma_PreClass_Readiness_Quiz.docx",
    "resp.docx":     r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\Respiratory Asthma & COPD 2026\Board Style Clinical Case Studies Questions.docx",
    "heme1.docx":    r"PHAS 626 PA-Spring\PHAS 626 Spring 2027\Claude\Anemia_20_MCQs_Answers_Rationales.docx",
    "heme2.docx":    r"PHAS 626 PA-Spring\PHAS 626 Spring 2023\Questions\Antiplatelets anticoagulants Thrombolytics Qs .docx",
    "heme3.docx":    r"PHAS 626 PA-Spring\PHAS 626 Spring 2023\Questions\Anemia Qs.docx",
    "heme4.docx":    r"PHAS 626 PA-Spring\PHAS 626 Spring 2022\Exam & Quizzes 2022\Assessment Questions for Blood Disorders and Chemotherapy Drugs 2022ans 2.docx",
    "onc.docx":      r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\ANTICANCER DRUGS Exam style MCQs.docx",
    "cns_chal.docx": r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2026\CNS\CNS Therapeutics Challenge MCQs.docx",
    "cns_alz.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Alzheimer’s disease Questions.docx",
    "cns_park.docx": r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Parkinson’s Disease Questions.docx",
    "cns_mig.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Migraine Questions 2025.docx",
    "cns_epi.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\MCQ questions and answers Epilepsy.docx",
    "cns_dep.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Case studies with MCQs Antidepressants.docx",
    "cns_psy.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Antipsychotic Agents Study Questions.docx",
    "cns_anes.docx": r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2025\CNS Lectures\Anesthetics Questions.docx",
    "endo100.docx":  r"PHAS 627 PA-Summer\Lectures PHAS 627-AY2026\Endocrine\Endocrine_100_Board_MCQs_5Options_Hasan_2026_v2.docx",
    "ans40.docx":    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\ANS_40_MCQ_Bank_Hasan.docx",
    "ra_oa.docx":    r"PHAS 625 PA - Fall\PHAS 625 PA-AY 2026\Osteoarthritis & Rheumatoid Arthritis\Interactive MCQs (10 for Rheumatoid Arthritis and 10 for Osteoarthritis).docx",
    "arrh25.docx":   r"PHAS 626 PA-Spring\PHAS 626 Spring 2026\Cardiology\Cardio Claude PPT\Cardiac_Arrhythmias_Quiz25.docx",
}

copied = 0
for dst_name, rel in FILES.items():
    src = os.path.join(ROOT, rel)
    dst = os.path.join(DEST, dst_name)
    if os.path.exists(src):
        shutil.copy2(src, dst)
        copied += 1
        print(f"OK  {dst_name:15s} ({os.path.getsize(dst):7d} bytes)")
    else:
        print(f"MISS {dst_name:15s} -> {src}")
print(f"Staged {copied}/{len(FILES)} read-only copies into {DEST}")
