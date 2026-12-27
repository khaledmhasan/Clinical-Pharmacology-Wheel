/* Clinical Pharmacology 10-Unit Certification Engine & Modal (certificates.js)
   - Tracks >= 80% Exam/Study block passing scores for all 10 Certificate Units
   - Pricing: $10 / Unit Certificate -> Earn all 10 & unlock Comprehensive Certificate FREE
   - Live Supabase Cloud Sync (public.unit_certificates) + ready for Stripe Payment Link */
(function () {
  const CERT_STORAGE_KEY = "clinpharm_certificates_v1";
  const PENDING_CHECKOUT_KEY = "clinpharm_pending_checkout_unit_v1";

  // === STRIPE & CERTIFICATE CONFIGURATION ===
  const CONFIG = {
    passingPercent: 80,
    bankPercentRequired: 50,   // Must complete 50% of the unit's full question bank
    requireExamMode: true,     // Must be taken in Exam Mode (no instant answer hints)
    unitPriceUsd: 10,
    // Live $10 Stripe Payment Link (Digital completion certificate for verified unit quiz mastery)
    stripeUnitPaymentLink: "https://buy.stripe.com/eVqcN785fen2fF198O4sE01",
    // Optional: per-unit Stripe Payment Links if you create separate links per unit:
    stripeLinksByUnit: {}
  };

  const UNITS_10 = [
    { id: "ans_foundations", name: "Foundations (PK/PD/PGx) & Autonomic Nervous System", short: "PK/PD & ANS", count: 137 },
    { id: "msk_immuno",      name: "Rheumatology, MSK, Pain & Immunology",               short: "Rheum & Immuno", count: 95 },
    { id: "derm",            name: "Dermatology",                                        short: "Dermatology", count: 62 },
    { id: "cardio",          name: "Cardiology & Lipids",                                short: "Cardiology", count: 154 },
    { id: "resp_eent",       name: "Respiratory, ENT & Ophthalmology",                   short: "Resp & EENT", count: 100 },
    { id: "gi",              name: "GI & Hepatobiliary",                                 short: "GI & Hepatic", count: 47 },
    { id: "heme_onc",        name: "Hematology & Oncology",                              short: "Heme & Onc", count: 80 },
    { id: "endo",            name: "Endocrinology & Reproductive",                       short: "Endocrine", count: 152 },
    { id: "cns",             name: "Central Nervous System & Psychiatry",                short: "CNS & Psych", count: 147 },
    { id: "antimicrobials",  name: "Infectious Disease & Antimicrobials",                short: "Antimicrobials", count: 120 }
  ];

  function getSupabase() {
    const wrap = window.CLINPHARM_SUPABASE;
    return wrap && wrap.ready ? wrap.client : null;
  }

  function getActiveUser() {
    if (window.CLINPHARM_AUTH && typeof window.CLINPHARM_AUTH.getUser === "function") {
      return window.CLINPHARM_AUTH.getUser();
    }
    return null;
  }

  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatDate(d) {
    try {
      const dt = d ? new Date(d) : new Date();
      return dt.toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });
    } catch {
      return new Date().toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });
    }
  }

  function loadCertState() {
    try {
      const raw = JSON.parse(localStorage.getItem(CERT_STORAGE_KEY) || "{}");
      return {
        passed: raw.passed || {},   // unitId -> { score, total, correct, date }
        issued: raw.issued || {}    // unitId -> { certId, score, date, paid }
      };
    } catch {
      return { passed: {}, issued: {} };
    }
  }

  function saveCertState(st) {
    try { localStorage.setItem(CERT_STORAGE_KEY, JSON.stringify(st)); } catch {}
  }

  function makeCertId(unitId) {
    const code = unitId.toUpperCase().replace(/[^A-Z]/g, "").slice(0, 6);
    const rand = Math.random().toString(36).substring(2, 8).toUpperCase();
    return `CP-${new Date().getFullYear()}-${code}-${rand}`;
  }

  function buildCertificateUrl(opts) {
    const u = getActiveUser();
    const p = new URLSearchParams();
    p.set("type", opts.type || "unit");
    p.set("name", opts.name || (u ? u.name : "Healthcare Graduate Learner"));
    p.set("disc", opts.disc || (u ? u.discipline : "Healthcare Graduate Learner"));
    if (opts.unit) p.set("unit", opts.unit);
    p.set("score", String(opts.score || 90));
    p.set("date", opts.date || formatDate());
    p.set("id", opts.certId || makeCertId(opts.unitId || "UNIT"));
    if (opts.preview) p.set("preview", "1");
    return `certificate.html?${p.toString()}`;
  }

  // Push passed unit score to Supabase public.unit_certificates (respects RLS)
  async function syncUnitPassToCloud(unit, pct) {
    const sb = getSupabase();
    const user = getActiveUser();
    if (!sb || !user || user.mode !== "cloud" || !user.id) return;
    try {
      const { data: existing } = await sb
        .from("unit_certificates")
        .select("id, best_score, passed")
        .eq("user_id", user.id)
        .eq("unit_id", unit.id)
        .maybeSingle();

      if (existing) {
        if (pct > existing.best_score || !existing.passed) {
          await sb
            .from("unit_certificates")
            .update({
              best_score: Math.max(pct, existing.best_score || 0),
              passed: true,
              updated_at: new Date().toISOString()
            })
            .eq("id", existing.id);
        }
      } else {
        await sb.from("unit_certificates").insert({
          user_id: user.id,
          unit_id: unit.id,
          unit_name: unit.name,
          best_score: pct,
          passed: true,
          paid: false
        });
      }
    } catch {}
  }

  // Pull passed & paid certificates from Supabase for the currently signed-in learner
  async function syncFromCloud() {
    const sb = getSupabase();
    const user = getActiveUser();
    if (!sb || !user || user.mode !== "cloud" || !user.id) return;
    try {
      const { data, error } = await sb
        .from("unit_certificates")
        .select("unit_id, best_score, passed, paid, certificate_code, issued_at, updated_at")
        .eq("user_id", user.id);
      if (error || !Array.isArray(data)) return;

      const st = loadCertState();
      data.forEach((row) => {
        if (row.passed) {
          const prev = st.passed[row.unit_id];
          if (!prev || row.best_score >= prev.score) {
            st.passed[row.unit_id] = {
              score: row.best_score,
              date: formatDate(row.updated_at)
            };
          }
        }
        if (row.paid) {
          st.issued[row.unit_id] = {
            certId: row.certificate_code || makeCertId(row.unit_id),
            score: row.best_score || 90,
            date: formatDate(row.issued_at || row.updated_at),
            paid: true
          };
        }
      });
      saveCertState(st);
      updateCertHeaderButton();
      const bd = document.getElementById("cp-cert-backdrop");
      if (bd && bd.classList.contains("open")) renderCertModal();
    } catch {}
  }

  function getRequiredQuestionCount(unitId) {
    const unit = UNITS_10.find(u => u.id === unitId);
    if (!unit) return 25;
    return Math.ceil((unit.count * CONFIG.bankPercentRequired) / 100);
  }

  // Public API called by quiz.html when a block finishes
  function recordUnitAttempt(unitId, correct, total, mode) {
    const unit = UNITS_10.find(u => u.id === unitId);
    if (!unit || !total) return { eligible: false };
    const reqQs = getRequiredQuestionCount(unitId);
    const pct = Math.round((correct / total) * 100);
    const modeOk = !CONFIG.requireExamMode || mode === "exam";
    const countOk = total >= reqQs;
    const scoreOk = pct >= CONFIG.passingPercent;
    const qualified = modeOk && countOk && scoreOk;
    const st = loadCertState();
    const prev = st.passed[unitId];
    if (qualified && (!prev || pct >= prev.score)) {
      st.passed[unitId] = {
        score: pct,
        correct,
        total,
        mode,
        date: formatDate()
      };
      saveCertState(st);
      updateCertHeaderButton();
    }
    if (qualified) {
      syncUnitPassToCloud(unit, pct);
    }
    return {
      eligible: qualified,
      pct,
      unit,
      alreadyIssued: Boolean(st.issued[unitId]),
      requiredQuestions: reqQs,
      needExamMode: !modeOk,
      needMoreQuestions: !countOk,
      passingPercent: CONFIG.passingPercent,
      bankPercentRequired: CONFIG.bankPercentRequired
    };
  }

  function issueUnitCertificate(unitId) {
    const st = loadCertState();
    const passInfo = st.passed[unitId];
    const unit = UNITS_10.find(u => u.id === unitId);
    if (!unit) return null;

    const user = getActiveUser();
    const stripeLink = CONFIG.stripeLinksByUnit[unitId] || CONFIG.stripeUnitPaymentLink;

    // Require account sign-in before paid Stripe checkout so the payment maps to their cloud record
    if (stripeLink && !st.issued[unitId]) {
      if (!user && window.CLINPHARM_AUTH) {
        window.CLINPHARM_AUTH.openModal("signup");
        return null;
      }
      try { localStorage.setItem(PENDING_CHECKOUT_KEY, unitId); } catch {}
      const sep = stripeLink.includes("?") ? "&" : "?";
      const refId = user && user.id ? `${user.id}__${unitId}` : unitId;
      const emailPart = user && user.email ? `prefilled_email=${encodeURIComponent(user.email)}&` : "";
      window.open(`${stripeLink}${sep}${emailPart}client_reference_id=${encodeURIComponent(refId)}`, "_blank", "noopener,noreferrer");
      return null;
    }

    // Preview / local mode before Stripe Payment Link is pasted
    if (!st.issued[unitId]) {
      st.issued[unitId] = {
        certId: makeCertId(unitId),
        score: passInfo ? passInfo.score : 90,
        date: (passInfo && passInfo.date) || formatDate()
      };
      saveCertState(st);
      updateCertHeaderButton();
    }
    const rec = st.issued[unitId];
    const url = buildCertificateUrl({
      type: "unit",
      unitId,
      unit: unit.name,
      score: rec.score,
      date: rec.date,
      certId: rec.certId,
      preview: !stripeLink && !rec.paid
    });
    window.open(url, "_blank", "noopener,noreferrer");
    return rec;
  }

  function injectStyles() {
    if (document.getElementById("cp-cert-styles")) return;
    const style = document.createElement("style");
    style.id = "cp-cert-styles";
    style.textContent = `
      .btn-cert-hero {
        background: rgba(250, 204, 21, 0.22);
        color: #fef08a;
        border: 1.5px solid rgba(253, 224, 71, 0.65);
        font-weight: 800;
        cursor: pointer;
      }
      .btn-cert-hero:hover { background: #fde047; color: #451a03; }
      .cp-cert-backdrop {
        position: fixed; inset: 0; z-index: 9998;
        background: rgba(15, 23, 42, 0.65);
        backdrop-filter: blur(3px);
        display: none; align-items: center; justify-content: center;
        padding: 16px;
      }
      .cp-cert-backdrop.open { display: flex; }
      .cp-cert-modal {
        width: 100%; max-width: 720px; max-height: 90vh;
        display: flex; flex-direction: column;
        background: var(--ui-surface, #ffffff);
        color: var(--ui-text, #1e293b);
        border: 1px solid var(--ui-border, #cbd5e1);
        border-radius: 16px;
        box-shadow: 0 22px 55px rgba(0,0,0,0.4);
        overflow: hidden;
        font-family: inherit;
      }
      .cp-cert-head {
        background: linear-gradient(135deg, #0f2942 0%, #6e1e2b 100%);
        color: #fff;
        padding: 16px 20px;
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
      }
      .cp-cert-head h2 { margin: 0; font-size: 18px; font-weight: 800; }
      .cp-cert-head p { margin: 3px 0 0; font-size: 12.5px; color: #fde68a; }
      .cp-cert-body { padding: 16px 20px 20px; overflow-y: auto; }
      .cp-cert-summary {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
        padding: 12px 14px; border-radius: 12px;
        background: var(--ui-surface-alt, #f8fafc);
        border: 1px solid var(--ui-border, #cbd5e1);
        margin-bottom: 14px;
      }
      .cp-cert-list { display: grid; gap: 8px; }
      .cp-cert-row {
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
        padding: 10px 12px; border-radius: 10px;
        border: 1px solid var(--ui-border, #cbd5e1);
        background: var(--ui-surface-alt, #f8fafc);
      }
      .cp-cert-row.earned { border-color: #16a34a; }
      .cp-cert-unit-title { font-size: 13.5px; font-weight: 800; }
      .cp-cert-unit-sub { font-size: 11.8px; color: var(--ui-muted, #475569); }
      .cp-cbtn {
        padding: 6px 11px; border-radius: 8px; font-size: 12px; font-weight: 800;
        cursor: pointer; text-decoration: none; border: 1px solid var(--ui-border, #cbd5e1);
        background: var(--ui-surface, #fff); color: var(--ui-text, #1e293b);
        display: inline-flex; align-items: center; gap: 5px;
      }
      .cp-cbtn-gold { background: #b45309; color: #fff; border-color: #b45309; }
      .cp-cbtn-green { background: #15803d; color: #fff; border-color: #15803d; }
      .cp-cbtn-navy { background: #1f3a5f; color: #fff; border-color: #1f3a5f; }
      .cp-comp-box {
        margin-top: 14px; padding: 14px 16px; border-radius: 12px;
        background: linear-gradient(135deg, rgba(15,41,66,0.08) 0%, rgba(197,155,39,0.14) 100%);
        border: 1.5px solid #c59b27;
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
      }
    `;
    document.head.appendChild(style);
  }

  function ensureModal() {
    let bd = document.getElementById("cp-cert-backdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "cp-cert-backdrop";
    bd.className = "cp-cert-backdrop";
    bd.innerHTML = `<div class="cp-cert-modal" role="dialog" aria-modal="true">
      <div class="cp-cert-head">
        <div>
          <h2>🎓 Certificates of Completion</h2>
          <p>Signed by Dr. Khaled Muhsen Hasan, MD, MS, PhD • $10 / Unit • All 10 Units = Comprehensive Certificate FREE</p>
        </div>
        <button class="cp-auth-close" id="cp-cert-close" aria-label="Close" style="background:rgba(255,255,255,0.16);color:#fff;border:1px solid rgba(255,255,255,0.3);border-radius:8px;width:30px;height:30px;font-size:16px;font-weight:700;cursor:pointer;">✕</button>
      </div>
      <div class="cp-cert-body" id="cp-cert-body"></div>
    </div>`;
    bd.addEventListener("click", (e) => { if (e.target === bd) bd.classList.remove("open"); });
    document.body.appendChild(bd);
    document.getElementById("cp-cert-close").onclick = () => bd.classList.remove("open");
    return bd;
  }

  function renderCertModal() {
    const body = document.getElementById("cp-cert-body");
    if (!body) return;
    const st = loadCertState();
    const user = getActiveUser();
    const earnedCount = UNITS_10.filter(u => st.issued[u.id]).length;
    const passedCount = UNITS_10.filter(u => st.passed[u.id]).length;

    const sampleUnitUrl = buildCertificateUrl({
      type: "unit",
      unitId: "cardio",
      unit: "Cardiology & Lipids",
      score: 94,
      preview: true
    });
    const sampleCompUrl = buildCertificateUrl({
      type: "comprehensive",
      unitId: "ALL10",
      score: 92,
      preview: true
    });

    const rowsHtml = UNITS_10.map((u, idx) => {
      const p = st.passed[u.id];
      const iss = st.issued[u.id];
      const reqQs = getRequiredQuestionCount(u.id);
      let statusTxt = `Exam Mode: ${reqQs} Qs (50% of ${u.count}-Q bank) • Passing ≥${CONFIG.passingPercent}%`;
      let actionHtml = `<a class="cp-cbtn cp-cbtn-navy" href="quiz.html?system=${encodeURIComponent(u.id)}&cert=1">🎓 Start ${reqQs}-Q Exam →</a>`;
      if (iss) {
        statusTxt = `✓ Certificate Earned (${iss.score}% • ${iss.date})`;
        const url = buildCertificateUrl({ type: "unit", unitId: u.id, unit: u.name, score: iss.score, date: iss.date, certId: iss.certId });
        actionHtml = `<a class="cp-cbtn cp-cbtn-green" href="${url}" target="_blank" rel="noopener">🖨 Download PDF</a>`;
      } else if (p) {
        statusTxt = `★ Passed Exam (${p.score}% on ${p.date}) — Ready to Claim`;
        const lbl = CONFIG.stripeUnitPaymentLink ? `Unlock Certificate ($${CONFIG.unitPriceUsd})` : `Preview Certificate ($${CONFIG.unitPriceUsd} Tier)`;
        actionHtml = `<button class="cp-cbtn cp-cbtn-gold" onclick="window.CLINPHARM_CERTS.issueUnit('${u.id}')">🎓 ${lbl}</button>`;
      }
      return `<div class="cp-cert-row ${iss ? "earned" : ""}">
        <div>
          <div class="cp-cert-unit-title">${idx + 1}. ${esc(u.name)}</div>
          <div class="cp-cert-unit-sub">${esc(statusTxt)}</div>
        </div>
        <div>${actionHtml}</div>
      </div>`;
    }).join("");

    const allTenEarned = earnedCount === UNITS_10.length;
    let compAction = `<a class="cp-cbtn" href="${sampleCompUrl}" target="_blank" rel="noopener">👁 Preview Sample Certificate</a>`;
    if (allTenEarned) {
      const avg = Math.round(UNITS_10.reduce((sum, u) => sum + (st.issued[u.id]?.score || 90), 0) / UNITS_10.length);
      const compUrl = buildCertificateUrl({ type: "comprehensive", unitId: "ALL10", score: avg, certId: makeCertId("COMP10") });
      compAction = `<a class="cp-cbtn cp-cbtn-green" href="${compUrl}" target="_blank" rel="noopener">🏆 Download FREE Comprehensive PDF</a>`;
    }

    body.innerHTML = `
      <div class="cp-cert-summary">
        <div>
          <div style="font-size:14px;font-weight:800;">
            ${user
              ? `Learner: ${esc(user.name)} (${esc(user.discipline)}) ${user.mode === "cloud" ? "• ☁️ Cloud Synced" : ""}`
              : `Sign in to save your unit scores &amp; put your full name on certificates.`}
          </div>
          <div style="font-size:12.5px;color:var(--ui-muted,#475569);margin-top:2px;">
            Units Passed (≥80%): <strong>${passedCount} / 10</strong> &nbsp;•&nbsp; Unit Certificates Earned: <strong>${earnedCount} / 10</strong>
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          ${!user && window.CLINPHARM_AUTH ? `<button class="cp-cbtn cp-cbtn-navy" onclick="window.CLINPHARM_AUTH.openModal('signup')">👤 Sign In / Sign Up</button>` : ""}
          <a class="cp-cbtn" href="${sampleUnitUrl}" target="_blank" rel="noopener">👁 Preview Unit Certificate</a>
        </div>
      </div>
      <div class="cp-cert-list">${rowsHtml}</div>
      <div class="cp-comp-box">
        <div>
          <div style="font-size:15px;font-weight:900;color:#0f2942;">🏆 Comprehensive Certificate of Completion (All 10 Units)</div>
          <div style="font-size:12.5px;color:#475569;margin-top:2px;">
            ${allTenEarned
              ? "Unlocked! You earned all 10 individual unit certificates — claim your signed Comprehensive Certificate FREE."
              : `Earn all 10 individual unit certificates ($10 each) to automatically unlock the Comprehensive Certificate FREE (${earnedCount}/10 earned).`}
          </div>
        </div>
        <div>${compAction}</div>
      </div>`;
  }

  function openCertModal() {
    const bd = ensureModal();
    renderCertModal();
    bd.classList.add("open");
    syncFromCloud();
  }

  function updateCertHeaderButton() {
    const btn = document.getElementById("cp-cert-btn");
    if (!btn) return;
    const st = loadCertState();
    const earned = UNITS_10.filter(u => st.issued[u.id]).length;
    btn.textContent = earned > 0 ? `🎓 Certificates (${earned}/10)` : "🎓 Certificates";
  }

  function handlePaymentReturn() {
    try {
      const params = new URLSearchParams(location.search);
      if (params.get("payment") !== "success") return;
      const pendingUnitId = localStorage.getItem(PENDING_CHECKOUT_KEY);
      if (pendingUnitId) {
        const st = loadCertState();
        const passInfo = st.passed[pendingUnitId];
        if (!st.issued[pendingUnitId]) {
          st.issued[pendingUnitId] = {
            certId: makeCertId(pendingUnitId),
            score: passInfo ? passInfo.score : 90,
            date: (passInfo && passInfo.date) || formatDate(),
            paid: true
          };
          saveCertState(st);
          updateCertHeaderButton();
        }
        localStorage.removeItem(PENDING_CHECKOUT_KEY);
      }
      // Clean ?payment=success from URL bar without losing other params
      params.delete("payment");
      const cleanQs = params.toString();
      const nextUrl = cleanQs ? `${location.pathname}?${cleanQs}` : location.pathname;
      try { history.replaceState(null, "", nextUrl); } catch {}
      setTimeout(() => {
        openCertModal();
        const body = document.getElementById("cp-cert-body");
        if (body) {
          const note = document.createElement("div");
          note.style.cssText = "margin-bottom:12px;padding:10px 14px;border-radius:10px;background:#ecfdf5;border:1.5px solid #16a34a;color:#14532d;font-size:13px;font-weight:700;";
          note.textContent = "✓ Payment confirmed! Your signed Certificate of Completion is unlocked below — click Download PDF to save or print it.";
          body.insertBefore(note, body.firstChild);
        }
      }, 250);
    } catch {}
  }

  function initCertUI() {
    injectStyles();
    const actions = document.querySelector(".hero-actions");
    if (!actions) return;
    if (!document.getElementById("cp-cert-btn")) {
      const btn = document.createElement("button");
      btn.id = "cp-cert-btn";
      btn.type = "button";
      btn.className = "btn btn-cert-hero";
      btn.title = "View Your 10-Unit Certificate Progress & Download Signed Certificates";
      btn.onclick = openCertModal;
      const authBtn = document.getElementById("cp-auth-btn");
      if (authBtn) actions.insertBefore(btn, authBtn);
      else actions.appendChild(btn);
    }
    updateCertHeaderButton();
    if (window.CLINPHARM_AUTH && typeof window.CLINPHARM_AUTH.onChange === "function") {
      window.CLINPHARM_AUTH.onChange((user) => {
        if (user && user.mode === "cloud") syncFromCloud();
        else {
          const bd = document.getElementById("cp-cert-backdrop");
          if (bd && bd.classList.contains("open")) renderCertModal();
        }
      });
    }
    syncFromCloud();
    handlePaymentReturn();
  }

  window.CLINPHARM_CERTS = {
    CONFIG,
    UNITS_10,
    getRequiredQuestionCount,
    openModal: openCertModal,
    recordUnitAttempt,
    syncFromCloud,
    issueUnit: (unitId) => { issueUnitCertificate(unitId); renderCertModal(); },
    buildCertificateUrl
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initCertUI);
  } else {
    initCertUI();
  }
})();
