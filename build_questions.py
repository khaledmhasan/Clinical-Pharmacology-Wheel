import re
import json
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

WHEEL_PATH = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration\wheel_original.html"
XLSX_PATH = r"C:\Users\hkhal\.gemini\antigravity\brain\6de3e4c8-d36b-4514-bb56-b28a048f58aa\.user_uploaded\media_1798375146636_a433fadb.xlsx"
OUT_DIR = r"C:\Users\hkhal\.gemini\antigravity\scratch\clinical-pharmacology-quiz-integration"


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

        # Check styles for percent formats
        styles_root = ET.fromstring(z.read('xl/styles.xml'))
        xfs = styles_root.findall('.//m:cellXfs/m:xf', ns)
        pct_style_ids = set()
        for idx, xf in enumerate(xfs):
            num_fmt_id = int(xf.attrib.get('numFmtId', 0))
            if num_fmt_id in (9, 10):  # 0% or 0.00%
                pct_style_ids.add(str(idx))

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
                s_id = c_el.attrib.get('s', '')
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
                        raw_v = v_el.text
                        if s_id in pct_style_ids:
                            try:
                                pct = float(raw_v) * 100
                                val = f"{int(round(pct))}%"
                            except ValueError:
                                val = raw_v
                        else:
                            val = raw_v
                row_vals[c_idx] = val
            arr = [row_vals.get(i, '') for i in range(max(max_c + 1, 14))]
            rows.append((r_num, arr))
        return rows


def clean_option_prefix(text):
    s = str(text or '').strip()
    # Strip redundant leading prefixes like "A. ", "A) ", "(A) ", "- "
    s = re.sub(r'^\s*(?:\([A-J]\)|[A-J][\.\)])\s+', '', s)
    s = re.sub(r'^\s*-\s+', '', s)
    return s.strip()


def norm_stem(s):
    s = str(s or '').lower().strip()
    s = re.sub(r'\(select all that apply\)|\(sata\)|\bsata\b', '', s)
    s = re.sub(r'[^a-z0-9]+', ' ', s).strip()
    return s


def parse_row(r_num, vals):
    a = str(vals[0]).strip()
    if re.match(r'^20\d{2}(\.0)?$', a):
        year = a.replace('.0', '')
        form = str(vals[1]).strip()
        qnum = str(vals[2]).strip().replace('.0', '')
        qtype = str(vals[3]).strip()
        stem = str(vals[4]).strip()
        raw_opts = [str(vals[i]).strip() for i in range(5, 10)]
        ans = str(vals[10]).strip()
        rationale = str(vals[11]).strip()
        inc_rationale = str(vals[12]).strip()
        shifted = True
    else:
        year = ''
        form = a
        qnum = str(vals[1]).strip().replace('.0', '')
        qtype = str(vals[2]).strip()
        stem = str(vals[3]).strip()
        raw_opts = [str(vals[i]).strip() for i in range(4, 9)]
        ans = str(vals[9]).strip()
        rationale = str(vals[10]).strip()
        inc_rationale = str(vals[11]).strip()
        shifted = False

    if not year:
        m_yr = re.search(r'(20\d{2}|C28)', form)
        if m_yr:
            y = m_yr.group(1)
            year = '2028' if y == 'C28' else y

    return {
        'row': r_num,
        'shifted': shifted,
        'year': year,
        'form': form,
        'qnum': qnum,
        'qtype': qtype,
        'stem': stem,
        'raw_opts': raw_opts,
        'ans': ans,
        'rationale': rationale,
        'inc_rationale': inc_rationale,
    }


def classify_question(q):
    """Map every question to exact wheel systemId, topic label, and wheelClassId."""
    form = q['form'].lower()
    stem = q['stem'].lower()
    all_text = (q['stem'] + ' ' + ' '.join(q['raw_opts']) + ' ' + q['ans']).lower()

    # 1. PK/PD/PGx standalone form
    if 'pkpd' in form and 'ans' not in form:
        return ('foundations', 'PK, PD & Pharmacogenomics', 'pkpd_pgx')

    # 2. Combined PKPDPG + ANS form (Q1-49 ANS, Q50-81 PKPD/PGx, Q82 Beta-blocker HTN)
    if 'pkpdpg.ans' in form:
        qn = int(q['qnum']) if q['qnum'].isdigit() else 0
        if qn == 82:
            return ('cardio', 'Antihypertensives', 'bb')
        if 50 <= qn <= 81:
            return ('foundations', 'PK, PD & Pharmacogenomics', 'pkpd_pgx')
        # Q1-49: ANS
        if any(k in all_text for k in ['salmeterol', 'albuterol']) and 'asthma' in stem and 'propranolol' not in stem:
            return ('resp', 'Long-Acting Bronchodilators', 'lab')
        if any(k in all_text for k in ['atenolol', 'nebivolol', 'propranolol', 'carvedilol', 'labetalol', 'esmolol', 'doxazosin', 'phenoxybenzamine', 'phentolamine', 'prazosin', 'beta blocker']):
            return ('ans', 'Adrenergic Antagonists', 'adr_ant')
        if any(k in all_text for k in ['clonidine', 'epinephrine', 'phenylephrine', 'dobutamine', 'norepinephrine', 'imipramine', 'adrenergic neuron', 'sympathetic', 'β₂-adrenergic', 'β2 receptors']):
            return ('ans', 'Adrenergic Agonists & Sympathetic', 'adr_ag')
        if any(k in all_text for k in ['botox', 'atracurium', 'succinylcholine', 'atropine', 'scopolamine', 'ipratropium']) and 'pralidoxime' not in all_text:
            return ('ans', 'Anticholinergics & NMBs', 'antichol')
        return ('ans', 'Cholinergic Agonists & AChEIs', 'chol_ag')

    # 3. Standalone ANS form
    if 'post-lq-ans' in form:
        if 'norepinephrine' in all_text or 'sympathetic' in all_text:
            return ('ans', 'Adrenergic Agonists & Sympathetic', 'adr_ag')
        return ('ans', 'Cholinergic & ANS Physiology', 'chol_ag')

    # 4. Peptic Ulcer Disease (PUD)
    if 'pud' in form:
        return ('gi', 'Peptic Ulcer Disease (PUD)', 'acid')

    # 5. GERD, NV, Constipation, Diarrhea, IBS, IBD
    if 'gerd' in form or 'constipation' in form or 'diarrhea' in form:
        if 'metoclopramide' in q['ans'].lower() or 'gastroparesis' in stem:
            return ('gi', 'Antiemetics & GI Motility', 'antiemetic')
        if any(k in stem for k in ['gerd', 'heartburn', 'reflux', 'substernal', 'acid secretion']):
            return ('gi', 'GERD & Acid-Peptic Disorders', 'acid')
        return ('gi', 'Constipation, Diarrhea, IBS & IBD', 'lax_ibs')

    # 6. Diuretics
    if 'diuretics' in form:
        return ('cardio', 'Diuretics', 'diuretics')

    # 7. Antihypertensives / HTN
    if 'antihypertensive' in form or 'htn_quiz' in form:
        if any(k in all_text for k in ['hfref', 'chf', 'heart failure', 'mortality', 'dobutamine']) and 'resistant hypertension' not in stem and 'black' not in stem:
            return ('cardio', 'Heart Failure', 'hf_angina')
        if any(k in stem for k in ['thiazide', 'diuretic', 'nephrolithiasis', 'hypercalcemia', 'spironolactone']) and 'finerenone' not in stem and 'black' not in stem:
            return ('cardio', 'Diuretics', 'diuretics')
        if any(k in stem for k in ['β-block', 'β‑adrenoceptor', 'β-adrenoceptor', 'beta-blocker', 'beta blocker', 'metoprolol']):
            return ('cardio', 'Antihypertensives', 'bb')
        if any(k in stem for k in ['ace inhibitor', 'persistent cough', 'intolerance']):
            return ('cardio', 'Antihypertensives', 'acei')
        if any(k in stem for k in ['at1 receptor', 'aliskiren', 'angiotensin ii']):
            return ('cardio', 'Antihypertensives', 'arb')
        if 'black patients' in stem and 'ckd' not in stem:
            return ('cardio', 'Antihypertensives', 'ccb')
        return ('cardio', 'Antihypertensives', 'other_htn')

    # 8. Heart Failure
    if 'heart failure' in form:
        if 'hypertensive emergency' in stem or 'emergency hypertension' in stem:
            return ('cardio', 'Hypertensive Emergency', 'other_htn')
        if 'angiotensin-converting enzyme' in stem or 'angiotensin converting enzyme' in stem:
            return ('cardio', 'Heart Failure', 'acei')
        return ('cardio', 'Heart Failure', 'hf_angina')

    # 9. Angina & Arrhythmias
    if 'angina' in form or 'arrhythmia' in form:
        if 'diuretic' in stem or 'spironolactone' in q['ans'].lower():
            return ('cardio', 'Diuretics', 'diuretics')
        if 'gingiv' in stem or 'nifedipine' in q['ans'].lower() or 'calcium channel blocker' in stem:
            return ('cardio', 'Angina & Calcium Channel Blockers', 'ccb')
        if 'atenolol' in stem or 'beta-adrenergic' in stem or 'beta‑blocker' in stem:
            return ('cardio', 'Angina & Beta Blockers', 'bb')
        if any(k in all_text for k in ['arrhythmi', 'class ia', 'amiodarone', 'quinidine', 'procainamide', 'longest half']):
            return ('cardio', 'Antiarrhythmics', 'arrhythmia')
        return ('cardio', 'Angina & Antianginals', 'hf_angina')

    # 10. Antihyperlipidemics / Dyslipidemia
    if 'antihyperlipidemic' in form:
        return ('cardio', 'Dyslipidemia & Lipid-Lowering', 'lipids')

    # 11. Osteoporosis & Gout
    if 'osteoporosis' in form or 'gout' in form:
        if any(k in all_text for k in ['gout', 'allopurinol', 'febuxostat', 'uric acid', 'hyperuricemia']):
            return ('msk', 'Gout & Hyperuricemia', 'gout')
        return ('msk', 'Osteoporosis', 'osteoporosis')

    # 12. NSAIDs & Eicosanoids
    if 'nsaid' in form:
        if 'montelukast' in all_text or 'asthma' in stem:
            return ('resp', 'Asthma & Leukotriene Modifiers', 'novel_resp')
        if 'pulmonary hypertension' in stem:
            return ('cardio', 'Pulmonary Hypertension & Prostanoids', 'hf_angina')
        return ('msk', 'NSAIDs, Acetaminophen & Eicosanoids', 'nsaids')

    # 13. Corticosteroids (split endocrine adrenal axis vs MSK anti-inflammatory glucocorticoids)
    if 'corticosteroid' in form:
        if any(k in stem for k in ['acth', 'crh', 'aldosterone', 'addison', 'cushing', 'adrenocorticoid', 'adrenal corticosteroid']):
            return ('endo', 'Adrenal & Corticosteroids', 'pituitary_adrenal')
        return ('msk', 'Glucocorticoids', 'glucocort')

    # 14. Diabetes Mellitus
    if 'diabetes' in form:
        if any(k in all_text for k in ['insulin lispro', 'glargine', 'pramlintide', 'glucagon', 'hypoglycemia', 'mechanism of action for insulin', 'route of administration of insulin']):
            return ('endo', 'Diabetes — Insulins & Hypoglycemia', 'insulins')
        return ('endo', 'Diabetes — Oral, GLP-1 & SGLT2i', 'dm_noninsulin')

    # 15. Female Hormones
    if 'female h' in form:
        return ('endo', 'Female Reproductive & Menopause', 'repro_female')

    # 16. Male Hormones
    if 'male h' in form:
        return ('endo', 'Male Reproductive, BPH & ED', 'repro_male')

    # 17. Spasmolytics, Opioids, Local Anesthetics
    if 'spasm' in form or 'opioid' in form:
        if any(k in stem for k in ['local anesthetic', 'amide-type', 'amides-type']):
            return ('cns', 'Local Anesthetics', 'anesthetics')
        return ('cns', 'Opioids & Skeletal Muscle Relaxants', 'opioids_spasm')

    # 18. CNS Pharmacology 2019
    if 'cns pharmacology' in form:
        if 'parkinson' in stem or 'levodopa' in all_text or 'selegiline' in all_text or 'neurotransmitter' in stem:
            return ('cns', 'Neurodegenerative & CNS Neurotransmitters', 'neuro_degen')
        if 'anti-anxiety' in stem or 'diazepam' in q['ans'].lower():
            return ('cns', 'Sedative-Hypnotics & Anxiolytics', 'sed_anx')
        if 'ssri' in stem or 'antidepressant' in stem:
            return ('cns', 'Antidepressants', 'antidepressants')
        if 'antiepileptic' in stem or 'antiseizure' in stem:
            return ('cns', 'Antiseizure / Epilepsy Drugs', 'epilepsy')
        if 'lidocaine' in stem:
            return ('cns', 'Local Anesthetics', 'anesthetics')
        return ('cns', 'CNS Pharmacology', 'neuro_degen')

    # 19. Chemotherapeutic Drugs (Antimicrobials + 1 Hydroxychloroquine SLE/DMARD)
    if 'chemotherapeutic' in form:
        if 'hydroxychloroquine' in all_text or 'lupus' in stem:
            return ('msk', 'DMARDs & Autoimmune', 'ra_dmards')
        return ('antimicrobials', 'Antibiotics & Antifungals', 'antimicrobials_core')

    return ('foundations', 'General Clinical Pharmacology', 'pkpd_pgx')


# Load Wheel UNITS metadata
with open(WHEEL_PATH, encoding='utf-8') as f:
    wheel_html = f.read()
m_units = re.search(r'const UNITS = (\[.*?\]);\n', wheel_html)
wheel_units = json.loads(m_units.group(1))

# Define unified 10-module certificate catalog:
# - Foundations (PK/PD/PGx) + ANS -> ans_foundations (137 Qs)
# - MSK/Pain + Immunology -> msk_immuno (95 Qs)
# - Respiratory + Ophthalmology & ENT -> resp_eent (100 Qs)
# - Hematology + Oncology -> heme_onc (80 Qs)
SYSTEMS = []
_wheel_by_id = {u['id']: u for u in wheel_units}

def _wheel_classes(uid):
    return [
        {'id': c['id'], 'name': c['name']}
        for c in _wheel_by_id[uid]['classes']
        if not c.get('isCase') and not c.get('isCombo')
    ]

for u in wheel_units:
    uid = u['id']
    if uid in ('immuno', 'onc', 'eent'):
        continue  # Merged into msk_immuno, heme_onc, and resp_eent below
    if uid == 'ans':
        SYSTEMS.append({
            'id': 'ans_foundations',
            'name': 'Foundations (PK/PD/PGx) & Autonomic Nervous System',
            'short': 'PK/PD & ANS',
            'color': u['color'],
            'onWheel': True,
            'wheelIds': ['ans'],
            'classes': [{'id': 'pkpd_pgx', 'name': 'PK, PD & Pharmacogenomics'}] + _wheel_classes('ans')
        })
    elif uid == 'msk':
        SYSTEMS.append({
            'id': 'msk_immuno',
            'name': 'Rheumatology, MSK, Pain & Immunology',
            'short': 'Rheum & Immuno',
            'color': u['color'],
            'onWheel': True,
            'wheelIds': ['msk', 'immuno'],
            'classes': _wheel_classes('msk') + _wheel_classes('immuno')
        })
    elif uid == 'resp':
        SYSTEMS.append({
            'id': 'resp_eent',
            'name': 'Respiratory, ENT & Ophthalmology',
            'short': 'Resp & EENT',
            'color': u['color'],
            'onWheel': True,
            'wheelIds': ['resp', 'eent'],
            'classes': _wheel_classes('resp') + _wheel_classes('eent')
        })
    elif uid == 'heme':
        SYSTEMS.append({
            'id': 'heme_onc',
            'name': 'Hematology & Oncology',
            'short': 'Heme & Onc',
            'color': u['color'],
            'onWheel': True,
            'wheelIds': ['heme', 'onc'],
            'classes': _wheel_classes('heme') + _wheel_classes('onc')
        })
    elif uid == 'cns':
        SYSTEMS.append({
            'id': 'cns',
            'name': 'Central Nervous System & Psychiatry',
            'short': 'CNS & Psych',
            'color': u['color'],
            'onWheel': True,
            'wheelIds': ['cns'],
            'classes': _wheel_classes('cns')
        })
    else:
        SYSTEMS.append({
            'id': uid,
            'name': u['name'],
            'short': u['short'],
            'color': u['color'],
            'onWheel': True,
            'wheelIds': [uid],
            'classes': _wheel_classes(uid)
        })
SYSTEMS.append({
    'id': 'antimicrobials',
    'name': 'Infectious Disease & Antimicrobials',
    'short': 'Antimicrobials',
    'color': '#0D9488',
    'onWheel': False,
    'wheelIds': [],
    'classes': [
        {'id': 'abx_principles', 'name': 'Antibacterials — Principles of Therapy'},
        {'id': 'abx_cellwall', 'name': 'Antibacterials — Cell Wall Inhibitors'},
        {'id': 'abx_protein', 'name': 'Antibacterials — Protein Synthesis Inhibitors'},
        {'id': 'abx_nucleic', 'name': 'Antibacterials — Nucleic Acid, Folate & Urinary'},
        {'id': 'abx_stewardship', 'name': 'Antibacterials — Clinical Vignettes & Stewardship'},
        {'id': 'antifungals_lecture', 'name': 'Antifungal Drugs'},
        {'id': 'antivirals_lecture', 'name': 'Antiviral Drugs'},
        {'id': 'antimicrobials_core', 'name': 'Antibiotics & Antifungals'},
    ]
})

SYSTEM_REMAP = {
    'foundations': 'ans_foundations',
    'ans': 'ans_foundations',
    'msk': 'msk_immuno',
    'immuno': 'msk_immuno',
    'resp': 'resp_eent',
    'eent': 'resp_eent',
    'heme': 'heme_onc',
    'onc': 'heme_onc',
}

# Parse Excel
rows = read_xlsx_rows(XLSX_PATH)
parsed = [parse_row(r, v) for r, v in rows[1:] if any(str(x).strip() for x in v)]

# Deduplicate (exact + normalized punctuation/SATA + known 2 typo duplicates)
TYPO_DUP_DROP_ROWS = {371, 357}  # R371 ("recommendations") dup of R390; R357 ("3 ~ 4:") dup of R141 ("3 ~ 5 hours:")
seen = {}
dups_removed = 0
for p in parsed:
    if p['row'] in TYPO_DUP_DROP_ROWS:
        dups_removed += 1
        continue
    key = norm_stem(p['stem'])
    if key in seen:
        dups_removed += 1
        # Prefer version with longer rationale or newer year
        cur = seen[key]
        if len(p['rationale']) > len(cur['rationale']) or (len(p['rationale']) == len(cur['rationale']) and p['year'] > cur['year']):
            seen[key] = p
    else:
        seen[key] = p

unique_list = list(seen.values())

# Clinical/Editorial review flags for known source anomalies (do not silently hide!)
CLINICAL_FLAGS = {
    350: "Answer key matches 'Drug absorption' (Option E) instead of 'Drug distribution' (Option F was likely truncated in Excel export).",
    353: "Rationale text begins with 'Answer: C. Penicillin' copied from Q34, although correct SATA keys (A, B, D, E) are right.",
    294: "Keyed C ('Carbidopa increases risk of levodopa toxicity'); clinically Carbidopa reduces peripheral toxicity while D is true. Please verify key.",
    38:  "Option C states 'Decreased activity of the Na+/Ca2+ exchanger' while its own explanation states enhanced/upregulated exchanger activity (cf. Row 67).",
    175: "Answer key omits C (Diabetes mellitus) even though its own explanation lists 'Correct Answers: A, B, C, E, F'.",
    170: "Options A ('Loperamide') and C ('Loperamide (Imodium)') were duplicated in source; stray 'Option 5' was cleaned."
}

clean_questions = []
flagged_excluded = []
flagged_recovered_beyond_e = []
flagged_clinical = []
flagged_all_correct = []

for q in unique_list:
    # Check missing answer
    if not q['ans']:
        flagged_excluded.append({
            'row': q['row'],
            'form': q['form'],
            'qnum': q['qnum'],
            'stem': q['stem'][:140],
            'reason': 'Missing Correct Answer(s) cell'
        })
        continue

    # Build cleaned options list (A-E)
    opts = []
    letter_to_idx = {}
    for idx_i, raw_o in enumerate(q['raw_opts']):
        o_clean = clean_option_prefix(raw_o)
        if not o_clean or o_clean.lower() == 'option 5':
            continue
        ltr = chr(ord('A') + idx_i)
        letter_to_idx[ltr] = len(opts)
        opts.append(o_clean)

    # Parse Correct Answer(s)
    ans_parts = [x.strip() for x in q['ans'].split('|') if x.strip()]
    correct_indices = []
    recovered_extras = []
    for part in ans_parts:
        m_a = re.match(r'^([A-Z]):\s*(.*)$', part)
        if not m_a:
            continue
        ltr = m_a.group(1)
        ans_text = clean_option_prefix(m_a.group(2))
        if ltr in letter_to_idx:
            c_idx = letter_to_idx[ltr]
            if c_idx not in correct_indices:
                correct_indices.append(c_idx)
        else:
            # Option F-J was truncated by Excel A-E columns: recover it cleanly from answer key!
            if ans_text:
                new_idx = len(opts)
                opts.append(ans_text)
                letter_to_idx[ltr] = new_idx
                correct_indices.append(new_idx)
                recovered_extras.append(f"{ltr}: {ans_text}")

    if not correct_indices:
        flagged_excluded.append({
            'row': q['row'],
            'form': q['form'],
            'qnum': q['qnum'],
            'stem': q['stem'][:140],
            'reason': f"Unparseable Correct Answer: {q['ans']}"
        })
        continue

    correct_indices.sort()
    is_sata = (len(correct_indices) > 1) or (q['qtype'].lower() == 'checkbox' and ('select all' in q['stem'].lower() or 'sata' in q['stem'].lower()))

    if recovered_extras:
        flagged_recovered_beyond_e.append({
            'row': q['row'],
            'form': q['form'],
            'qnum': q['qnum'],
            'stem': q['stem'][:110].replace('\n', ' '),
            'recovered': recovered_extras
        })

    if len(correct_indices) == len(opts):
        flagged_all_correct.append({
            'row': q['row'],
            'form': q['form'],
            'qnum': q['qnum'],
            'stem': q['stem'][:110].replace('\n', ' '),
            'note': f'All {len(opts)} options are marked correct (distractors beyond Option E were truncated in Excel export).'
        })

    sys_id, topic_label, wheel_cls_id = classify_question(q)

    # Clean rationale (preserve clinical content; note flag if present)
    rationale_clean = q['rationale'].strip()
    clinical_note = CLINICAL_FLAGS.get(q['row'], '')
    if clinical_note:
        flagged_clinical.append({
            'row': q['row'],
            'form': q['form'],
            'qnum': q['qnum'],
            'stem': q['stem'][:110].replace('\n', ' '),
            'note': clinical_note
        })

    clean_questions.append({
        'id': f"{sys_id}_{len(clean_questions)+1:03d}",
        'systemId': sys_id,
        'topic': topic_label,
        'wheelClassId': wheel_cls_id,
        'type': 'sata' if is_sata else 'mcq',
        'stem': q['stem'].strip(),
        'options': opts,
        'correct': correct_indices,
        'rationale': rationale_clean,
        'sourceForm': q['form'],
        'cohort': q['year'] or '',
        'sourceRow': q['row'],
        'recoveredOptions': bool(recovered_extras),
        'reviewFlag': clinical_note
    })

# Append 62 Antimicrobial Therapy Review 2026 + 50 Antifungal/Antiviral + 526 OneDrive Option 2 specialty banks
from lecture_id_questions import LECTURE_ID_QUESTIONS
from derm_cohort2028_questions import DERM_COHORT_2028_QUESTIONS
with open(f"{OUT_DIR}\\antimicrobial_62.json", encoding='utf-8') as f:
    ANTIMICROBIAL_62 = json.load(f)
with open(f"{OUT_DIR}\\onedrive_extra_questions.json", encoding='utf-8') as f:
    ONEDRIVE_EXTRA = json.load(f)

excel_usable_count = len(clean_questions)
existing_by_stem = {norm_stem(q['stem']): idx for idx, q in enumerate(clean_questions)}

def append_dedup(items):
    added = 0
    upgraded = 0
    for src_item in items:
        key = norm_stem(src_item['stem'])
        if key in existing_by_stem:
            # If new item has substantially richer rationale than existing Excel item, upgrade its rationale
            ex_idx = existing_by_stem[key]
            if len(src_item.get('rationale', '')) > len(clean_questions[ex_idx].get('rationale', '')) + 20:
                clean_questions[ex_idx]['rationale'] = src_item['rationale']
                upgraded += 1
            continue
        item = dict(src_item)
        item['id'] = f"{item['systemId']}_{len(clean_questions)+1:04d}"
        existing_by_stem[key] = len(clean_questions)
        clean_questions.append(item)
        added += 1
    return added, upgraded

added_abx_review, _ = append_dedup(ANTIMICROBIAL_62)
added_lecture_id, _ = append_dedup(LECTURE_ID_QUESTIONS)
added_onedrive_banks, upgraded_from_onedrive = append_dedup(ONEDRIVE_EXTRA)
added_derm_2028, _ = append_dedup(DERM_COHORT_2028_QUESTIONS)

# Remap merged systems (msk/immuno -> msk_immuno; heme/onc -> heme_onc) before sorting
for q in clean_questions:
    q['systemId'] = SYSTEM_REMAP.get(q['systemId'], q['systemId'])

# Sort questions cleanly by system order, then topic, then vignette/rationale richness first
sys_order = {s['id']: i for i, s in enumerate(SYSTEMS)}
clean_questions.sort(key=lambda x: (
    sys_order.get(x['systemId'], 99),
    x['topic'],
    0 if x['rationale'] else 1,
    x['sourceRow']
))

# Reassign clean sequential IDs and strip cohort/program-specific tags for universal healthcare audience
for idx, q in enumerate(clean_questions, 1):
    q['id'] = f"Q{idx:04d}"
    q['cohort'] = ''
    # Clean any cohort/program tags in sourceForm for public JSON
    q['sourceForm'] = 'Clinical Pharmacology Review Bank'
    # Remove any stray PANCE/PA-specific prefix in stems so questions are universal across MD/PharmD/PA/NP
    q['stem'] = re.sub(r'^Clinical vignette\s*\([^)]*style\)\s*:?\s*', '', q['stem'], flags=re.I).strip()
    q['rationale'] = re.sub(r'\s*HOW THIS MATCHES PANCE\s*&\s*USMLE[\s\S]*$', '', q['rationale'], flags=re.I).strip()

# Compute summary counts per system, topic, and wheelClassId
sys_counts = Counter(q['systemId'] for q in clean_questions)
topic_counts = defaultdict(Counter)
class_counts = Counter(q['wheelClassId'] for q in clean_questions)
for q in clean_questions:
    topic_counts[q['systemId']][q['topic']] += 1

for s in SYSTEMS:
    s['count'] = sys_counts.get(s['id'], 0)
    s['topics'] = [
        {'name': t, 'count': c}
        for t, c in sorted(topic_counts[s['id']].items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    for c in s['classes']:
        c['count'] = class_counts.get(c['id'], 0)

output = {
    'meta': {
        'title': 'Clinical Pharmacology Practice Question Bank',
        'author': 'Dr. Khaled Muhsen Hasan, MD, MS, PhD',
        'institution': 'Global Clinical Pharmacology Education — Universal Graduate Healthcare Edition',
        'totalQuestions': len(clean_questions),
        'fromExcel': excel_usable_count,
        'fromAntimicrobialReview2026': added_abx_review,
        'fromLectures': added_lecture_id,
        'fromOneDriveBanks': added_onedrive_banks,
        'fromDermBankPDF': added_derm_2028,
        'withRationale': sum(1 for q in clean_questions if q['rationale']),
        'mcqCount': sum(1 for q in clean_questions if q['type'] == 'mcq'),
        'sataCount': sum(1 for q in clean_questions if q['type'] == 'sata'),
        'generatedAt': '2026-12-27'
    },
    'systems': SYSTEMS,
    'questions': clean_questions
}

with open(f"{OUT_DIR}\\questions.json", 'w', encoding='utf-8') as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

# Also write questions_data.js so opening quiz.html directly via file:// works without CORS restrictions
with open(f"{OUT_DIR}\\questions_data.js", 'w', encoding='utf-8') as f:
    f.write("window.CLINPHARM_QUESTIONS = ")
    json.dump(output, f, ensure_ascii=False)
    f.write(";\n")

audit = {
    'rawDataRows': len(parsed),
    'shiftedRowsNormalized': sum(1 for p in parsed if p['shifted']),
    'duplicatesRemoved': dups_removed,
    'uniqueBeforeValidation': len(unique_list),
    'excludedCount': len(flagged_excluded),
    'usableFromExcel': excel_usable_count,
    'addedFromAntimicrobialReview2026': added_abx_review,
    'addedFromAntifungalAntiviralLectures': added_lecture_id,
    'addedFromOneDriveSpecialtyBanks': added_onedrive_banks,
    'addedFromDermCohort2028PDF': added_derm_2028,
    'rationalesUpgradedFromOneDrive': upgraded_from_onedrive,
    'usableQuestions': len(clean_questions),
    'withRationale': output['meta']['withRationale'],
    'mcqCount': output['meta']['mcqCount'],
    'sataCount': output['meta']['sataCount'],
    'excludedRows': flagged_excluded,
    'recoveredBeyondECount': len(flagged_recovered_beyond_e),
    'recoveredBeyondERows': flagged_recovered_beyond_e,
    'allCorrectOptionsRows': flagged_all_correct,
    'clinicalReviewFlags': flagged_clinical,
    'systemBreakdown': [
        {
            'id': s['id'],
            'name': s['name'],
            'onWheel': s['onWheel'],
            'count': s['count'],
            'topics': s['topics'],
            'classesWithQuestions': [c for c in s['classes'] if c['count'] > 0]
        }
        for s in SYSTEMS
    ]
}

with open(f"{OUT_DIR}\\audit_report.json", 'w', encoding='utf-8') as f:
    json.dump(audit, f, ensure_ascii=False, indent=2)

print("=== BUILD COMPLETE ===")
print(f"Raw data rows:          {audit['rawDataRows']}")
print(f"Shifted rows fixed:     {audit['shiftedRowsNormalized']}")
print(f"Duplicates removed:     {audit['duplicatesRemoved']}")
print(f"Excluded (no answer):   {audit['excludedCount']}")
print(f"Usable clean questions: {audit['usableQuestions']} (MCQ: {audit['mcqCount']}, SATA: {audit['sataCount']}, With Rationale: {audit['withRationale']})")
print(f"Options F-J recovered:  {audit['recoveredBeyondECount']}")
print(f"Clinical review flags:  {len(flagged_clinical)}")
print("\n=== SYSTEM BREAKDOWN ===")
for s in SYSTEMS:
    wtag = "WHEEL" if s['onWheel'] else "BONUS"
    print(f"  [{wtag}] {s['id']:15s} | {s['count']:3d} | {s['name']}")
    for t in s['topics']:
        print(f"        topic: {t['name']} ({t['count']})")
print("\n=== WHEEL CLASS COUNTS (>0) ===")
for s in SYSTEMS:
    if not s['onWheel']:
        continue
    for c in s['classes']:
        if c['count'] > 0:
            print(f"  {s['id']:8s} -> {c['id']:18s} ({c['count']:2d}) | {c['name']}")
