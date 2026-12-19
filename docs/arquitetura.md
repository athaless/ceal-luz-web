# Arquitetura do Sistema IVENA

**Arquitetura-alvo revisada em 17/12/2026.** A versão executável v0.5.0 (Django 5.2 LTS, templates HTML, SQLite) inclui separação institucional, Sócio/Trabalhador e dirigente responsável; o módulo financeiro inicial inclui vigências, mensalidades, recebimentos e doações. Veja [implementação da v0.3](poc-v03.md) e [v0.4](poc-v04.md). A [v0.4.1](poc-v041.md) acrescenta configuração de módulos por instituição. As regras de negócio estão em [regras-negocio.md](regras-negocio.md).

## Decisão: multi-tenant

Uma aplicação monolítica Django e uma base de dados compartilhada, com isolamento lógico obrigatório por Instituição. CEAL e LUZ DE MARIA possuem administrações e tesourarias independentes. Manter SQLite para a POC e avaliar PostgreSQL, backups e operação concorrente antes de produção. Sem SPA, API separada ou serviços adicionais nesta etapa.

```mermaid
flowchart TD
    U[Conta de acesso Django] --> V[Vínculo de acesso institucional]
    V --> I[Instituição]
    P[Pessoa] --> S[Sócio por instituição]
    I --> S
    S --> T[Trabalhador]
    I --> A[Atividade]
    A --> G[Grupo de trabalho]
    P --> Part[Participação]
    G --> Part
    T -. responsabilidade e função .-> G
    S --> C[Compromisso de contribuição]
    S --> M[Mensalidade]
    S --> Pay[Pagamento]
    Pay --> X[Alocação de pagamento]
    M --> X
    I --> D[Doação]
```

Diagrama conceitual (não é esquema físico). Uma participação nominal continua sendo opcional para visitantes IDEs/estudantes; a entidade Trabalhador formaliza o vínculo institucional obrigatório com Sócio.

## Entidades e cardinalidades-alvo

| Entidade | Relação principal |
| --- | --- |
| Instituição | 1:N vínculos, atividades, grupos, operações financeiras |
| Pessoa | Identidade; conta de acesso opcional; múltiplos vínculos institucionais |
| Usuário | Autenticação Django; perfil e acesso por instituição |
| Sócio | Uma Pessoa por Instituição (unicidade do vínculo); situação e modalidade próprias |
| Trabalhador | 0:1 por vínculo Sócio; estado independente, histórico próprio |
| Atividade | Tipo de atividade dentro de uma instituição |
| Grupo | Oferta da atividade, horário, modalidade e responsável (um dirigente inicialmente) |
| Participação | Pessoa vinculada ao grupo, com função e datas; função de trabalho exige trabalhador ativo da mesma instituição |
| Compromisso de contribuição | Histórico de vigências e valores por Sócio |
| Mensalidade | Uma competência por Sócio, com valor e situação históricos |
| Pagamento e Alocação | Recebimento efetivo e distribuição por competências |
| Doação | Receita espontânea separada de mensalidade |

Uma pessoa pode ser trabalhadora nas duas casas, isenta em uma e contribuinte de valor diferente na outra. Função dentro do grupo não é perfil de autorização.

## Isolamento e segurança (requisitos antes de implantação)

- Escopo institucional obrigatório em todo dado de domínio, diretamente por chave estrangeira ou herdado de vínculo pai consistente. Restrições de unicidade devem considerar a instituição (por exemplo, matrícula e código de grupo).
- Toda operação verifica autenticação, instituição autorizada, ação permitida e titularidade do registro. Não confiar somente em filtros de tela ou identificador fornecido pelo cliente; negar por padrão.
- Vínculos entre objetos precisam respeitar a mesma instituição; testes devem cobrir tentativas de cruzar registros, URLs, formulários, buscas, listas, admin, autocomplete e relatórios.
- Um login pode ter diferentes perfis em cada casa. A autorização global da v0.2 não é suficiente para multi-tenant. Atribuições por grupo de trabalho ainda exigem refinamento.
- A escolha da instituição ativa deve ser validada no servidor a cada acesso; não permitir acesso implícito a pessoas, inclusive se possuem vínculo em ambas as casas.
- A conta técnica SUPER_ADMIN e a identidade compartilhada exigem decisão explícita de escopo, auditoria e minimização; nenhuma consulta consolidada entre tesourarias foi solicitada.
- Utilizar somente dados fictícios até revisão completa de segurança, privacidade, acesso, retenção e operação. Nenhuma credencial ou banco local deve entrar no Git.

## Ciclo de vida e auditoria

Modelo abstrato comum para data_criacao, data_atualizacao, criado_por e atualizado_por, quando aplicável. Modelos com ciclo de vida usam ativo, data_ativacao e data_inativacao. Manter histórico próprio de eventos e vigências; não sobrescrever histórico de contribuições. A inativação de Trabalhador não inativa automaticamente Sócio.

## Transição da v0.2 para v0.3

1. Criar Instituição e vínculos de autorização por instituição.
2. Inventariar dados legados fictícios e definir explicitamente a instituição de destino para cada registro; evitar atribuição silenciosa ou duplicação de vínculos.
3. Planejar migrations em etapas, com backup e teste de bases novas e existentes. Relatar trabalhadores sem vínculo de Sócio e tratar inconsistências antes de impor nova regra; não criar valores financeiros inventados.
4. Adaptar permissões e todas as rotas do portal/admin antes de considerar isolamento concluído; testar acesso cruzado por função, usuário e instituição.
5. Preservar o comportamento atual válido, incluindo trabalhador atendido e IDE somente atendido, conforme [POC v0.1](poc-v01.md).
6. Entregar em PR com instruções Windows, testes automatizados e validação manual.

## Roadmap proposto

| Versão | Escopo |
| --- | --- |
| v0.1 | POC funcional — concluída |
| v0.2 | Interface própria — concluída |
| v0.3 | Multi-tenant, isolamento e base de auditoria |
| v0.4 | Trabalhadores, sócios, dirigentes e vínculos |
| v0.5 | Compromissos, mensalidades e pagamentos |
| v0.6 | Dashboard financeiro e relatórios |
| v0.7 | Portal do sócio e solicitações |
| v0.8 | Presença (quando validada) |
| v0.9 | Biblioteca, inscrições, IDEs e comunicações opcionais |
| v1.0 | Preparação e implantação institucional, após revisão de segurança |

As versões posteriores são planejamento, não funcionalidades disponíveis.


A v0.4.2 inclui manual estático Markdown, pelo portal autenticado, com arquivos permitidos explicitamente
e HTML bruto desabilitado. Matrícula e identidade do Sócio protegidas por validação de modelo,
unicidade e gatilhos SQLite (migration 0009). Veja [v0.4.2](poc-v042.md).

### Participações — v0.4.3

Pessoa, Sócio, Trabalhador e Participação permanecem entidades distintas. A função determina a natureza do vínculo com o grupo, sem Tipo editável. O tipo antigo é mantido em campo histórico interno. Veja [POC v0.4.3](poc-v043.md).


### Seleção pesquisável — v0.4.4

Widget reutilizável SearchSelect e endpoint GET com allowlist por módulo/campo, verificação da instituição ativa, ação e permissões sobre o modelo relacionado. O mesmo queryset é empregado no formulário e na busca; o ModelChoiceField valida o ID recebido. Resultados paginados (20 + 1 para detectar próxima página), com ordenação prefixo/nome/ID e normalização Unicode SQLite. Não há migration. Veja [POC v0.4.4](poc-v044.md).

Na v0.4.5, Tipo de atividade usa select tradicional com queryset institucional; o endpoint de autocomplete não oferece mais esse campo.

### Identidade do produto — v0.4.6

IVENA é o nome comercial da plataforma. CEAL e Luz de Maria continuam como instituições
distintas. A identidade é exibida por templates e arquivos estáticos, sem alteração do
modelo de dados, das permissões ou das rotas. Veja [POC v0.4.6](poc-v046.md).


### Financeiro — v0.5.0

Modelos financeiros próprios, dependentes de Sócio e Instituição, serviços atômicos
e interface restrita a Tesouraria/Administrador/superadministrador na instituição
autorizada com módulo habilitado. A competência é mensal; registro de valores
históricos e alocação única por mensalidade quitada integralmente. Doações separadas.
A migration 0011 não modifica os cadastros existentes. Veja [POC v0.5.0](poc-v050.md)
para decisões temporárias e limitações; relatórios avançados, correções financeiras,
portal do sócio e produção são fases posteriores.
