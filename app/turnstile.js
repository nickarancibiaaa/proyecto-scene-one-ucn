// Only the public sitekey reaches this browser. Supabase verifies each token server-side.
const scriptUrl = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
let loading;
function loadTurnstile() {
  if (window.turnstile && typeof window.turnstile.render === "function") {
    return Promise.resolve(window.turnstile);
  }
  if (!loading) {
    loading = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = scriptUrl;
      script.async = true;
      const timer = setTimeout(() => {
        script.remove();
        reject(new Error("Turnstile timeout"));
      }, 15000);
      script.onload = () => {
        clearTimeout(timer);
        if (window.turnstile) resolve(window.turnstile);
        else reject(new Error("Turnstile unavailable"));
      };
      script.onerror = () => {
        clearTimeout(timer);
        script.remove();
        reject(new Error("Turnstile unavailable"));
      };
      document.head.appendChild(script);
    }).catch(err => { loading = undefined; throw err; });
  }
  return loading;
}

export default function({parentElement, data, setStateValue}) {
  const mount = parentElement.querySelector(".scene-captcha-mount");
  const status = parentElement.querySelector(".scene-captcha-status");
  const retry = parentElement.querySelector(".scene-captcha-retry");
  let alive = true, widget = null, generation = 0;
  function clear(message) {
    if (!alive) return;
    status.textContent = message;
    setStateValue("token", null);
  }
  async function start() {
    const current = ++generation;
    status.textContent = "Comprobando seguridad…";
    try {
      const api = await loadTurnstile();
      if (!alive || generation !== current) return;
      if (widget !== null) api.remove(widget);
      mount.replaceChildren();
      widget = api.render(mount, {
        sitekey: data.sitekey,
        theme: "auto",
        size: "flexible",
        appearance: "always",
        "response-field": false,
        "refresh-expired": "auto",
        callback(token) {
          if (!alive || generation !== current) return;
          status.textContent = "Verificación completada.";
          setStateValue("token", token);
        },
        "expired-callback": () => { if (generation === current) clear("Verificación vencida. Reintenta."); },
        "timeout-callback": () => { if (generation === current) clear("La verificación tardó demasiado. Reintenta."); },
        "error-callback": () => {
          if (generation === current) clear("No pudimos verificar. Reintenta o revisa tu conexión.");
          return true;
        },
        "unsupported-callback": () => { if (generation === current) clear("Navegador no compatible con la verificación."); }
      });
    } catch (_) {
      if (generation === current) clear("No se pudo cargar la protección. Reintenta.");
    }
  }
  retry.onclick = () => {
    clear("Reiniciando verificación…");
    start();
  };
  start();
  return () => {
    alive = false;
    generation++;
    retry.onclick = null;
    if (widget !== null && window.turnstile) window.turnstile.remove(widget);
  };
}
