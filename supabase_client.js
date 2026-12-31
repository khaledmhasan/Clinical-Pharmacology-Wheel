/* Shared Supabase Client Initialization + Privacy-Friendly Visitor Analytics (supabase_client.js)
   Global Clinical Pharmacology Education — Dr. Khaled Muhsen Hasan, MD, MS, PhD
   Uses only the public Project URL and Publishable Key (safe for browser/GitHub Pages). */
(function () {
  const SUPABASE_URL = "https://topwizodkdxvnmbaptmr.supabase.co";
  const SUPABASE_PUBLISHABLE_KEY = "sb_publishable_tIkpItK6zepRD7v__3E9Rw_ElbCiMgc";
  const SITE_URL = "https://khaledmhasan.github.io/Clinical-Pharmacology-Wheel/";

  let client = null;
  let initError = null;

  try {
    if (window.supabase && typeof window.supabase.createClient === "function") {
      client = window.supabase.createClient(SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, {
        auth: {
          persistSession: true,
          autoRefreshToken: true,
          detectSessionInUrl: true
        }
      });
    }
  } catch (err) {
    initError = err && err.message ? err.message : String(err);
  }

  // Privacy-friendly visit logger (no ad cookies; logs page, unit filter, and referrer host)
  async function logPageView() {
    if (!client) return;
    try {
      if (location.protocol !== "http:" && location.protocol !== "https:") return;
      const path = (location.pathname || "").toLowerCase();
      const page = path.includes("quiz") ? "quiz" : (path.includes("certificate") ? "certificate" : "wheel");
      const params = new URLSearchParams(location.search);
      const sysFilter = (params.get("system") || "all").slice(0, 40);
      const dedupeKey = `cp_pv_${page}_${sysFilter}`;
      if (sessionStorage.getItem(dedupeKey) === "1") return;
      sessionStorage.setItem(dedupeKey, "1");

      let refHost = "direct";
      if (document.referrer) {
        try {
          const u = new URL(document.referrer);
          if (u.hostname && u.hostname !== location.hostname) refHost = u.hostname.slice(0, 80);
          else refHost = "internal";
        } catch {}
      }
      let uid = null;
      try {
        const { data } = await client.auth.getSession();
        if (data && data.session && data.session.user) uid = data.session.user.id;
      } catch {}

      await client.from("page_views").insert({
        page: page,
        system_filter: sysFilter,
        referrer: refHost,
        user_id: uid
      });
    } catch {}
  }

  if (client) {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", logPageView);
    } else {
      logPageView();
    }
  }

  window.CLINPHARM_SUPABASE = {
    url: SUPABASE_URL,
    publishableKey: SUPABASE_PUBLISHABLE_KEY,
    siteUrl: SITE_URL,
    client: client,
    ready: Boolean(client),
    initError: initError
  };
})();
