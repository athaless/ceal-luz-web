# POC v0.4.4 — Pesquisa e seleção reutilizável

- SearchSelect e JavaScript puro, sem dependências novas. Campos dinâmicos do portal: Pessoa, Sócio, Atividade, Dirigente, Grupo (inclusive filtro de participações), Usuário autorizado. Listas fixas permanecem selects comuns. O seletor de instituição no topo não mudou.
- Consulta remota com mínimo de 3 caracteres, debounce de 300 ms, até 20 resultados por página, indicador de mais resultados, ordenação por prefixo, nome normalizado e ID. Sem contagem total, para evitar consulta extra. No HTML inicial, apenas a seleção atual é renderizada.
- Busca sem distinção de acentos/caixa, usando normalização Unicode em função SQLite registrada na conexão. Pode executar varredura no conjunto elegível; grandes volumes exigirão avaliação de índices/busca textual e latência, e outro banco deverá portar a expressão.
- Endpoint GET autenticado e sem cache, allowlist campo/módulo, escopo institucional, permissões de ação e leitura, acesso a registro na edição e critérios de elegibilidade. ModelChoiceField mantém queryset autorizado para validar IDs no POST. Matrícula de pessoa só é pesquisável/visível quando o perfil pode consultar Sócios. Nomes iguais exibem ID interno para distinção.
- Campos imutáveis continuam desabilitados. Opções inativas, quando permitidas pelo modelo para histórico, são identificadas. As regras de negócio não mudaram.
- Navegação por setas, Enter, Escape, clique em toda a linha e X dentro do campo; digitar sem selecionar não salva associação. JavaScript é necessário para novas seleções. A busca obsoleta é cancelada ao trocar o termo ou sair do componente.
- Sem migration. Sem implantação, alteração de entidades ou módulo financeiro.

## Homologação

1. Abra Participações > Novo cadastro. Pesquise pessoa com três letras, refine ou carregue mais. Escolha uma função e grupo, salve.
2. Edite registro: seleção atual preservada; teste limpar e escolher outra pessoa permitida.
3. Procure por matrícula (perfil autorizado), nome com e sem acentos, e nomes iguais.
4. Teste cadastro de responsável de grupo: apenas trabalhadores ativos elegíveis devem aparecer.
5. Troque de instituição; resultados devem refletir o novo contexto; um formulário antigo não deve conseguir consultar outra instituição.
6. Confirme selects fixos sem alterações e use o filtro de grupo na listagem de participações.

Limites: paginação por offset com máximo de 10.000 páginas; não é garantia de desempenho de qualquer volume. Testes de carga em ambiente de produção ainda pendentes.

Revisão visual: CSS próprio versionado, resultados em botões com destaque ao passar o mouse e matrícula em linha secundária (quando autorizada).
