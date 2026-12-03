/* Native details remain usable without this desktop/narrow enhancement. */
(() => {
  "use strict";
  const menu = document.getElementById("workspace-menu");
  if (!menu) return;
  const summary = menu.querySelector("summary");
  const desktop = window.matchMedia("(min-width: 64rem)");
  function adapt() {
    const moveFocus = !desktop.matches && menu.contains(document.activeElement);
    menu.open = desktop.matches;
    if (moveFocus && summary) summary.focus();
  }
  adapt();
  document.documentElement.dataset.navigation = "enhanced";
  desktop.addEventListener("change", adapt);
})();
