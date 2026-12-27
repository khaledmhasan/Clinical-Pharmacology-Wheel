import os
import re
import json
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter

CACHE = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_cache"
OUT_JSON = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\onedrive_extra_questions.json"
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def read_docx_lines(filename):
    path = os.path.join(CACHE, filename)
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('word/document.xml'))
    lines = []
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
            s = re.sub(r'\s+', ' ', line).strip()
            if s:
                lines.append(s)
    return lines


def clean_md(s):
    s = re.sub(r'\*\*(.*?)\*\*', r'\1', s)
    s = re.sub(r'\[cite:[^\]]*\]', '', s)
    # Remove NotebookLM-style repeated digit citations stuck to words (e.g. pathogens11111111, antibodies333333333)
    s = re.sub(r'(?<=[a-zA-Z\)\]])(\d)\1{2,}', '', s)
    # Remove single stray footnote digits stuck after word+period or word at sentence end in NotebookLM exports
    s = re.sub(r'(?<=[a-zA-Z\)])(\d{1,2})(?=\.)', lambda m: m.group(1) if int(m.group(1)) <= 4 and re.search(r'(?:type|class|phase|step|stage|cox|il|cd|b|t|h|a|d|m|ht|g|p|factor|in|grade)\s*$', s[:m.start()].lower()) else '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def strip_opt_prefix(s):
    s = clean_md(s)
    s = re.sub(r'^[✓✅\*]+\s*', '', s)
    s = re.sub(r'^(?:\([A-Ea-e]\)|[A-Ea-e][\.\)])\s*', '', s)
    return s.strip()


def make_q(system_id, topic, cls_id, stem, options, correct_idx, rationale, source_form, cohort="2026", row=0):
    return {
        "systemId": system_id,
        "topic": topic,
        "wheelClassId": cls_id,
        "type": "mcq",
        "stem": clean_md(stem),
        "options": [strip_opt_prefix(o) for o in options],
        "correct": [correct_idx],
        "rationale": clean_md(rationale),
        "sourceForm": source_form,
        "cohort": cohort,
        "sourceRow": row,
        "recoveredOptions": False,
        "reviewFlag": ""
    }


# ---------- CLASSIFIERS FOR WHEEL CLASS IDs ----------
def cls_immuno(text):
    t = text.lower()
    if any(k in t for k in ['tacrolimus', 'cyclosporine', 'sirolimus', 'everolimus', 'calcineurin', 'mtor', 'nfat', 'fkbp', 'cyclophilin']):
        return ('Immunosuppressants (Calcineurin & mTOR)', 'calcineurin_mtor')
    if any(k in t for k in ['azathioprine', 'mycophenolate', 'methotrexate', 'leflunomide', 'cyclophosphamide', 'antimetabolite']):
        return ('Antiproliferative Immunosuppressants', 'antiprolif')
    if any(k in t for k in ['basiliximab', 'rituximab', 'infliximab', 'adalimumab', 'belatacept', 'abatacept', 'monoclonal', 'mab', 'co-stimulation', 'antibody']):
        return ('Monoclonal Antibodies & Biologics', 'immuno_mabs')
    if any(k in t for k in ['filgrastim', 'sargramostim', 'interferon', 'aldesleukin', 'il-2', 'ivig', 'immunostimulant', 'g-csf', 'gm-csf']):
        return ('Cytokines, IVIG & Immunostimulants', 'immunostim')
    return ('Immunopharmacology & Hypersensitivity', 'immuno_mabs')


def cls_derm(text):
    t = text.lower()
    if any(k in t for k in ['acne', 'isotretinoin', 'tretinoin', 'retinoid', 'benzoyl', 'comedon', 'rosacea']):
        return ('Acne & Rosacea', 'acne_rosacea')
    if any(k in t for k in ['eczema', 'atopic dermatitis', 'psoriasis', 'pimecrolimus', 'tacrolimus', 'dupilumab', 'calcipotriene', 'coal tar', 'corticosteroid']):
        return ('Eczema & Psoriasis', 'eczema_psoriasis')
    if any(k in t for k in ['fungal', 'tinea', 'scabies', 'permethrin', 'impetigo', 'mupirocin']):
        return ('Cutaneous Infections & Infestations', 'derm_infect')
    return ('Dermatologic Pharmacology', 'derm_other')


def cls_eent(text):
    t = text.lower()
    if any(k in t for k in ['glaucoma', 'intraocular', 'aqueous', 'latanoprost', 'timolol', 'brimonidine', 'dorzolamide', 'acetazolamide', 'netarsudil', 'pilocarpine', 'trabecular', 'ciliary']):
        return ('Ophthalmology — Glaucoma', 'glaucoma')
    if any(k in t for k in ['conjunctiv', 'keratit', 'dry eye', 'cyclosporine ophthalmic', 'macular', 'vegf', 'ranibizumab', 'aflibercept', 'eye', 'ocular', 'ophthalmic', 'cornea', 'pupil']):
        return ('Ophthalmology — Ocular Therapeutics', 'ocular_inf_all')
    return ('ENT — Rhinitis, Sinusitis & Otology', 'ent_agents')


def cls_resp(text):
    t = text.lower()
    if any(k in t for k in ['roflumilast', 'montelukast', 'zileuton', 'dupilumab', 'omalizumab', 'mepolizumab', 'benralizumab', 'tezepelumab', 'biologic', 'feno', 'eosinophil', 'leukotriene', 'theophylline', 'pde']):
        return ('Asthma & COPD — Biologics, LTRAs & PDE4i', 'novel_resp')
    if any(k in t for k in ['fluticasone', 'budesonide', 'beclomethasone', 'ics', 'inhaled corticosteroid', 'prednisone', 'systemic corticosteroid', 'thrush', 'wisdom']):
        return ('Asthma & COPD — Inhaled & Systemic Steroids', 'steroids_resp')
    if any(k in t for k in ['albuterol', 'ipratropium', 'saba', 'sama', 'short-acting', 'rescue']):
        return ('Asthma & COPD — Short-Acting Bronchodilators', 'sab')
    return ('Asthma & COPD — Long-Acting Bronchodilators & GOLD/GINA', 'lab')


def cls_heme(text):
    t = text.lower()
    if any(k in t for k in ['iron', 'ferritin', 'ferrous', 'b12', 'folate', 'folic', 'epo', 'erythropoietin', 'anemia', 'sickle', 'hydroxyurea', 'hepcidin', 'deferoxamine', 'filgrastim', 'transfusion', 'megaloblastic', 'microcytic', 'macrocytic']):
        return ('Anemias & Hematopoietic Growth Factors', 'anemia')
    if any(k in t for k in ['aspirin', 'clopidogrel', 'prasugrel', 'ticagrelor', 'ticlopidine', 'abciximab', 'eptifibatide', 'antiplatelet', 'p2y12', 'gpiib', 'hemophilia']):
        return ('Antiplatelets & Hemostasis', 'antiplt')
    return ('Anticoagulants, Thrombolytics & Reversal', 'anticoag')


def cls_onc(text):
    t = text.lower()
    if any(k in t for k in ['cyclophosphamide', 'ifosfamide', 'cisplatin', 'carboplatin', 'oxaliplatin', 'busulfan', 'carmustine', 'temozolomide', 'alkylat', 'platinum', 'acrolein', 'mesna']):
        return ('Oncology — Alkylating & Platinum Agents', 'alkyl_plat')
    if any(k in t for k in ['methotrexate', 'leucovorin', '5-fu', 'fluorouracil', 'capecitabine', 'mercaptopurine', '6-mp', 'cytarabine', 'gemcitabine', 'pemetrexed', 'hydroxyurea', 'antimetabolite']):
        return ('Oncology — Antimetabolites', 'antimetab')
    if any(k in t for k in ['doxorubicin', 'daunorubicin', 'bleomycin', 'vincristine', 'vinblastine', 'paclitaxel', 'docetaxel', 'etoposide', 'irinotecan', 'topotecan', 'anthracycline', 'taxane', 'vinca', 'topoisomerase', 'dexrazoxane']):
        return ('Oncology — Anthracyclines, Mitotics & Topo Inhibitors', 'anthra_mitotic')
    return ('Oncology — Targeted, mAbs, Hormonal & Supportive', 'targeted_horm')


def cls_ans(text):
    t = text.lower()
    if any(k in t for k in ['atropine', 'scopolamine', 'ipratropium', 'tiotropium', 'oxybutynin', 'benztropine', 'succinylcholine', 'rocuronium', 'vecuronium', 'atracurium', 'botulinum', 'anticholinergic', 'muscarinic antagonist']):
        return ('Anticholinergics & NMBs', 'antichol')
    if any(k in t for k in ['prazosin', 'doxazosin', 'terazosin', 'tamsulosin', 'phenoxybenzamine', 'phentolamine', 'propranolol', 'atenolol', 'metoprolol', 'carvedilol', 'labetalol', 'esmolol', 'beta-blocker', 'alpha-blocker', 'α1', 'α-blocker', 'pheochromocytoma']):
        return ('Adrenergic Antagonists', 'adr_ant')
    if any(k in t for k in ['epinephrine', 'norepinephrine', 'phenylephrine', 'dopamine', 'dobutamine', 'isoproterenol', 'albuterol', 'clonidine', 'methyldopa', 'α2', 'sympathomimetic', 'adrenergic agonist']):
        return ('Adrenergic Agonists & Sympathetic', 'adr_ag')
    return ('Cholinergic Agonists & AChEIs', 'chol_ag')


def cls_endo(section_name, text):
    s = (section_name + ' ' + text).lower()
    if 'thyroid' in section_name.lower() or any(k in s for k in ['levothyroxine', 'methimazole', 'propylthiouracil', 'ptu', 'thyroid', 'parathyroid', 'calcitonin', 'cinacalcet']):
        return ('Thyroid & Parathyroid Pharmacology', 'thyroid_para')
    if 'pituitary' in section_name.lower() or 'adrenal' in section_name.lower() or 'steroidogenesis' in section_name.lower():
        return ('Pituitary, Hypothalamic & Adrenal Pharmacology', 'pituitary_adrenal')
    if 'female' in section_name.lower() or 'contracep' in section_name.lower() or 'menopaus' in section_name.lower():
        return ('Female Reproductive & Menopause', 'repro_female')
    if 'male' in section_name.lower() or 'androgen' in section_name.lower() or 'testosterone' in s or 'sildenafil' in s or 'finasteride' in s:
        return ('Male Reproductive, BPH & ED', 'repro_male')
    if any(k in s for k in ['insulin', 'glargine', 'lispro', 'aspart', 'degludec', 'nph', 'glucagon', 'dka']):
        return ('Diabetes — Insulins & Hypoglycemia', 'insulins')
    return ('Diabetes & Obesity — Oral, GLP-1 & SGLT2i', 'dm_noninsulin')


# ==================== INDIVIDUAL FORMAT PARSERS ====================

def parse_immuno():
    lines = read_docx_lines('immuno.docx')
    qs = []
    i = 0
    seen_q = set()
    while i < len(lines):
        m = re.match(r'^(\d+)\.\s+(.*)$', lines[i])
        if m:
            qnum = int(m.group(1))
            if qnum in seen_q:
                break  # Second copy is unkeyed student copy
            stem = m.group(2)
            i += 1
            opts = []
            while i < len(lines) and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rationale = ''
            if i < len(lines) and re.match(r'^Answer:\s*([A-E])\b', lines[i], re.I):
                ans_ltr = re.match(r'^Answer:\s*([A-E])\b', lines[i], re.I).group(1).upper()
                ans_idx = ord(ans_ltr) - ord('A')
                ans_line = lines[i]
                i += 1
                rat_parts = [ans_line]
                while i < len(lines) and not re.match(r'^\d+\.\s+', lines[i]):
                    rat_parts.append(lines[i])
                    i += 1
                rationale = ' '.join(rat_parts)
            if ans_idx is not None and 0 <= ans_idx < len(opts):
                seen_q.add(qnum)
                topic, cls_id = cls_immuno(stem + ' ' + ' '.join(opts))
                qs.append(make_q('immuno', topic, cls_id, stem, opts, ans_idx, rationale,
                                 'Dr. Hasan — Immunopharmacology MCQs (2025)', '2025', qnum))
        else:
            i += 1
    return qs


def parse_derm():
    lines = read_docx_lines('derm.docx')
    qs = []
    i = 0
    qnum = 0
    while i < len(lines):
        if re.match(r'^Case\s+\d+:', lines[i], re.I):
            qnum += 1
            case_hdr = lines[i]
            i += 1
            stem_parts = []
            while i < len(lines) and not re.match(r'^[A-E]\.\s+', lines[i]):
                stem_parts.append(lines[i])
                i += 1
            opts = []
            while i < len(lines) and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < len(lines) and not re.match(r'^Case\s+\d+:', lines[i], re.I) and not lines[i] in ('Acne Vulgaris', 'Atopic Dermatitis', 'Psoriasis'):
                m_ans = re.search(r'correct answer is\s+([A-E])\b', lines[i], re.I)
                if m_ans and ans_idx is None:
                    ans_idx = ord(m_ans.group(1).upper()) - ord('A')
                if not re.match(r'^Answer\s*&\s*Rationale:?$', lines[i], re.I):
                    rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                topic, cls_id = cls_derm(case_hdr + ' ' + stem + ' ' + ' '.join(opts))
                qs.append(make_q('derm', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — Dermatology Clinical Cases & MCQs (2025)', '2025', qnum))
        else:
            i += 1
    return qs


def parse_eent1():
    lines = read_docx_lines('eent1.docx')
    qs = []
    i = 0
    while i < len(lines):
        m = re.match(r'^Question\s+(\d+)\b', lines[i], re.I)
        if m:
            qnum = int(m.group(1))
            hdr = lines[i]
            i += 1
            stem_parts = []
            while i < len(lines) and not re.match(r'^[A-E]\.\s*', lines[i]):
                stem_parts.append(lines[i])
                i += 1
            opts = []
            while i < len(lines) and re.match(r'^[A-E]\.\s*', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < len(lines) and not re.match(r'^(?:Question\s+\d+|Section\s+[IVX]+|References)', lines[i], re.I):
                m_ans = re.match(r'^Answer:\s*([A-E])\b', lines[i], re.I)
                if m_ans and ans_idx is None:
                    ans_idx = ord(m_ans.group(1).upper()) - ord('A')
                rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                topic, cls_id = cls_eent(hdr + ' ' + stem + ' ' + ' '.join(opts))
                qs.append(make_q('eent', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — EENT Clinical Therapeutics MCQ Bank (2026)', '2026', qnum))
        else:
            i += 1
    return qs


def parse_eent2():
    lines = read_docx_lines('eent2.docx')
    key_map = {}
    for l in lines:
        if 'answer key at a glance' in l.lower():
            for m in re.finditer(r'(\d+)\s*-\s*([A-E])', l):
                key_map[int(m.group(1))] = ord(m.group(2).upper()) - ord('A')
    qs = []
    i = 0
    while i < len(lines):
        m = re.match(r'^(\d+)\.\s+(.*)$', lines[i])
        if m and int(m.group(1)) in key_map and len(qs) < len(key_map):
            qnum = int(m.group(1))
            stem = m.group(2)
            i += 1
            opts = []
            while i < len(lines) and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = key_map[qnum]
            if 0 <= ans_idx < len(opts):
                qs.append(make_q('eent', 'Ophthalmology — Glaucoma', 'glaucoma', stem, opts, ans_idx,
                                 f"Correct Answer: {chr(65+ans_idx)}. {strip_opt_prefix(opts[ans_idx])}",
                                 'Dr. Hasan — Glaucoma Pre-Class Readiness Quiz (2026)', '2026', qnum))
        else:
            i += 1
    return qs


def parse_resp():
    lines = read_docx_lines('resp.docx')
    qs = []
    i = 0
    n = len(lines)
    qcount = 0
    while i < n:
        if re.match(r'^Case\s+\d+\b', lines[i], re.I) or re.match(r'^Vignette:', lines[i], re.I):
            qcount += 1
            if re.match(r'^Case\s+\d+\b', lines[i], re.I):
                i += 1
            stem_parts = []
            while i < n and not re.match(r'^[A-E][\.\)]\s*', lines[i]):
                if re.match(r'^Case\s+\d+\b', lines[i], re.I):
                    break
                s = re.sub(r'^(?:Vignette|Question):\s*', '', lines[i], flags=re.I)
                stem_parts.append(s)
                i += 1
            opts = []
            while i < n and re.match(r'^[A-E][\.\)]\s*', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^(?:Case\s+\d+\b|Vignette:|✅\s*(?:ASTHMA|COPD))', lines[i], re.I):
                m_ans = re.match(r'^(?:✅\s*)?(?:Answer(?:\s*&\s*Explanation)?|Correct Answer)\s*:\s*([A-E])\b', lines[i], re.I)
                if m_ans and ans_idx is None:
                    ans_idx = ord(m_ans.group(1).upper()) - ord('A')
                rat_parts.append(lines[i].lstrip('✅ ').strip())
                i += 1
            if ans_idx is not None and len(opts) >= 3 and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                topic, cls_id = cls_resp(stem + ' ' + ' '.join(opts) + ' ' + ' '.join(rat_parts))
                qs.append(make_q('resp', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — Asthma & COPD Board-Style Cases (GINA 2025 / GOLD 2026)', '2026', qcount))
        else:
            i += 1
    return qs


def parse_heme1():
    lines = read_docx_lines('heme1.docx')
    # Part 1 questions (1..20), Part 2 answers (1. Answer: C. ... Rationale: ...)
    part2_idx = next((idx for idx, l in enumerate(lines) if re.match(r'^Part\s*2\b', l, re.I)), len(lines))
    q_map = {}
    i = 0
    while i < part2_idx:
        m = re.match(r'^(\d+)\.\s+(.*)$', lines[i])
        if m:
            qnum = int(m.group(1))
            stem = m.group(2)
            i += 1
            while i < part2_idx and not re.match(r'^[A-E]\.\s+', lines[i]) and not re.match(r'^\d+\.\s+', lines[i]):
                stem += ' ' + lines[i]
                i += 1
            opts = []
            while i < part2_idx and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            if len(opts) >= 4:
                q_map[qnum] = (stem, opts)
        else:
            i += 1

    a_map = {}
    i = part2_idx
    while i < len(lines):
        if re.match(r'^Key References', lines[i], re.I):
            break
        m = re.match(r'^(\d+)\.\s*Answer:\s*([A-E])\b(.*)$', lines[i], re.I)
        if m:
            qnum = int(m.group(1))
            ans_idx = ord(m.group(2).upper()) - ord('A')
            rat_parts = [f"Correct Answer: {m.group(2).upper()}{m.group(3)}"]
            i += 1
            while i < len(lines) and not re.match(r'^\d+\.\s*Answer:', lines[i], re.I) and not re.match(r'^Key References', lines[i], re.I):
                if not lines[i].startswith('Topic:'):
                    rat_parts.append(lines[i])
                i += 1
            a_map[qnum] = (ans_idx, '\n'.join(rat_parts))
        else:
            i += 1

    qs = []
    for qnum in sorted(q_map.keys()):
        if qnum in a_map:
            stem, opts = q_map[qnum]
            ans_idx, rat = a_map[qnum]
            if 0 <= ans_idx < len(opts):
                qs.append(make_q('heme', 'Anemias & Hematopoietic Growth Factors', 'anemia', stem, opts, ans_idx, rat,
                                 'Dr. Hasan — Anemia Clinical Pharmacology 20 MCQs (2026)', '2026', qnum))
    return qs


def parse_heme2():
    lines = read_docx_lines('heme2.docx')
    # Only extract items that explicitly have "The answer is X:" right after options (A)-(E)
    qs = []
    i = 0
    n = len(lines)
    qnum = 0
    while i < n:
        # Look for "(A) " option block
        if re.match(r'^\(A\)\s+', lines[i]):
            # Walk back to collect stem
            j = i - 1
            stem_rev = []
            while j >= 0 and not re.match(r'^The answer is\b', lines[j], re.I) and not re.match(r'^\([A-E]\)\s+', lines[j]) and lines[j] not in ('Antiplatelets', 'Anticoagulants', 'Thrombolytics', 'Antiplatelets anticoagulants Thrombolytics Qs', 'Used in points solutions'):
                # Stop if previous line looks like end of prior rationale
                if re.search(r'\([A-E]\)\s+[A-Z]', lines[j]):
                    break
                stem_rev.append(lines[j])
                j -= 1
            stem = ' '.join(reversed(stem_rev)).strip()
            opts = []
            k = i
            while k < n and re.match(r'^\([A-E]\)\s+', lines[k]):
                opts.append(lines[k])
                k += 1
            if k < n and re.match(r'^The answer is\s+([A-E])\b', lines[k], re.I):
                ans_ltr = re.match(r'^The answer is\s+([A-E])\b', lines[k], re.I).group(1).upper()
                ans_idx = ord(ans_ltr) - ord('A')
                rat_parts = []
                while k < n:
                    # Stop before next question vignette
                    if rat_parts and re.match(r'^(?:A|An|The)\s+\d+-year-old\b', lines[k]):
                        break
                    if re.match(r'^\(A\)\s+', lines[k]):
                        break
                    rat_parts.append(lines[k])
                    k += 1
                if stem and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                    qnum += 1
                    topic, cls_id = cls_heme(stem + ' ' + ' '.join(opts))
                    qs.append(make_q('heme', topic, cls_id, stem, opts, ans_idx, ' '.join(rat_parts),
                                     'Dr. Hasan — Antiplatelets, Anticoagulants & Thrombolytics Qs', '2023', qnum))
                i = k
                continue
        i += 1
    return qs


def parse_heme4():
    # Asterisk-keyed questions (*Option) separated by "Course PHAS 626 Learning objective..."
    lines = read_docx_lines('heme4.docx')
    qs = []
    # Split into blocks bounded by "Course PHAS 626"
    block = []
    qnum = 0
    for l in lines:
        if re.match(r'^Course\s+PHAS\s+626', l, re.I):
            # Last 4-5 lines of block are options, one starting with *
            if len(block) >= 5:
                # Find first option index: count backwards from end for options (usually 4)
                star_idxs = [idx for idx, x in enumerate(block) if x.startswith('*')]
                if len(star_idxs) == 1:
                    # Assume last 4 items are options unless 5
                    opt_count = 4
                    if star_idxs[0] < len(block) - 4:
                        opt_count = len(block) - star_idxs[0]
                    opts_raw = block[-opt_count:]
                    stem = ' '.join(block[:-opt_count]).strip()
                    ans_idx = next(idx for idx, x in enumerate(opts_raw) if x.startswith('*'))
                    if stem and len(opts_raw) >= 4 and not any(k in stem.lower() for k in ['quiz i', 'assessment questions']):
                        qnum += 1
                        # Classify as heme vs onc
                        txt_all = (stem + ' ' + ' '.join(opts_raw)).lower()
                        if any(k in txt_all for k in ['warfarin', 'enoxaparin', 'heparin', 'dvt', 'inr', 'anemia', 'ferrous', 'folic', 'vitamin b-12', 'vitamin b12', 'apixaban', 'rivaroxaban', 'dabigatran', 'clopidogrel', 'aspirin', 'thromb', 'anticoagul', 'antiplatelet', 'filgrastim']):
                            topic, cls_id = cls_heme(txt_all)
                            sys_id = 'heme'
                        else:
                            topic, cls_id = cls_onc(txt_all)
                            sys_id = 'onc'
                        qs.append(make_q(sys_id, topic, cls_id, stem, opts_raw, ans_idx,
                                         f"Correct Answer: {chr(65+ans_idx)}. {strip_opt_prefix(opts_raw[ans_idx])}",
                                         'PHAS 626 — Blood Disorders & Oncology Assessment Bank', '2022', qnum))
            block = []
        elif not re.match(r'^(?:Assessment Questions|Quiz I|Submitted By:|Date:)', l, re.I):
            block.append(l)
    return qs


def parse_onc():
    lines = read_docx_lines('onc.docx')
    qs = []
    i = 0
    n = len(lines)
    qnum = 0
    while i < n:
        # Format 1: "MCQ 1 — Title" followed by stem, 5 unlettered lines, "Correct Answer: B. ..." + "Explanation: ..."
        if re.match(r'^MCQ\s+\d+\b', lines[i], re.I):
            qnum += 1
            i += 1
            block = []
            while i < n and not re.match(r'^(?:\*\*)?Correct Answer:', lines[i], re.I):
                if re.match(r'^(?:MCQ\s+\d+|###\s*\d+)', lines[i], re.I):
                    break
                block.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            if i < n and re.match(r'^(?:\*\*)?Correct Answer:', lines[i], re.I):
                m_ans = re.search(r'Correct Answer:\*?\*?\s*\*?\*?([A-E])\b', lines[i], re.I)
                if m_ans:
                    ans_idx = ord(m_ans.group(1).upper()) - ord('A')
                rat_parts.append(lines[i])
                i += 1
                while i < n and not re.match(r'^(?:MCQ\s+\d+|###\s*\d+|---)', lines[i], re.I):
                    # Stop if next section intro starts
                    if re.match(r'^Part\s+\d+', lines[i], re.I):
                        break
                    rat_parts.append(lines[i])
                    i += 1
            # Extract stem & options from block
            if ans_idx is not None and len(block) >= 5:
                # Check if options have A. B. C. D.
                lettered = [idx for idx, x in enumerate(block) if re.match(r'^[A-E][\.\)]\s+', clean_md(x))]
                if len(lettered) >= 4:
                    stem = ' '.join(block[:lettered[0]])
                    opts = [block[idx] for idx in lettered]
                else:
                    # 5 unlettered options at end (or 4 if len==5)
                    opt_n = 5 if len(block) >= 6 else 4
                    stem = ' '.join(block[:-opt_n])
                    opts = block[-opt_n:]
                if 0 <= ans_idx < len(opts):
                    topic, cls_id = cls_onc(stem + ' ' + ' '.join(opts))
                    qs.append(make_q('onc', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                     'Dr. Hasan — Anticancer Drugs Exam-Style MCQs (2026)', '2026', qnum))
            continue

        # Format 2: "### 1. Title" OR "1. Pulmonary Toxicity" (Part 2 unhashed titled blocks)
        if re.match(r'^#{2,4}\s*\d+\.', lines[i]) or (re.match(r'^\d+\.\s+[A-Z]', lines[i]) and i + 2 < n and not re.match(r'^[A-E][\.\)]\s+', lines[i + 1])):
            qnum += 1
            hdr_title = lines[i]
            i += 1
            stem_parts = []
            while i < n and not re.match(r'^[A-E][\.\)]\s+', clean_md(lines[i])) and not re.match(r'^(?:\*\*)?Correct answer:', lines[i], re.I):
                if re.match(r'^(?:#{2,4}\s*\d+\.|MCQ\s+\d+)', lines[i], re.I):
                    break
                stem_parts.append(lines[i])
                i += 1
            opts = []
            while i < n and re.match(r'^[A-E][\.\)]\s+', clean_md(lines[i])):
                opts.append(lines[i])
                i += 1
            # Skip optional repeated title right before Correct answer:
            while i < n and not re.match(r'^(?:\*\*)?Correct answer:', lines[i], re.I) and not re.match(r'^(?:#{2,4}\s*\d+\.|---$)', lines[i]):
                if re.match(r'^\d+\.\s+[A-Z]', lines[i]):
                    i += 1
                    continue
                break
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^(?:#{2,4}\s*\d+\.|---$|\d+\.\s+[A-Z])', lines[i]):
                m_ans = re.search(r'Correct answer:\*?\*?\s*\*?\*?([A-E])\b', lines[i], re.I)
                if m_ans and ans_idx is None:
                    ans_idx = ord(m_ans.group(1).upper()) - ord('A')
                rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                topic, cls_id = cls_onc(hdr_title + ' ' + stem + ' ' + ' '.join(opts))
                qs.append(make_q('onc', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — Anticancer Drugs Exam-Style MCQs (2026)', '2026', qnum))
            continue
        i += 1
    return qs


def parse_lippincott_and_katzung(filename, topic, cls_id, source_label, cohort="2025"):
    """Parses Lippincott ('20.1 ... A. ... Correct answer = D. ...') + AccessPharmacy/Katzung ('Question N ... A\nopt... The correct answer is D. Explanation: ...') + markdown ('**19. ...** a) ... **Answer:** c)')."""
    lines = read_docx_lines(filename)
    qs = []
    i = 0
    n = len(lines)
    qnum = 0
    while i < n:
        l = lines[i]
        # Pattern A: AccessPharmacy / NAPLEX ("Question 1: Correct" or "Question 1")
        if re.match(r'^Question\s+\d+\b', l, re.I):
            qnum += 1
            i += 1
            stem_parts = []
            # Collect stem until single letter line "A" or "A. " or unlettered options
            while i < n and lines[i] != 'A' and not re.match(r'^[A-E][\.\)]\s+', lines[i]) and not re.match(r'^The correct answer is\b', lines[i], re.I) and not re.match(r'^Explanation:', lines[i], re.I):
                if re.match(r'^Question\s+\d+\b', lines[i], re.I):
                    break
                stem_parts.append(lines[i])
                i += 1
            opts = []
            if i < n and lines[i] == 'A':
                # Alternating letter line ("A", "text", "B", "text"...)
                while i + 1 < n and re.match(r'^[A-E]$', lines[i]):
                    opts.append(lines[i + 1])
                    i += 2
            elif i < n and re.match(r'^[A-E][\.\)]\s+', lines[i]):
                while i < n and re.match(r'^[A-E][\.\)]\s+', lines[i]):
                    opts.append(lines[i])
                    i += 1
            elif len(stem_parts) >= 6:
                # 1+ stem lines + 5 unlettered options (e.g. Katzung Epilepsy Q1-Q2)
                opts = stem_parts[-5:]
                stem_parts = stem_parts[:-5]
            elif len(stem_parts) == 5:
                # 1 stem line + 4 unlettered options (e.g. Parkinson's Q8)
                opts = stem_parts[-4:]
                stem_parts = stem_parts[:-4]
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^Question\s+\d+\b', lines[i], re.I) and not re.match(r'^(?:\*\*)?\d+\.\s+', lines[i]):
                if re.match(r'^(?:Email Results|Return to Top|Retake|Print Results|\d+% of users|Source:)', lines[i], re.I):
                    i += 1
                    continue
                m_a = re.search(r'The correct answer is\s+([A-E])\b', lines[i], re.I)
                if m_a and ans_idx is None:
                    ans_idx = ord(m_a.group(1).upper()) - ord('A')
                    i += 1
                    continue
                if lines[i].lower() != 'explanation:':
                    rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and len(opts) >= 3 and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                qs.append(make_q('cns', topic, cls_id, stem, opts, ans_idx,
                                 f"Correct Answer: {chr(65+ans_idx)}. " + ' '.join(rat_parts),
                                 source_label, cohort, qnum))
            continue

        # Pattern B: Lippincott ("20.1 ..." or "18.1 ...")
        m_lip = re.match(r'^\d+\.\d+\s*(.*)$', l)
        if m_lip:
            qnum += 1
            stem_parts = [m_lip.group(1)] if m_lip.group(1).strip() else []
            i += 1
            while i < n and not re.match(r'^[A-E]\.\s+', lines[i]):
                if re.match(r'^\d+\.\d+', lines[i]):
                    break
                stem_parts.append(lines[i])
                i += 1
            opts = []
            while i < n and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            if i < n and re.match(r'^Correct answer\s*=\s*([A-E])\b', lines[i], re.I):
                ans_ltr = re.match(r'^Correct answer\s*=\s*([A-E])\b', lines[i], re.I).group(1).upper()
                ans_idx = ord(ans_ltr) - ord('A')
                rat_parts.append(lines[i])
                i += 1
                while i < n and not re.match(r'^(?:\d+\.\d+|Question\s+\d+)', lines[i], re.I):
                    rat_parts.append(lines[i])
                    i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                qs.append(make_q('cns', topic, cls_id, ' '.join(stem_parts), opts, ans_idx,
                                 ' '.join(rat_parts), source_label, cohort, qnum))
            continue

        # Pattern C: Markdown numbered ("**19. ...**" + a) b) c) d) + "**Answer:** c) ...")
        m_md = re.match(r'^\*\*(\d+)\.\s+(.*?)\*\*', l)
        if m_md:
            qnum += 1
            stem = m_md.group(2)
            i += 1
            opts = []
            while i < n and re.match(r'^[a-eA-E][\.\)]\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            if i < n and re.search(r'Answer:\*?\*?\s*([a-eA-E])[\.\)]?', lines[i], re.I):
                ans_ltr = re.search(r'Answer:\*?\*?\s*([a-eA-E])[\.\)]?', lines[i], re.I).group(1).upper()
                ans_idx = ord(ans_ltr) - ord('A')
                rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                qs.append(make_q('cns', topic, cls_id, stem, opts, ans_idx,
                                 f"Correct Answer: {chr(65+ans_idx)}. {strip_opt_prefix(opts[ans_idx])}",
                                 source_label, cohort, qnum))
            continue
        i += 1
    return qs


def parse_cns_alz():
    lines = read_docx_lines('cns_alz.docx')
    qs = []
    i = 0
    n = len(lines)
    qnum = 0
    while i < n:
        if re.match(r'^Q\d+\.\s+', lines[i]):
            qnum += 1
            stem = re.sub(r'^Q\d+\.\s+', '', lines[i])
            i += 1
            opts = []
            while i < n and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^(?:Q\d+\.|\d+\.\s+[A-Z]|A\s+\d+-year-old)', lines[i]):
                m_a = re.search(r'Answer:\s*([A-E])\b', lines[i], re.I)
                if m_a and ans_idx is None:
                    ans_idx = ord(m_a.group(1).upper()) - ord('A')
                rat_parts.append(lines[i].lstrip('✅ ').strip())
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                qs.append(make_q('cns', "Alzheimer's & Neurodegenerative", 'neuro_degen', stem, opts, ans_idx,
                                 ' '.join(rat_parts), "Dr. Hasan — Alzheimer's Disease Questions (2025)", '2025', qnum))
            continue
        if re.match(r'^A\s+\d+-year-old\b', lines[i]):
            qnum += 1
            stem = lines[i]
            i += 1
            opts = []
            while i < n and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat = ''
            if i < n and re.match(r'^Correct answer\s*=\s*([A-E])\b', lines[i], re.I):
                ans_idx = ord(re.match(r'^Correct answer\s*=\s*([A-E])\b', lines[i], re.I).group(1).upper()) - ord('A')
                rat = lines[i]
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                qs.append(make_q('cns', "Alzheimer's & Neurodegenerative", 'neuro_degen', stem, opts, ans_idx,
                                 rat, "Dr. Hasan — Alzheimer's Disease Questions (2025)", '2025', qnum))
            continue
        i += 1
    return qs


def parse_cns_dep():
    lines = read_docx_lines('cns_dep.docx')
    qs = []
    i = 0
    n = len(lines)
    qnum = 0
    while i < n:
        if re.match(r'^Case[\s-]+Study\s+\d+:', lines[i], re.I):
            case_hdr = lines[i]
            i += 1
            scen_parts = []
            while i < n and not re.match(r'^Questions?:?$', lines[i], re.I):
                if not re.match(r'^Scenario:?$', lines[i], re.I):
                    scen_parts.append(lines[i])
                i += 1
            scenario = ' '.join(scen_parts).strip()
            if i < n and re.match(r'^Questions?:?$', lines[i], re.I):
                i += 1
            case_qs = []
            while i < n and not re.match(r'^Answers?:?$', lines[i], re.I) and not re.match(r'^Case[\s-]+Study\s+\d+:', lines[i], re.I):
                q_stem = lines[i]
                i += 1
                opts = []
                while i < n and re.match(r'^[A-E][\.\)]\s+', lines[i]):
                    opts.append(lines[i])
                    i += 1
                if opts:
                    case_qs.append((q_stem, opts))
            case_ans = []
            if i < n and re.match(r'^Answers?:?$', lines[i], re.I):
                i += 1
                while i < n and not re.match(r'^Case[\s-]+Study\s+\d+:', lines[i], re.I):
                    m_a = re.match(r'^([A-E])[\.\)]\s+(.*)$', lines[i])
                    if m_a:
                        ans_idx = ord(m_a.group(1).upper()) - ord('A')
                        rat = f"Correct Answer: {m_a.group(1).upper()}. {m_a.group(2)}"
                        i += 1
                        while i < n and not re.match(r'^[A-E][\.\)]\s+', lines[i]) and not re.match(r'^Case[\s-]+Study\s+\d+:', lines[i], re.I):
                            rat += '\n' + lines[i]
                            i += 1
                        case_ans.append((ans_idx, rat))
                    else:
                        i += 1
            for idx_q, (q_stem, opts) in enumerate(case_qs):
                if idx_q < len(case_ans):
                    ans_idx, rat = case_ans[idx_q]
                    if 0 <= ans_idx < len(opts):
                        qnum += 1
                        full_stem = f"{scenario}\n\n{q_stem}" if scenario else q_stem
                        txt_all = (case_hdr + ' ' + full_stem).lower()
                        if any(k in txt_all for k in ['benzodiazep', 'insomnia', 'zolpidem', 'buspirone', 'anxiolytic', 'sedat']):
                            topic, cls_id = ('Sedative-Hypnotics & Anxiolytics', 'sed_anx')
                        else:
                            topic, cls_id = ('Antidepressants', 'antidepressants')
                        qs.append(make_q('cns', topic, cls_id, full_stem, opts, ans_idx, rat,
                                         'Dr. Hasan — Antidepressants & Anxiety Case MCQs (2025)', '2025', qnum))
        else:
            i += 1
    return qs


def parse_endo100():
    lines = read_docx_lines('endo100.docx')
    qs = []
    i = 0
    n = len(lines)
    cur_sec = ''
    while i < n:
        if re.match(r'^Section\s+\d+:', lines[i], re.I):
            cur_sec = lines[i]
            i += 1
            continue
        m = re.match(r'^Q(\d+)\.\s*(?:\[[^\]]+\]\s*)?(.*)$', lines[i])
        if m:
            qnum = int(m.group(1))
            stem_parts = [m.group(2)]
            i += 1
            while i < n and not re.match(r'^[A-E]\.\s+', lines[i]):
                if re.match(r'^(?:Q\d+\.|Section\s+\d+:)', lines[i]):
                    break
                stem_parts.append(lines[i])
                i += 1
            opts = []
            while i < n and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^(?:Q\d+\.|Section\s+\d+:|End of Examination)', lines[i]):
                m_a = re.match(r'^Correct Answer:\s*([A-E])\b', lines[i], re.I)
                if m_a and ans_idx is None:
                    ans_idx = ord(m_a.group(1).upper()) - ord('A')
                rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and len(opts) == 5 and 0 <= ans_idx < len(opts):
                stem = ' '.join(stem_parts)
                topic, cls_id = cls_endo(cur_sec, stem + ' ' + ' '.join(opts))
                qs.append(make_q('endo', topic, cls_id, stem, opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — Endocrine 100 Board-Style MCQs (2026 Guidelines)', '2026', qnum))
        else:
            i += 1
    return qs


def parse_ans40():
    lines = read_docx_lines('ans40.docx')
    qs = []
    i = 0
    n = len(lines)
    while i < n:
        m = re.match(r'^(\d+)\.\s+(.*)$', lines[i])
        if m:
            qnum = int(m.group(1))
            stem = m.group(2)
            i += 1
            opts = []
            ans_idx = None
            while i < n and re.match(r'^(?:✓\s*)?[A-E]\.\s+', lines[i]):
                if lines[i].startswith('✓'):
                    ans_idx = len(opts)
                opts.append(lines[i])
                i += 1
            rat_parts = []
            while i < n and not re.match(r'^\d+\.\s+', lines[i]):
                if not re.match(r'^(?:Question ID:|Source:)', lines[i], re.I):
                    rat_parts.append(lines[i])
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                topic, cls_id = cls_ans(stem + ' ' + ' '.join(opts))
                rat = f"Correct Answer: {chr(65+ans_idx)}. {strip_opt_prefix(opts[ans_idx])}"
                if rat_parts:
                    rat += '\n' + ' '.join(rat_parts)
                qs.append(make_q('ans', topic, cls_id, stem, opts, ans_idx, rat,
                                 'Dr. Hasan — ANS 40 MCQ Bank (2026)', '2026', qnum))
        else:
            i += 1
    return qs


def parse_ra_oa():
    lines = read_docx_lines('ra_oa.docx')
    qs = []
    i = 0
    n = len(lines)
    cur_sec = 'RA'
    qnum = 0
    while i < n:
        if 'rheumatoid arthritis (ra):' in lines[i].lower():
            cur_sec = 'RA'
        elif 'osteoarthritis (oa):' in lines[i].lower():
            cur_sec = 'OA'
        if re.match(r'^Case:', lines[i], re.I):
            qnum += 1
            stem_parts = [re.sub(r'^Case:\s*', '', lines[i], flags=re.I)]
            i += 1
            while i < n and not re.match(r'^[A-E]\.\s+', lines[i]):
                s = re.sub(r'^Question:\s*', '', lines[i], flags=re.I)
                stem_parts.append(s)
                i += 1
            opts = []
            while i < n and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            ans_idx = None
            rat_parts = []
            while i < n and not re.match(r'^(?:Case:|\d+\.\s+[A-Z]|Would you like)', lines[i], re.I):
                if 'osteoarthritis' in lines[i].lower() and 'mcq' in lines[i].lower():
                    break
                m_a = re.search(r'Correct Answer:\s*([A-E])\b', lines[i], re.I)
                if m_a and ans_idx is None:
                    ans_idx = ord(m_a.group(1).upper()) - ord('A')
                if not lines[i].startswith('🎯'):
                    rat_parts.append(lines[i].lstrip('✅💡 ').strip())
                i += 1
            if ans_idx is not None and len(opts) >= 4 and 0 <= ans_idx < len(opts):
                if cur_sec == 'RA':
                    topic, cls_id = ('Rheumatoid Arthritis (DMARDs)', 'ra_dmards')
                else:
                    topic, cls_id = ('Osteoarthritis & Osteoporosis', 'osteoporosis')
                qs.append(make_q('msk', topic, cls_id, ' '.join(stem_parts), opts, ans_idx, '\n'.join(rat_parts),
                                 'Dr. Hasan — RA & OA Interactive Clinical MCQs (2026)', '2026', qnum))
        else:
            i += 1
    return qs


def parse_arrh25():
    lines = read_docx_lines('arrh25.docx')
    key_start = next((idx for idx, l in enumerate(lines) if re.match(r'^1\.\s*Answer:\s*[A-E]', l, re.I)), len(lines))
    q_map = {}
    i = 0
    while i < key_start:
        m = re.match(r'^(\d+)\.\s+(.*)$', lines[i])
        if m:
            qnum = int(m.group(1))
            stem = m.group(2)
            i += 1
            opts = []
            while i < key_start and re.match(r'^[A-E]\.\s+', lines[i]):
                opts.append(lines[i])
                i += 1
            if len(opts) >= 4:
                q_map[qnum] = (stem, opts)
        else:
            i += 1
    a_map = {}
    i = key_start
    while i < len(lines):
        m = re.match(r'^(\d+)\.\s*Answer:\s*([A-E])\b', lines[i], re.I)
        if m:
            qnum = int(m.group(1))
            ans_idx = ord(m.group(2).upper()) - ord('A')
            rat = [f"Correct Answer: {m.group(2).upper()}."]
            i += 1
            while i < len(lines) and not re.match(r'^\d+\.\s*Answer:', lines[i], re.I):
                rat.append(lines[i])
                i += 1
            a_map[qnum] = (ans_idx, ' '.join(rat))
        else:
            i += 1
    qs = []
    for qnum in sorted(q_map.keys()):
        if qnum in a_map:
            stem, opts = q_map[qnum]
            ans_idx, rat = a_map[qnum]
            if 0 <= ans_idx < len(opts):
                qs.append(make_q('cardio', 'Antiarrhythmics', 'arrhythmia', stem, opts, ans_idx, rat,
                                 'Dr. Hasan — Cardiac Arrhythmias Board-Style Quiz (2026)', '2026', qnum))
    return qs


PARSERS = [
    ('immuno.docx', parse_immuno),
    ('derm.docx', parse_derm),
    ('eent1.docx', parse_eent1),
    ('eent2.docx', parse_eent2),
    ('resp.docx', parse_resp),
    ('heme1.docx', parse_heme1),
    ('heme2.docx', parse_heme2),
    ('heme4.docx', parse_heme4),
    ('onc.docx', parse_onc),
    ('cns_alz.docx', parse_cns_alz),
    ('cns_dep.docx', parse_cns_dep),
    ('cns_anes.docx', lambda: parse_lippincott_and_katzung('cns_anes.docx', 'General & Local Anesthetics', 'anesthetics', 'Dr. Hasan — Anesthetics Study Questions (2025)')),
    ('cns_epi.docx', lambda: parse_lippincott_and_katzung('cns_epi.docx', 'Antiseizure / Epilepsy Drugs', 'epilepsy', 'Dr. Hasan — Epilepsy MCQs (2025)')),
    ('cns_mig.docx', lambda: parse_lippincott_and_katzung('cns_mig.docx', 'Migraine Therapeutics', 'neuro_degen', 'Dr. Hasan — Migraine Questions (2025)')),
    ('cns_park.docx', lambda: parse_lippincott_and_katzung('cns_park.docx', "Parkinson's Disease Therapeutics", 'neuro_degen', "Dr. Hasan — Parkinson's Disease Questions (2025)")),
    ('cns_psy.docx', lambda: parse_lippincott_and_katzung('cns_psy.docx', 'Antipsychotics & Mood Stabilizers', 'psych_mood', 'Dr. Hasan — Antipsychotic Agents Study Questions (2025)')),
    ('endo100.docx', parse_endo100),
    ('ans40.docx', parse_ans40),
    ('ra_oa.docx', parse_ra_oa),
    ('arrh25.docx', parse_arrh25),
]

if __name__ == '__main__':
    all_qs = []
    print("=== ONEDRIVE MCQ BANK EXTRACTION REPORT ===")
    for name, fn in PARSERS:
        res = fn()
        rat_ct = sum(1 for q in res if len(q['rationale']) > 35)
        print(f"  {name:16s} | {len(res):3d} Qs | with rationale: {rat_ct:3d}")
        all_qs.extend(res)

    print(f"\nTOTAL EXTRACTED FROM ONEDRIVE BANKS: {len(all_qs)}")
    print("By System:")
    for s, c in sorted(Counter(q['systemId'] for q in all_qs).items()):
        print(f"  {s:12s}: {c}")

    # Integrity check
    bad = []
    for idx, q in enumerate(all_qs):
        if not q['stem'] or len(q['stem']) < 12:
            bad.append((idx, 'short stem', q['sourceForm'], q['stem']))
        if len(q['options']) < 3:
            bad.append((idx, 'too few options', q['sourceForm'], q['options']))
        if not q['correct'] or any(c < 0 or c >= len(q['options']) for c in q['correct']):
            bad.append((idx, 'bad correct idx', q['sourceForm'], q['correct']))
        if any(not o for o in q['options']):
            bad.append((idx, 'empty option', q['sourceForm'], q['options']))

    print(f"Integrity anomalies: {len(bad)}")
    for b in bad[:20]:
        print("  BAD:", b)

    with open(OUT_JSON, 'w', encoding='utf-8') as f:
        json.dump(all_qs, f, ensure_ascii=False, indent=2)
    print("Saved to", OUT_JSON)
