# POC v0.4.2 — Ajuda e matrícula

- Manual Markdown estático em docs/manual, indexado por tópicos permitidos e pesquisável; HTML bruto desabilitado. A ajuda não inclui dados institucionais nem altera permissões.
- Botão Ajuda em criação, edição, consulta e listagem; menu disponível a usuários autenticados.
- Matrícula sugerida pela data de ingresso, AAAAMM-NNNN; maior sequência numérica existente no período + 1, por instituição, inclusive inativos. Acima de 9999 a sequência aumenta de largura. Número manual livre, sem necessidade de CPF/RG. Sugestão não reserva número; banco rejeita duplicidade e o usuário pode pedir nova sugestão. Campo vazio gera no servidor.
- Matrícula e pessoa são imutáveis após emissão; alteração de ingresso não recalcula. Sócio não pode ser excluído fisicamente. A migration 0009 instala gatilhos SQLite para impedir UPDATE da identidade e DELETE de Sócio, inclusive operações comuns de ORM direto. Não altera registros antigos. Matrículas excluídas antes da v0.4.2 não podem ser reconstruídas automaticamente.
- SQLite tem concorrência de escrita limitada. Conflitos de cadastro são recusados com orientação de novo número/tentativa; não há garantia de que duas sugestões concorrentes sejam diferentes, mas a unicidade permanece no banco. Não há reserva antecipada.
- Gatilhos bloqueiam flush de tabela com Sócios; prefira banco de testes descartável e backup/restauração. Futuras migrations que reconstruírem gestao_socio devem reinstalar e testar os gatilhos. Migration explícita para outro banco necessária; não é controle contra operador com privilégio para alterar esquema.
- AGENTS.md define DoD e .github/pull_request_template.md acompanha cada PR.

## Validação manual
1. Abra Central de Ajuda e pesquise matrícula; consulte Ajuda no cadastro de Sócio.
2. Cadastre duas pessoas e sócios no mesmo mês, aceite as sugestões. Troque o mês e depois a instituição.
3. Digite uma matrícula já existente: o cadastro deve ser rejeitado.
4. Edite sócio: matrícula e pessoa não são editáveis. A alteração de data de ingresso mantém matrícula.
5. Tente excluir sócio por URL direta: negado. Inative e confirme o número preservado.
6. Verifique as sugestões no CEAL e LUZ sem cruzar dados.

Limites: retificação excepcional, CPF, carteirinha digital e financeiro não implementados. Apenas dados fictícios.
