// Total meramente visual. O servidor recalcula usando os registros autorizados.
(() => {
  const root = document.querySelector("#id_mensalidades");
  const total = document.querySelector("#recebimento-total");
  if (!root || !total) return;
  const render = () => {
    let cents = 0;
    for (const item of root.querySelectorAll('input[type="checkbox"]:checked')) {
      const match = item.closest("label")?.textContent.match(/R\$\s*(\d+),(\d{2})/);
      if (match) cents += Number(match[1])*100 + Number(match[2]);
    }
    total.textContent = "Total selecionado: " + new Intl.NumberFormat("pt-BR", {style:"currency",currency:"BRL"}).format(cents/100);
  };
  root.addEventListener("change", render);
  render();
})();
