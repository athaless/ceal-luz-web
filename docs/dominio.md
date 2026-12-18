# Domínio CEAL / LUZ — revisão conceitual

A referência de regras atual é [regras-negocio.md](regras-negocio.md) e a arquitetura-alvo é [arquitetura.md](arquitetura.md). Os modelos atuais da POC v0.2 ainda não implementam todos os conceitos desta revisão.

- **Pessoa:** identidade cadastrada; pode possuir ou não uma conta.
- **Usuário:** conta de autenticação; perfis e autorizações por instituição, independentes das funções no grupo.
- **Instituição:** CEAL ou LUZ, com gestão e financeiro separados.
- **Sócio:** vínculo administrativo de Pessoa com determinada instituição; pode contribuir mensalmente, ser isento ou contribuir espontaneamente.
- **Trabalhador:** vínculo de trabalho voluntário; exige Sócio na mesma instituição, mas pode ficar inativo sem encerrar o vínculo de Sócio.
- **Atividade:** tipo de estudo, atendimento ou serviço.
- **Grupo de trabalho:** oferta organizada da atividade, normalmente permanente e aberta, com um dirigente de referência inicialmente.
- **Participação:** relação entre pessoa e grupo; função, datas e contexto. Atendido e Estudante são funções disponíveis a qualquer pessoa ativa. Funções de trabalho exigem vínculo de trabalhador ativo da instituição. O cadastro nominal de IDEs e estudantes não é obrigatório nesta etapa.
- **Compromisso de contribuição, Mensalidade, Pagamento, Alocação e Doação:** conceitos financeiros distintos; histórico por instituição e competência.

As regras específicas, exemplos e questões ainda pendentes encontram-se no documento de regras de negócio. A implementação anterior permanece registrada em [POC v0.1](poc-v01.md) e [POC v0.2](poc-v02.md).
