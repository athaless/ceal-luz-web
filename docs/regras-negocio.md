# Regras de negócio — CEAL / LUZ (v1.0)

Revisão de domínio de 17/12/2026. Esta é a referência para as próximas POCs; **não descreve integralmente o que já está implementado na v0.2**. As decisões desta revisão prevalecem sobre exemplos e hipóteses anteriores. Questões em aberto são destacadas para validação, sem implementação antecipada.

## Instituições e acessos

- RN-012 — CEAL e LUZ DE MARIA são casas irmãs, com administrações e tesourarias independentes. Usar uma única aplicação e base de dados, com isolamento lógico por instituição (multi-tenant).
- RN-013 — Uma pessoa pode manter vínculos em ambas as instituições e utilizar uma única conta de acesso, quando autorizada. Matrícula, situação, grupos, funções, contribuições e histórico financeiro são independentes em cada casa.
- RN-014 — Perfis de autorização são atribuídos por instituição; função no grupo, condição de sócio ou trabalhador não concede privilégios automaticamente. Um usuário acessa dados apenas da instituição selecionada e autorizada. O backend, incluindo Django Admin, pesquisa, autocomplete, relatórios e exportações, precisa aplicar o isolamento.
- A definição exata de compartilhamento dos campos cadastrais de identidade, reconhecimento de duplicidades e provisionamento de SUPER_ADMIN fica para a v0.3. Não permitir pesquisa ou alteração de dados da outra casa implicitamente.

## Pessoa, Sócio, Trabalhador e participantes

- RN-001 — Todo trabalhador é obrigatoriamente sócio da instituição em que trabalha.
- RN-002 — Um sócio não precisa ser trabalhador; pode contribuir sem atuar em grupos.
- RN-003 — Todo trabalhador ativo possui compromisso de contribuição mensal naquela instituição, registrado com vigência.
- RN-004 — É possível isentar integralmente a contribuição. Mesmo isento, o trabalhador deve ter registro mensal por competência para controle da tesouraria.
- RN-005 — Sócio não trabalhador pode contribuir mensalmente ou espontaneamente.
- RN-006 — Uma pessoa pode ser trabalhadora em uma casa e apenas sócia, ou não possuir vínculo, em outra.
- RN-007 — Inativar um trabalhador não implica inativar o vínculo de sócio; a pessoa pode continuar sócia contribuinte.
- RN-008 — Um sócio não trabalhador pode optar por contribuir exclusivamente de forma espontânea.
- RN-009 — Contribuições espontâneas não geram mensalidades ou cobranças recorrentes.
- RN-010 — A inativação não apaga mensalidades, pagamentos ou pendências anteriores (proposta de integridade financeira).
- RN-011 — Cada instituição administra independentemente a situação e histórico de seus sócios e trabalhadores.

Pessoa é o cadastro de identidade; Usuário é a conta de autenticação opcional. Sócio é o vínculo administrativo com uma instituição; Trabalhador é o vínculo de trabalho voluntário ligado a esse Sócio. Os estados de Sócio e Trabalhador são distintos. Um trabalhador ativo não pode ser associado a um sócio inativo da mesma instituição.

IDE (Irmão em Desequilíbrio Energético) é a pessoa que busca atendimento. Em grupos de estudo usam-se os termos estudante/participante. Não exigir identificação nominal de IDEs ou estudantes não trabalhadores na primeira etapa; o cadastro individual e notificações são possibilidades futuras. Trabalhadores que frequentam estudos ou recebem atendimento continuam trabalhadores da instituição, mas exercem uma função de participação nesse grupo.

## Atividades, grupos e participações

- RN-015 — Atividade é o tipo de trabalho/estudo/atendimento; Grupo é sua oferta organizada em dia, horário e modalidade. Uma atividade pode possuir vários grupos dentro da instituição.
- RN-016 — Os grupos são normalmente permanentes e abertos; não são necessariamente turmas com início e fim definidos.
- RN-017 — Cada grupo tem um dirigente/responsável de referência (um por grupo na etapa inicial). Um trabalhador pode dirigir vários grupos e não precisa facilitar ou executar pessoalmente cada um.
- RN-018 — A função exercida em um grupo é independente do vínculo institucional. Dirigente, facilitador, operador de TI, palestrante, trabalhador, coordenador e atendido são funções distintas. Um trabalhador pode ser atendido em um grupo e exercer função de trabalho noutro.
- RN-019 — Em grupos de estudo/autoconhecimento, o facilitador pode ser o próprio dirigente ou outro trabalhador. Quem assiste é estudante/participante, podendo ser trabalhador ou não.
- RN-020 — Atendido e Estudante/participante são funções disponíveis a qualquer pessoa ativa. Funções de trabalho exigem trabalhador ativo da mesma instituição (sócio ativo mensal ou isento). A condição de trabalhador é institucional, não um Tipo de participação. Evitar duplicidade aberta por pessoa, grupo e função.
- RN-021 — Não exigir controle de presença nesta fase. Futuramente, dirigentes ou facilitadores poderão registrar presença; avaliar também contagens agregadas sem cadastro nominal de visitantes.

Exemplos de atividades: Estudos, Atendimento PSE, Atendimento Saúde, Atendimento Psiquê, Autoconhecimento, Estudos Psiquê, Reiki, Acolher e Amar, Planeta. Exemplos de grupos: PSE-SEG-19h30 e AUTOCON-SAB-09h30 (nomes ilustrativos).

### Ingresso de trabalhador

1. A pessoa oferece trabalho voluntário e é aceita em um grupo.
2. O financeiro é notificado.
3. O responsável cadastra ou localiza a pessoa e cria/ativa o vínculo de Sócio e Trabalhador na instituição.
4. Registra o grupo e a função.
5. Define o compromisso mensal ou isenção, com data de vigência.
6. O financeiro acompanha as competências e pagamentos.

Não é necessário um processo eletrônico de aprovação de ingresso nesta etapa. O fluxo administrativo pode ser feito manualmente.

## Contribuições e financeiro

### Modalidades de sócio

| Modalidade | Geração de mensalidades |
| --- | --- |
| MENSAL | Sim, conforme compromisso vigente |
| ISENTO | Sim, com valor devido zero/isenção |
| ESPONTANEA | Não; recebe contribuições eventuais |

Trabalhador ativo deve estar em MENSAL ou ISENTO. Sócio não trabalhador pode assumir qualquer modalidade. O valor é acordado individualmente; não há mensalidade fixa geral.

- RN-022 — O sócio pode solicitar alteração do valor a qualquer momento; financeiro registra nova vigência, preservando os valores anteriores. Futuramente poderá solicitar pelo portal e a alteração dependerá de aprovação.
- RN-023 — Uma mensalidade é registrada por sócio e competência (mês/ano) na instituição correspondente, sem duplicidade para a mesma competência.
- RN-024 — Mensalidades não pagas permanecem em aberto até quitação ou abono. A situação deve distinguir vencimento e pagamento efetivamente ocorrido.
- RN-025 — Isento significa que não existe obrigação naquela competência; Abonado significa que existia obrigação e o financeiro dispensou a cobrança; Pago significa pagamento efetivo. Um pagamento parcial não significa quitação total.
- RN-026 — Um sócio pode quitar várias mensalidades num único recebimento, inclusive competências atrasadas ou antecipadas.
- RN-027 — Mensalidade e Doação são conceitos distintos: doação é contribuição espontânea e não gera cobrança nem quita mensalidade automaticamente. Pode ser feita por sócio ou outra pessoa.

### Modelagem financeira proposta

- Compromisso de contribuição: sócio/instituição, modalidade, valor, início/fim de vigência, responsável e observação opcional.
- Mensalidade: competência, vencimento, compromisso aplicado, valor original, isenção/abono, saldo e situação. Guardar valores históricos, não recalcular retroativamente ao mudar compromisso.
- Pagamento: recebimento efetivo, data, valor, instituição, responsável e eventual referência.
- Alocação de pagamento: relação entre pagamento e mensalidade, com valor aplicado. Permitir vários títulos por recebimento; pagamentos parciais são proposta a validar operacionalmente.
- Doação: recebimento espontâneo separado da mensalidade; possibilidade de doação identificada ou anônima é proposta a validar.
- Relatórios: trabalhadores ativos, sócios ativos, isentos, abonados, adimplentes, inadimplentes, contribuições esperadas, recebidas e em aberto, sempre restritos à instituição. Separar valores de mensalidades e doações.

O controle de receitas de rifas, eventos e outras origens é uma possibilidade futura; não confundir com mensalidades.

## Rastreabilidade e status

- RN-028 — Preservar data de criação, ativação, inativação, ingresso e alterações de contribuição, sem apagar histórico; situação atual e eventos históricos representam coisas distintas.
- Proposta técnica: classe abstrata BaseModel com data_criacao, data_atualizacao, criado_por e atualizado_por; campos de ativação/inativação e ativo apenas nos modelos em que há ciclo de vida.
- Registrar eventos de ingresso, afastamento, reativação e alterações relevantes com data, responsável e vínculo/instituição. Vigências de contribuição ficam em registros próprios.
- Não aplicar exclusão física quando comprometer vínculos ou histórico; avaliar política de retenção antes de uso real.

## Cenário de aceitação multi-tenant (dados fictícios)

Pessoa A possui uma conta de acesso. No CEAL trabalha no PSE como operador de TI, é sócia e tem mensalidade isenta. No LUZ trabalha no grupo Saúde, é sócia e tem compromisso mensal de R$ 100. A alteração de um vínculo ou compromisso não altera o outro. Um tesoureiro autorizado somente no CEAL não pode consultar nem alterar o financeiro do LUZ, inclusive por URL direta, admin, autocomplete ou exportação.

## Questões ainda em aberto

- Data padrão de vencimento, competência inicial em caso de ingresso no meio do mês e regras de antecipação.
- Competência efetiva da alteração de valor (mês atual, próximo ou selecionado); autorização de ajustes retroativos.
- Cancelamento de futuras cobranças quando o Sócio é inativado e tratamento de compromisso vigente quando apenas Trabalhador é inativado; preservar pendências anteriores.
- Pagamento parcial, saldo excedente, estorno, recibos, forma de pagamento, abono parcial, doações identificadas/anônimas e critérios de relatório.
- Substituição temporária do dirigente, múltiplas funções por grupo e detalhes do cadastro opcional de visitantes.
- Identidade compartilhada entre casas: visibilidade dos campos, consentimentos, deduplicação e administração global estritamente limitada.

## Prioridades

Não implementar presença, cadastro obrigatório de IDEs/estudantes, biblioteca, autoinscrição, notificações ou deploy nesta revisão. Priorizar isolamento institucional, vínculo Sócio/Trabalhador, gestão de grupos e financeiro.


## Matrícula do Sócio — v0.4.2
- RN-MAT-001 — Matrícula única por instituição, inclusive inativos.
- RN-MAT-002 — Sugestão AAAAMM-NNNN, por data de ingresso e sequência do período; editável apenas na criação.
- RN-MAT-003 — Após emissão, matrícula e pessoa vinculada são imutáveis; sócio não é excluído fisicamente.
- RN-MAT-004 — Inativação/reativação e alteração posterior do ingresso preservam a matrícula.
- RN-MAT-005 — Não reutilizar matrículas emitidas; retificação excepcional futura exige autorização e auditoria.


## Seleção de cadastros — v0.4.4

- RN-SEL-001 — Pesquisa e seleção de vínculos respeitam instituição ativa, perfil, módulo liberado e critérios do formulário; a seleção é revalidada no backend.
- RN-SEL-002 — Seletores dinâmicos consultam resultados limitados e não carregam o cadastro inteiro. Campos com opções fixas continuam listas simples.
- RN-SEL-003 — Busca por matrícula só é oferecida em campos/perfis com acesso autorizado à informação.

- RN-SEL-004 — Listas de referência de baixo volume, como Tipo de atividade, usam seleção tradicional; sempre restritas à instituição e validadas no backend.


## Financeiro — decisões executáveis v0.5.0

- RN-FIN-001 — Vigência registrada por competência, imutável e posterior às vigências e títulos existentes. Valor mensal positivo ou isenção zero; vencimento entre dias 1 e 28.
- RN-FIN-002 — Geração manual idempotente por sócio/competência, apenas para sócios atualmente ativos ingressados até o mês e com compromisso compatível com a modalidade atual. Espontâneos não recebem cobranças. Ausência de vigência compatível não cria valores. Mês de ingresso integral; histórico de inatividade não é reconstruído nesta POC.
- RN-FIN-003 — Recebimento integral pode quitar vários títulos do mesmo sócio; valor calculado no servidor e alocações únicas. Não permitir pagamento de títulos isentos, abonados ou já pagos. Data de recebimento não futura.
- RN-FIN-004 — Abono integral exige motivo, preserva valor original e não registra recebimento.
- RN-FIN-005 — Doação é lançamento espontâneo separado, com identificação opcional, jamais usada para quitar título automaticamente.
- RN-FIN-006 — Sem exclusão ou edição financeira por usuários. Estornos, pagamentos parciais, recibos e conciliação são decisões futuras; não usar com dados reais até revisão operacional.
- RN-FIN-007 — Financeiro disponível apenas para Tesouraria, Administrador e superadministrador na instituição autorizada e com módulo habilitado. Totais por competência e por data do recebimento são distintos.

Consulte [POC v0.5.0](poc-v050.md) para limites e homologação; as regras de arquitetura-alvo acima continuam orientando evoluções.
