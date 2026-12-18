(() => {
  const campo = document.getElementById("id_matricula");
  const ingresso = document.getElementById("id_ingresso");
  const botao = document.getElementById("suggest-matricula");
  const status = document.getElementById("matricula-status");
  if (!campo || !ingresso || !botao || !status) return;
  let manual = !!campo.value, requestId = 0;
  campo.addEventListener("input", () => { manual = true; requestId++; status.textContent = ""; });
  async function sugerir(force = false) {
    if (manual && !force) return;
    const id = ++requestId;
    const data = ingresso.value;
    if (!data) { status.textContent = "Informe a data de ingresso."; return; }
    manual = false;
    campo.value = "";
    status.textContent = "Consultando sugestão...";
    const params = new URLSearchParams({ingresso: data, instituicao: botao.dataset.instituicao});
    try {
      const response = await fetch(botao.dataset.url + "?" + params, {cache: "no-store"});
      if (!response.ok) throw Error();
      const result = await response.json();
      if (id !== requestId || manual || ingresso.value !== data) return;
      campo.value = result.matricula;
      status.textContent = "Sugestão editável; não reservada até salvar.";
    } catch {
      if (id === requestId) status.textContent = "Não foi possível sugerir. Digite uma matrícula ou deixe vazio para gerar ao salvar.";
    }
  }
  ingresso.addEventListener("change", () => { if (!manual) { campo.value = ""; sugerir(); } });
  botao.addEventListener("click", () => sugerir(true));
  if (!campo.value) sugerir();
})();
