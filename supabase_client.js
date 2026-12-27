/* Shared Supabase Client Initialization (supabase_client.js)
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

  window.CLINPHARM_SUPABASE = {
    url: SUPABASE_URL,
    publishableKey: SUPABASE_PUBLISHABLE_KEY,
    siteUrl: SITE_URL,
    client: client,
    ready: Boolean(client),
    initError: initError
  };
})();
