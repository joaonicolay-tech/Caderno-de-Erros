(() => {
  for (const form of document.querySelectorAll("[data-eliminate-alternatives]")) {
    const radios = [...form.querySelectorAll('input[type="radio"][name="alternative_id"]')];
    const evaluate = form.querySelector('button[name="action"][value="answer"]');

    for (const [index, radio] of radios.entries()) {
      const label = radio.closest("label");
      const row = label?.parentElement;
      if (!row || radio.disabled) continue;

      row.classList.add("answer-option");
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "option-toggle";
      row.append(toggle);

      const setActionLabel = () => {
        const action = radio.disabled ? "Restaurar" : "Eliminar";
        toggle.textContent = action;
        toggle.setAttribute("aria-label", `${action} alternativa ${index + 1}`);
      };
      setActionLabel();

      toggle.addEventListener("click", () => {
        const eliminated = !radio.disabled;
        if (eliminated) radio.checked = false;
        radio.disabled = eliminated;
        row.classList.toggle("is-eliminated", eliminated);
        setActionLabel();
        if (evaluate) evaluate.disabled = radios.every((option) => option.disabled);
      });
    }
  }
})();
