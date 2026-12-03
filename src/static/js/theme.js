/* Local appearance only. Study actions remain native server-validated forms. */
(() => {
  "use strict";
  const key = "cei.theme";
  const root = document.documentElement;
  let theme = "dark";
  try {
    const saved = window.localStorage.getItem(key);
    if (saved === "light" || saved === "dark") theme = saved;
  } catch {
    // Storage may be unavailable. The default and in-page toggle still work.
  }
  root.dataset.theme = theme;

  function connect() {
    const button = document.getElementById("theme-toggle");
    const status = document.getElementById("theme-status");
    if (!button || !status) return;
    const label = button.querySelector("[data-theme-label]");
    if (!label) return;

    function describe() {
      const action = theme === "dark" ? "Ativar tema claro" : "Ativar tema escuro";
      label.textContent = action;
      button.setAttribute("aria-label", action);
    }
    describe();
    button.hidden = false;
    button.addEventListener("click", () => {
      theme = theme === "dark" ? "light" : "dark";
      root.dataset.theme = theme;
      describe();
      let saved = true;
      try {
        window.localStorage.setItem(key, theme);
      } catch {
        saved = false;
      }
      status.textContent = `Tema ${theme === "dark" ? "escuro" : "claro"} ativado.` +
        (saved ? "" : " A preferência não pôde ser salva neste navegador.");
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", connect, { once: true });
  } else {
    connect();
  }
})();
