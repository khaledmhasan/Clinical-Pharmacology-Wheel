/* Shared Universal Account UI (Sign In / Create Account / Forgot Password / Profile / Sign Out)
   Syncs seamlessly between index.html (Drug Wheel) and quiz.html (Practice Quiz Bank).
   Powered by live Supabase Auth + public.profiles with graceful offline browser fallback. */
(function () {
  const USERS_KEY = "clinpharm_users_v1";
  const SESSION_KEY = "clinpharm_active_user_v1";
  const PROGRESS_KEY = "drhasan_pharm_quiz_progress_v1";

  const sbWrap = window.CLINPHARM_SUPABASE || {};
  const sb = sbWrap.ready ? sbWrap.client : null;

  let cloudUser = null; // { id, name, email, discipline, mode: "cloud" }
  let modalMode = "signin"; // "signin" | "signup" | "reset" | "update_password"
  const listeners = [];

  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function simpleHash(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return "h_" + (h >>> 0).toString(16);
  }

  function getLocalUsers() {
    try { return JSON.parse(localStorage.getItem(USERS_KEY) || "{}"); } catch { return {}; }
  }
  function saveLocalUsers(u) {
    try { localStorage.setItem(USERS_KEY, JSON.stringify(u)); } catch {}
  }
  function getLocalActiveUser() {
    try {
      const email = localStorage.getItem(SESSION_KEY);
      if (!email) return null;
      const users = getLocalUsers();
      return users[email] ? { ...users[email], mode: "local" } : null;
    } catch { return null; }
  }
  function setLocalActiveEmail(email) {
    try {
      if (email) localStorage.setItem(SESSION_KEY, email);
      else localStorage.removeItem(SESSION_KEY);
    } catch {}
  }

  function getActiveUser() {
    if (sb) return cloudUser;
    return getLocalActiveUser();
  }

  function notifyListeners() {
    const u = getActiveUser();
    listeners.forEach((fn) => {
      try { fn(u); } catch {}
    });
  }

  function getQuizStats() {
    try {
      const h = JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}");
      return {
        mastered: Array.isArray(h.mastered) ? h.mastered.length : 0,
        missed: Array.isArray(h.missed) ? h.missed.length : 0
      };
    } catch { return { mastered: 0, missed: 0 }; }
  }

  function getRedirectUrl() {
    try {
      if (location.protocol === "http:" || location.protocol === "https:") {
        return location.origin + location.pathname;
      }
    } catch {}
    return sbWrap.siteUrl || "https://khaledmhasan.github.io/Clinical-Pharmacology-Wheel/";
  }

  async function hydrateCloudUser(authUser) {
    if (!sb || !authUser) {
      cloudUser = null;
      updateHeaderButton();
      notifyListeners();
      return null;
    }
    const meta = authUser.user_metadata || {};
    let fullName = meta.full_name || (authUser.email ? authUser.email.split("@")[0] : "Learner");
    let discipline = meta.discipline || "Healthcare Graduate Learner";

    try {
      const { data: prof } = await sb
        .from("profiles")
        .select("full_name, discipline, email")
        .eq("id", authUser.id)
        .maybeSingle();
      if (prof) {
        if (prof.full_name) fullName = prof.full_name;
        if (prof.discipline) discipline = prof.discipline;
      } else {
        // Ensure profile row exists if user signed up before trigger was added
        await sb.from("profiles").upsert({
          id: authUser.id,
          full_name: fullName,
          email: authUser.email || "",
          discipline: discipline
        }, { onConflict: "id" });
      }
    } catch {}

    cloudUser = {
      id: authUser.id,
      name: fullName,
      email: authUser.email || "",
      discipline: discipline,
      mode: "cloud"
    };
    updateHeaderButton();
    notifyListeners();
    return cloudUser;
  }

  function injectStyles() {
    if (document.getElementById("cp-auth-styles")) return;
    const style = document.createElement("style");
    style.id = "cp-auth-styles";
    style.textContent = `
      .btn-auth-hero {
        background: rgba(255, 255, 255, 0.16);
        color: #ffffff;
        border: 1.5px solid rgba(255, 255, 255, 0.52);
        font-weight: 700;
        cursor: pointer;
      }
      .btn-auth-hero:hover { background: #ffffff; color: #6e1e2b; }
      .btn-auth-hero.signed-in {
        background: #fef3c7;
        color: #78350f;
        border-color: #fde68a;
        font-weight: 800;
      }
      .btn-auth-hero.signed-in:hover { background: #fde68a; color: #451a03; }
      .cp-auth-backdrop {
        position: fixed; inset: 0; z-index: 9999;
        background: rgba(15, 23, 42, 0.62);
        backdrop-filter: blur(3px);
        display: none; align-items: center; justify-content: center;
        padding: 16px;
      }
      .cp-auth-backdrop.open { display: flex; }
      .cp-auth-modal {
        width: 100%; max-width: 440px;
        background: var(--ui-surface, #ffffff);
        color: var(--ui-text, #1e293b);
        border: 1px solid var(--ui-border, #cbd5e1);
        border-radius: 16px;
        box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
        overflow: hidden;
        font-family: inherit;
      }
      .cp-auth-head {
        background: linear-gradient(135deg, #7d2231 0%, #52131e 100%);
        color: #ffffff;
        padding: 16px 20px;
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
      }
      .cp-auth-head h2 { margin: 0; font-size: 17px; font-weight: 800; }
      .cp-auth-head p { margin: 2px 0 0; font-size: 12px; color: #fde68a; }
      .cp-auth-close {
        background: rgba(255,255,255,0.16); color: #fff; border: 1px solid rgba(255,255,255,0.3);
        border-radius: 8px; width: 30px; height: 30px; font-size: 16px; font-weight: 700;
        cursor: pointer; display: inline-flex; align-items: center; justify-content: center;
      }
      .cp-auth-close:hover { background: rgba(255,255,255,0.28); }
      .cp-auth-body { padding: 18px 20px 20px; }
      .cp-auth-tabs {
        display: grid; grid-template-columns: 1fr 1fr; gap: 6px;
        background: var(--ui-surface-alt, #f8fafc);
        border: 1px solid var(--ui-border, #cbd5e1);
        border-radius: 10px; padding: 4px; margin-bottom: 14px;
      }
      .cp-auth-tab {
        border: none; background: transparent; color: var(--ui-muted, #475569);
        padding: 8px; border-radius: 7px; font-size: 13px; font-weight: 700; cursor: pointer;
      }
      .cp-auth-tab.active {
        background: #1f3a5f; color: #ffffff;
      }
      .cp-auth-field { margin-bottom: 11px; }
      .cp-auth-field label {
        display: block; font-size: 12px; font-weight: 700;
        color: var(--ui-muted, #475569); margin-bottom: 4px;
      }
      .cp-auth-field input, .cp-auth-field select {
        width: 100%; padding: 9px 11px; border-radius: 9px;
        border: 1.5px solid var(--ui-border, #cbd5e1);
        background: var(--ui-surface-alt, #f8fafc);
        color: var(--ui-text, #1e293b);
        font-size: 13.5px; outline: none; box-sizing: border-box;
      }
      .cp-auth-field input:focus, .cp-auth-field select:focus {
        border-color: #6e1e2b;
      }
      .cp-auth-submit {
        width: 100%; padding: 10px 14px; border-radius: 10px; border: none;
        background: linear-gradient(135deg, #7d2231 0%, #52131e 100%);
        color: #ffffff; font-size: 14px; font-weight: 800; cursor: pointer; margin-top: 4px;
      }
      .cp-auth-submit:hover { filter: brightness(1.08); }
      .cp-auth-submit:disabled { opacity: 0.65; cursor: wait; }
      .cp-auth-msg {
        margin-top: 10px; padding: 8px 10px; border-radius: 8px; font-size: 12.5px; font-weight: 600;
        display: none; line-height: 1.45;
      }
      .cp-auth-msg.err { display: block; background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; }
      .cp-auth-msg.ok  { display: block; background: #ecfdf5; color: #14532d; border: 1px solid #86efac; }
      .cp-auth-note {
        margin-top: 12px; font-size: 11.5px; color: var(--ui-muted, #475569);
        line-height: 1.45; text-align: center;
      }
      .cp-sync-pill {
        display: inline-block; margin-top: 6px; padding: 2px 8px; border-radius: 999px;
        font-size: 11px; font-weight: 700; background: #ecfdf5; color: #14532d; border: 1px solid #86efac;
      }
      .cp-forgot-row {
        display: flex; justify-content: flex-end; margin: -4px 0 10px;
      }
      .cp-link-btn {
        background: none; border: none; padding: 0; color: #6e1e2b;
        font-size: 12.5px; font-weight: 700; cursor: pointer; text-decoration: underline;
      }
      body.dark .cp-link-btn { color: #fde68a; }
      .cp-profile-card {
        background: var(--ui-surface-alt, #f8fafc);
        border: 1px solid var(--ui-border, #cbd5e1);
        border-radius: 12px; padding: 14px; margin-bottom: 14px;
      }
      .cp-profile-name { font-size: 17px; font-weight: 800; margin: 0 0 2px; }
      .cp-profile-meta { font-size: 12.5px; color: var(--ui-muted, #475569); margin: 0; }
      .cp-profile-stats {
        display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px;
      }
      .cp-stat-box {
        background: var(--ui-surface-alt, #f8fafc);
        border: 1px solid var(--ui-border, #cbd5e1);
        border-radius: 10px; padding: 10px; text-align: center;
      }
      .cp-stat-val { font-size: 20px; font-weight: 800; color: #1e6b47; }
      .cp-stat-lbl { font-size: 11.5px; font-weight: 700; color: var(--ui-muted, #475569); }
      .cp-auth-actions-row { display: flex; gap: 8px; }
      .cp-btn-logout {
        flex: 1; padding: 9px 12px; border-radius: 9px;
        border: 1.5px solid #dc2626; background: transparent; color: #dc2626;
        font-size: 13px; font-weight: 800; cursor: pointer;
      }
      .cp-btn-logout:hover { background: #fef2f2; }
    `;
    document.head.appendChild(style);
  }

  function ensureModal() {
    let bd = document.getElementById("cp-auth-backdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "cp-auth-backdrop";
    bd.className = "cp-auth-backdrop";
    bd.innerHTML = `<div class="cp-auth-modal" role="dialog" aria-modal="true" aria-labelledby="cp-auth-title">
      <div class="cp-auth-head">
        <div>
          <h2 id="cp-auth-title">Learner Account</h2>
          <p>Clinical Pharmacology • Dr. Khaled Muhsen Hasan</p>
        </div>
        <button class="cp-auth-close" id="cp-auth-close" aria-label="Close">✕</button>
      </div>
      <div class="cp-auth-body" id="cp-auth-body"></div>
    </div>`;
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    document.body.appendChild(bd);
    document.getElementById("cp-auth-close").onclick = closeModal;
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && bd.classList.contains("open")) closeModal();
    });
    return bd;
  }

  function closeModal() {
    const bd = document.getElementById("cp-auth-backdrop");
    if (bd) bd.classList.remove("open");
  }

  function renderModalBody() {
    const body = document.getElementById("cp-auth-body");
    const title = document.getElementById("cp-auth-title");
    if (!body) return;
    const user = getActiveUser();

    // Password recovery completion screen (after clicking email reset link)
    if (modalMode === "update_password" && sb) {
      title.textContent = "Set Your New Password";
      body.innerHTML = `
        <form id="cp-update-pass-form">
          <div class="cp-auth-field">
            <label for="cp-new-pass">New Password (minimum 6 characters)</label>
            <input id="cp-new-pass" type="password" required minlength="6" placeholder="Enter new password" />
          </div>
          <div class="cp-auth-field">
            <label for="cp-new-pass2">Confirm New Password</label>
            <input id="cp-new-pass2" type="password" required minlength="6" placeholder="Re-enter new password" />
          </div>
          <button type="submit" class="cp-auth-submit" id="cp-update-pass-btn">Save New Password</button>
          <div class="cp-auth-msg" id="cp-auth-msg"></div>
        </form>`;
      document.getElementById("cp-update-pass-form").onsubmit = async (e) => {
        e.preventDefault();
        const p1 = document.getElementById("cp-new-pass").value;
        const p2 = document.getElementById("cp-new-pass2").value;
        const msg = document.getElementById("cp-auth-msg");
        const btn = document.getElementById("cp-update-pass-btn");
        if (p1 !== p2) {
          msg.className = "cp-auth-msg err";
          msg.textContent = "Passwords do not match. Please try again.";
          return;
        }
        btn.disabled = true;
        const { error } = await sb.auth.updateUser({ password: p1 });
        btn.disabled = false;
        if (error) {
          msg.className = "cp-auth-msg err";
          msg.textContent = error.message;
          return;
        }
        msg.className = "cp-auth-msg ok";
        msg.textContent = "Password updated successfully! You are now signed in.";
        modalMode = "signin";
        setTimeout(() => renderModalBody(), 800);
      };
      return;
    }

    if (user) {
      title.textContent = "Your Account & Progress";
      const st = getQuizStats();
      body.innerHTML = `
        <div class="cp-profile-card">
          <div class="cp-profile-name">👤 ${esc(user.name)}</div>
          <div class="cp-profile-meta">${esc(user.email)}</div>
          <div class="cp-profile-meta" style="margin-top:4px;font-weight:700;">${esc(user.discipline || "Healthcare Graduate Learner")}</div>
          <span class="cp-sync-pill">${user.mode === "cloud" ? "☁️ Global Cloud Account Active" : "💾 Local Browser Mode"}</span>
        </div>
        <div class="cp-profile-stats">
          <div class="cp-stat-box">
            <div class="cp-stat-val">${st.mastered}</div>
            <div class="cp-stat-lbl">Questions Mastered</div>
          </div>
          <div class="cp-stat-box">
            <div class="cp-stat-val" style="color:#d97706;">${st.missed}</div>
            <div class="cp-stat-lbl">To Review</div>
          </div>
        </div>
        <div class="cp-auth-actions-row">
          <a class="cp-auth-submit" style="text-align:center;text-decoration:none;flex:1.4;margin-top:0;" href="quiz.html">Continue Practice →</a>
          <button class="cp-btn-logout" id="cp-do-logout">Sign Out</button>
        </div>
        <div class="cp-auth-note">
          ${user.mode === "cloud"
            ? "Your registration, passed units, and earned certificates sync automatically across all devices."
            : "Your profile and mastery progress are saved on this browser."}
        </div>`;
      document.getElementById("cp-do-logout").onclick = async () => {
        if (sb) {
          try { await sb.auth.signOut(); } catch {}
          cloudUser = null;
        } else {
          setLocalActiveEmail(null);
        }
        updateHeaderButton();
        notifyListeners();
        closeModal();
      };
      return;
    }

    if (modalMode === "reset") {
      title.textContent = "Reset Password / Account Recovery";
      body.innerHTML = sb ? `
        <form id="cp-reset-form">
          <div class="cp-auth-field">
            <label for="cp-reset-email">Registered Email Address</label>
            <input id="cp-reset-email" type="email" required placeholder="you@example.com" />
          </div>
          <button type="submit" class="cp-auth-submit" id="cp-reset-btn">Send Password Reset Email</button>
          <div class="cp-auth-msg" id="cp-auth-msg"></div>
        </form>
        <div style="text-align:center;margin-top:12px;">
          <button type="button" class="cp-link-btn" id="cp-back-signin">← Back to Sign In</button>
        </div>
        <div class="cp-auth-note">
          We will email a secure one-click recovery link to reset your password and access your certificates on any device.
        </div>` : `
        <form id="cp-reset-form">
          <div class="cp-auth-field">
            <label for="cp-reset-email">Registered Email Address</label>
            <input id="cp-reset-email" type="email" required placeholder="you@example.com" />
          </div>
          <div class="cp-auth-field">
            <label for="cp-reset-pass">New Password</label>
            <input id="cp-reset-pass" type="password" required minlength="6" placeholder="Enter new password (min 6 chars)" />
          </div>
          <button type="submit" class="cp-auth-submit">Reset Password &amp; Sign In</button>
          <div class="cp-auth-msg" id="cp-auth-msg"></div>
        </form>
        <div style="text-align:center;margin-top:12px;">
          <button type="button" class="cp-link-btn" id="cp-back-signin">← Back to Sign In</button>
        </div>`;

      document.getElementById("cp-back-signin").onclick = () => { modalMode = "signin"; renderModalBody(); };
      document.getElementById("cp-reset-form").onsubmit = async (e) => {
        e.preventDefault();
        const email = document.getElementById("cp-reset-email").value.trim().toLowerCase();
        const msg = document.getElementById("cp-auth-msg");
        if (sb) {
          const btn = document.getElementById("cp-reset-btn");
          btn.disabled = true;
          const { error } = await sb.auth.resetPasswordForEmail(email, { redirectTo: getRedirectUrl() });
          btn.disabled = false;
          if (error) {
            msg.className = "cp-auth-msg err";
            msg.textContent = error.message;
            return;
          }
          msg.className = "cp-auth-msg ok";
          msg.textContent = "Password reset link sent! Check your email inbox (and spam folder) and click the link to choose a new password.";
          return;
        }
        const newPass = document.getElementById("cp-reset-pass").value;
        const users = getLocalUsers();
        if (!users[email]) {
          msg.className = "cp-auth-msg err";
          msg.textContent = "No account found for that email on this browser. Switch to Create Account to register.";
          return;
        }
        users[email].passHash = simpleHash(email + ":" + newPass);
        saveLocalUsers(users);
        setLocalActiveEmail(email);
        updateHeaderButton();
        notifyListeners();
        msg.className = "cp-auth-msg ok";
        msg.textContent = "Password updated! Signing you in...";
        setTimeout(() => renderModalBody(), 650);
      };
      return;
    }

    title.textContent = modalMode === "signup" ? "Create Free Account" : "Sign In";
    body.innerHTML = `
      <div class="cp-auth-tabs">
        <button class="cp-auth-tab ${modalMode === "signin" ? "active" : ""}" id="cp-tab-signin">Sign In</button>
        <button class="cp-auth-tab ${modalMode === "signup" ? "active" : ""}" id="cp-tab-signup">Create Account</button>
      </div>
      <form id="cp-auth-form">
        ${modalMode === "signup" ? `
          <div class="cp-auth-field">
            <label for="cp-name">Full Name (as shown on your certificates)</label>
            <input id="cp-name" type="text" required placeholder="e.g., Jane Doe" />
          </div>
          <div class="cp-auth-field">
            <label for="cp-disc">Healthcare Discipline</label>
            <select id="cp-disc">
              <option value="Medicine (MD / DO)">Medicine (MD / DO)</option>
              <option value="Pharmacy (PharmD)">Pharmacy (PharmD)</option>
              <option value="Physician Assistant (PA)">Physician Assistant (PA)</option>
              <option value="Nursing (NP / RN / DNP)">Nursing (NP / RN / DNP)</option>
              <option value="Dentistry / Podiatry / Optometry">Dentistry / Podiatry / Optometry</option>
              <option value="Graduate Biomedical / Health Sciences">Graduate Biomedical / Health Sciences</option>
              <option value="Clinician / Educator">Clinician / Educator</option>
            </select>
          </div>` : ""}
        <div class="cp-auth-field">
          <label for="cp-email">Email Address</label>
          <input id="cp-email" type="email" required placeholder="you@example.com" />
        </div>
        <div class="cp-auth-field">
          <label for="cp-pass">Password</label>
          <input id="cp-pass" type="password" required minlength="6" placeholder="Minimum 6 characters" />
        </div>
        ${modalMode === "signin" ? `<div class="cp-forgot-row"><button type="button" class="cp-link-btn" id="cp-forgot-btn">Forgot password?</button></div>` : ""}
        <button type="submit" class="cp-auth-submit" id="cp-auth-submit-btn">
          ${modalMode === "signup" ? "Create Free Account" : "Sign In"}
        </button>
        <div class="cp-auth-msg" id="cp-auth-msg"></div>
      </form>
      <div class="cp-auth-note">
        ${sb
          ? "100% free for all healthcare learners worldwide. Secured with encrypted cloud sync for your 10-Unit Certificates."
          : "100% free for all healthcare learners worldwide. Currently running in offline browser mode."}
      </div>`;

    document.getElementById("cp-tab-signin").onclick = () => { modalMode = "signin"; renderModalBody(); };
    document.getElementById("cp-tab-signup").onclick = () => { modalMode = "signup"; renderModalBody(); };
    const fg = document.getElementById("cp-forgot-btn");
    if (fg) fg.onclick = () => { modalMode = "reset"; renderModalBody(); };

    document.getElementById("cp-auth-form").onsubmit = async (e) => {
      e.preventDefault();
      const email = document.getElementById("cp-email").value.trim().toLowerCase();
      const pass = document.getElementById("cp-pass").value;
      const msg = document.getElementById("cp-auth-msg");
      const btn = document.getElementById("cp-auth-submit-btn");

      if (sb) {
        btn.disabled = true;
        msg.className = "cp-auth-msg";
        msg.textContent = "";
        try {
          if (modalMode === "signup") {
            const name = document.getElementById("cp-name").value.trim();
            const discipline = document.getElementById("cp-disc").value;
            if (!name) {
              btn.disabled = false;
              msg.className = "cp-auth-msg err";
              msg.textContent = "Please enter your full name.";
              return;
            }
            const { data, error } = await sb.auth.signUp({
              email,
              password: pass,
              options: {
                data: { full_name: name, discipline },
                emailRedirectTo: getRedirectUrl()
              }
            });
            btn.disabled = false;
            if (error) {
              msg.className = "cp-auth-msg err";
              msg.textContent = error.message;
              return;
            }
            if (data && data.session && data.user) {
              await hydrateCloudUser(data.user);
              msg.className = "cp-auth-msg ok";
              msg.textContent = `Welcome, ${name}! Your global account is active.`;
              setTimeout(() => renderModalBody(), 550);
            } else {
              msg.className = "cp-auth-msg ok";
              msg.textContent = `Account created for ${name}! Please check your email inbox and click the confirmation link, then sign in.`;
            }
          } else {
            const { data, error } = await sb.auth.signInWithPassword({ email, password: pass });
            btn.disabled = false;
            if (error) {
              msg.className = "cp-auth-msg err";
              msg.textContent = error.message === "Invalid login credentials"
                ? "Invalid email or password. Try again or click 'Forgot password?'."
                : error.message;
              return;
            }
            if (data && data.user) {
              await hydrateCloudUser(data.user);
              closeModal();
            }
          }
        } catch (err) {
          btn.disabled = false;
          msg.className = "cp-auth-msg err";
          msg.textContent = err && err.message ? err.message : "Unable to reach authentication server.";
        }
        return;
      }

      // Offline local fallback
      const users = getLocalUsers();
      if (modalMode === "signup") {
        const name = document.getElementById("cp-name").value.trim();
        const discipline = document.getElementById("cp-disc").value;
        if (!name) { msg.className = "cp-auth-msg err"; msg.textContent = "Please enter your full name."; return; }
        if (users[email]) {
          msg.className = "cp-auth-msg err";
          msg.textContent = "An account with this email already exists on this browser. Switch to Sign In.";
          return;
        }
        users[email] = { name, email, discipline, passHash: simpleHash(email + ":" + pass), createdAt: new Date().toISOString() };
        saveLocalUsers(users);
        setLocalActiveEmail(email);
        updateHeaderButton();
        notifyListeners();
        msg.className = "cp-auth-msg ok";
        msg.textContent = `Welcome, ${name}! Your account is active.`;
        setTimeout(() => renderModalBody(), 550);
      } else {
        const u = users[email];
        if (!u || u.passHash !== simpleHash(email + ":" + pass)) {
          msg.className = "cp-auth-msg err";
          msg.textContent = "Email or password not found on this device. Click Create Account if you're new.";
          return;
        }
        setLocalActiveEmail(email);
        updateHeaderButton();
        notifyListeners();
        closeModal();
      }
    };
  }

  function openModal(mode) {
    if (mode) modalMode = mode;
    const bd = ensureModal();
    renderModalBody();
    bd.classList.add("open");
  }

  function updateHeaderButton() {
    const btn = document.getElementById("cp-auth-btn");
    if (!btn) return;
    const user = getActiveUser();
    if (user) {
      const first = (user.name || "Account").split(/\s+/)[0];
      btn.className = "btn btn-auth-hero signed-in";
      btn.textContent = `👤 ${first}`;
      btn.title = `Signed in as ${user.name} (${user.email}) — Click for Profile & Sign Out`;
    } else {
      btn.className = "btn btn-auth-hero";
      btn.textContent = "👤 Sign In / Sign Up";
      btn.title = "Sign In or Create a Free Learner Account";
    }
  }

  async function initSupabaseSession() {
    if (!sb) return;
    try {
      const { data } = await sb.auth.getSession();
      if (data && data.session && data.session.user) {
        await hydrateCloudUser(data.session.user);
      }
      sb.auth.onAuthStateChange(async (event, session) => {
        if (event === "PASSWORD_RECOVERY") {
          if (session && session.user) await hydrateCloudUser(session.user);
          openModal("update_password");
          return;
        }
        if (session && session.user) {
          await hydrateCloudUser(session.user);
        } else {
          cloudUser = null;
          updateHeaderButton();
          notifyListeners();
        }
      });
    } catch {}
  }

  function initAuthUI() {
    injectStyles();
    const actions = document.querySelector(".hero-actions");
    if (!actions) return;
    if (!document.getElementById("cp-auth-btn")) {
      const btn = document.createElement("button");
      btn.id = "cp-auth-btn";
      btn.type = "button";
      btn.onclick = () => openModal("signin");
      actions.appendChild(btn);
    }
    updateHeaderButton();
    initSupabaseSession();
  }

  window.CLINPHARM_AUTH = {
    getUser: getActiveUser,
    openModal: openModal,
    onChange: (fn) => { if (typeof fn === "function") listeners.push(fn); }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAuthUI);
  } else {
    initAuthUI();
  }
})();
