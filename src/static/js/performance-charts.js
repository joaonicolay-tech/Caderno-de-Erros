(() => {
  const analysis = document.querySelector("[data-performance-analysis]");
  if (!analysis) return;

  const form = analysis.querySelector(".chart-selector");
  const select = form.querySelector("select");
  const submit = form.querySelector('button[type="submit"]');
  const status = analysis.querySelector("[data-chart-status]");
  const panels = [...analysis.querySelectorAll("[data-performance-panel]")];
  const storageKey = "cei.performance-chart";

  function show(value) {
    const selected = panels.find((panel) => panel.dataset.performancePanel === value);
    if (!selected) return false;
    for (const panel of panels) panel.hidden = panel !== selected;
    select.value = value;
    return true;
  }

  try {
    if (!analysis.hasAttribute("data-explicit-chart")) show(localStorage.getItem(storageKey));
  } catch {
    // The select and its server-rendered default also work without storage.
  }

  select.addEventListener("change", () => {
    if (!show(select.value)) return;
    status.textContent = "Gráfico atualizado. " + select.selectedOptions[0].textContent;
    try {
      localStorage.setItem(storageKey, select.value);
    } catch {
      // Switching charts never depends on browser storage.
    }
  });
  form.addEventListener("submit", (event) => event.preventDefault());
  submit.hidden = true;
})();
