/* Progressive enhancement of server-validated selects; no client-side trust. */
(() => {
  for (const select of document.querySelectorAll("select[data-lookup]")) {
    if (select.disabled) continue;
    const originalId = select.id;
    const root = document.createElement("div");
    root.className = "lookup";
    const input = document.createElement("input");
    input.type = "text";
    input.inputMode = "search";
    input.id = originalId;
    input.autocomplete = "off";
    input.placeholder = select.dataset.modo === "filtro" ? "Todos — pesquisar grupo" : "Digite nome ou código...";
    if (select.required) input.setAttribute("aria-required", "true");
    if (select.getAttribute("aria-invalid")) input.setAttribute("aria-invalid", "true");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-controls", originalId + "-options");
    input.setAttribute("aria-describedby", originalId + "-lookup-status");
    select.id = originalId + "-value";
    const clear = document.createElement("button");
    clear.type = "button";
    clear.className = "lookup-clear";
    clear.textContent = "×";
    clear.title = "Limpar seleção";
    clear.setAttribute("aria-label", "Limpar seleção");
    const line = document.createElement("div");
    line.className = "lookup-input";
    line.append(input, clear);
    const status = document.createElement("small");
    status.id = originalId + "-lookup-status";
    status.setAttribute("role", "status");
    status.className = "lookup-status";
    const menu = document.createElement("div");
    menu.className = "lookup-menu";
    menu.hidden = true;
    const list = document.createElement("div");
    list.id = originalId + "-options";
    list.setAttribute("role", "listbox");
    const more = document.createElement("button");
    more.type = "button";
    more.className = "lookup-more";
    more.textContent = "Carregar mais";
    more.hidden = true;
    menu.append(list, more);
    root.append(line, status, menu);
    select.after(root);
    select.hidden = true;
    select.tabIndex = -1;
    let timer, controller, generation = 0, page = 0, term = "", active = -1;
    const minimum = Number(select.dataset.minQuery || 3);
    function selectedLabel() {
      return select.value ? select.selectedOptions[0]?.textContent || "" : "";
    }
    input.value = selectedLabel();
    clear.hidden = !select.value;
    function cancel() {
      clearTimeout(timer);
      controller?.abort();
      generation++;
    }
    function close() {
      cancel();
      menu.hidden = true;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
      active = -1;
    }
    function open() {
      menu.hidden = false;
      input.setAttribute("aria-expanded", "true");
    }
    function setSelection(id, label) {
      select.replaceChildren(new Option("", ""));
      if (id) select.add(new Option(label, String(id), true, true));
      select.value = id ? String(id) : "";
      input.value = label || "";
      clear.hidden = !id;
      status.textContent = "";
      close();
      select.dispatchEvent(new Event("change", {bubbles: true}));
    }
    function resetResults() {
      list.replaceChildren();
      more.hidden = true;
      active = -1;
      input.removeAttribute("aria-activedescendant");
    }
    function highlight(index) {
      const options = [...list.querySelectorAll("[role=option]")];
      if (!options.length) return;
      active = Math.max(0, Math.min(index, options.length - 1));
      options.forEach((el, i) => el.setAttribute("aria-selected", String(i === active)));
      input.setAttribute("aria-activedescendant", options[active].id);
      options[active].scrollIntoView({block: "nearest"});
    }
    async function search(nextPage, seq) {
      if (seq !== generation) return;
      controller = new AbortController();
      const params = new URLSearchParams({q: term, page: String(nextPage),
        instituicao: select.dataset.instituicao, registro: select.dataset.registro || "",
        modo: select.dataset.modo || "formulario"});
      status.textContent = "Pesquisando...";
      more.disabled = true;
      try {
        const response = await fetch(select.dataset.lookup + "?" + params,
          {cache: "no-store", signal: controller.signal, credentials: "same-origin"});
        if (!response.ok) throw new Error("Pesquisa indisponível");
        const data = await response.json();
        if (seq !== generation) return;
        if (nextPage === 1) resetResults();
        for (const item of data.results) {
          const option = document.createElement("button");
          option.type = "button";
          option.tabIndex = -1;
          option.id = originalId + "-option-" + item.id;
          option.setAttribute("role", "option");
          option.setAttribute("aria-selected", "false");
          option.className = "lookup-option";
          const description = document.createElement("span");
          description.className = "lookup-option-text";
          const title = document.createElement("span");
          title.className = "lookup-option-title";
          title.textContent = item.title || item.label;
          description.append(title);
          if (item.detail) {
            const detail = document.createElement("span");
            detail.className = "lookup-option-detail";
            detail.textContent = item.detail;
            description.append(detail);
          }
          const arrow = document.createElement("span");
          arrow.className = "lookup-option-arrow";
          arrow.textContent = "›";
          arrow.setAttribute("aria-hidden", "true");
          option.append(description, arrow);
          option.addEventListener("mousedown", e => e.preventDefault());
          option.addEventListener("click", () => { setSelection(item.id, item.label); input.focus(); });
          list.append(option);
        }
        page = nextPage;
        more.hidden = !data.more;
        open();
        status.textContent = list.children.length
          ? list.children.length + " resultado(s)" + (data.more ? " · Mais disponíveis." : ".")
          : "Nenhum resultado encontrado.";
      } catch (error) {
        if (seq !== generation || error.name === "AbortError") return;
        status.textContent = "Pesquisa indisponível. Tente novamente.";
        more.hidden = nextPage === 1;
      } finally {
        if (seq === generation) more.disabled = false;
      }
    }
    input.addEventListener("focus", () => {
      if (!select.value && input.value.trim().length >= minimum && menu.hidden) input.dispatchEvent(new Event("input"));
    });
    input.addEventListener("input", () => {
      cancel();
      select.replaceChildren(new Option("", ""));
      clear.hidden = !input.value;
      resetResults();
      term = input.value.trim();
      page = 0;
      if (term.length < minimum) {
        close();
        status.textContent = "Digite pelo menos " + minimum + " caracteres.";
        return;
      }
      open();
      status.textContent = "Aguardando pesquisa...";
      const seq = generation;
      timer = setTimeout(() => search(1, seq), 300);
    });
    clear.addEventListener("click", () => { setSelection("", ""); input.focus(); });
    more.addEventListener("mousedown", e => e.preventDefault());
    more.addEventListener("click", () => search(page + 1, generation));
    input.addEventListener("keydown", e => {
      if (e.key === "Escape") { close(); return; }
      if (e.key === "ArrowDown" && !menu.hidden) { e.preventDefault(); highlight(active + 1); }
      if (e.key === "ArrowUp" && !menu.hidden) { e.preventDefault(); highlight(active < 0 ? 0 : active - 1); }
      if (e.key === "Enter" && !menu.hidden) {
        e.preventDefault();
        if (active >= 0) list.children[active]?.click();
      }
    });
    root.addEventListener("focusout", e => {
      if (!root.contains(e.relatedTarget)) close();
    });
    document.addEventListener("pointerdown", e => { if (!root.contains(e.target)) close(); });
    select.closest("form")?.addEventListener("submit", e => {
      if (!select.value && input.value.trim()) {
        e.preventDefault();
        status.textContent = "Selecione um resultado da pesquisa ou limpe o campo.";
        input.focus();
      }
    });
  }
})();
