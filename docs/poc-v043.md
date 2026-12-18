# POC v0.4.3 — Participação por função

- Pessoa, Sócio, Trabalhador e Participação permanecem separados.
- A participação informa pessoa, grupo, função, entrada e saída. Tipo deixa de ser informado, exibido e filtrado. Atendido e Estudante estão disponíveis a qualquer pessoa ativa, inclusive trabalhador.
- Funções operacionais exigem trabalhador ativo da mesma instituição, vinculado a sócio ativo mensal ou isento. Sócio sem vínculo de trabalhador não pode exercer função operacional.
- Desligar trabalhador exige encerrar participações operacionais e transferir responsabilidades, mas não atendimentos/estudos.
- Unicidade de vínculo aberto por pessoa, grupo e função, com mensagem amigável; vínculos de funções distintas são permitidos. Encerrar e abrir novamente preserva o histórico.
- Migration 0010 renomeia o antigo tipo para tipo_legado, campo interno não editável, sem uso nas validações atuais. Todos os registros, IDs e datas permanecem. Se o banco anterior já tiver dois vínculos abertos da mesma pessoa/grupo/função com tipos diferentes, a migration aborta antes de alterar o esquema. Na v0.4.2, revise os registros indicados e encerre conscientemente a duplicidade antes de tentar novamente. Não atribuímos datas fictícias nem apagamos registros.
- A migration não admite reversão automática (novos registros não têm o tipo antigo); faça backup antes e restaure se necessário.

## Homologação

1. Cadastre uma participação sem Tipo e confirme a função em todas as telas.
2. Cadastre pessoa não sócia como Atendido/Estudante e tente função Operador de TI (deve ser rejeitada).
3. Cadastre trabalhador como Operador de TI e Atendido em grupos diferentes.
4. Repita uma participação aberta idêntica: mensagem amigável, sem duplicar.
5. Confira o histórico e filtros por função, grupo e situação.

Fora do escopo: presença por encontro, financeiro e alteração das entidades de vínculo institucional. A seleção mostra todas as funções com orientação; o servidor valida a elegibilidade.
