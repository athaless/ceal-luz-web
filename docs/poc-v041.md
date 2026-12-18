# POC v0.4.1 — Preparação para SaaS

## Objetivo
Separar autorização de usuário (perfil institucional), isolamento de dados (instituição ativa)
e disponibilidade de funcionalidades (módulos). Não implementar assinatura, contrato, preço,
limites de utilização ou faturamento nesta fase.

## Estrutura
- Modulo: catálogo de código, nome, disponibilidade da implementação e indicação de módulo essencial.
- Plano / PlanoModulo: conjunto de módulos de referência, sem preço ou assinatura.
- Instituicao.plano: plano opcional.
- InstituicaoModulo: configuração explícita por instituição/módulo (habilitado ou desabilitado),
  única por par. Sem configuração explícita, usa-se o plano selecionado; sem ambos, nega-se o módulo opcional.
- Catálogo técnico de módulos é somente leitura no Admin; mudanças de disponibilidade acompanham o software/migrations.
- Planos e configurações institucionais são gerenciados exclusivamente pelo superusuário técnico no Django Admin.
  Alterações administrativas seguem o log padrão do Django Admin, sem histórico comercial dedicado.

| Módulo | Funcionalidades | Dependência | Estado |
|---|---|---|---|
| pessoas | Pessoas | — | Essencial |
| associados | Sócios, Trabalhadores | Pessoas | Disponível |
| grupos | Tipos de atividade, Grupos | Associados | Disponível |
| participacoes | Participações | Grupos | Disponível |
| financeiro | Futuro módulo financeiro | Associados | Não implementado |
| biblioteca | Futuro catálogo | Pessoas | Não implementado |
| presenca | Futuro controle de presença | Participações | Não implementado |
| relatorios | Futuro painel avançado | Financeiro | Não implementado |

Desligar um módulo efetivamente desliga seus dependentes (inclusive transitivos) sem apagar
configurações ou dados; religá-lo restaura os dependentes que têm permissão de plano/override.
Os módulos essenciais disponíveis são obrigatórios. Módulos futuros indisponíveis não aparecem
no portal, mesmo se configurados. O cálculo é refeito a cada requisição, com cache apenas na requisição.
Novas funcionalidades devem se registrar em MODEL_FEATURES ou verificar explicitamente a mesma política.

## Migração
0008 cria catálogo e plano "Piloto institucional", habilitando os módulos entregues nas instituições
existentes. Não cria cobranças nem altera cadastros de domínio. Novas instituições sem plano
começam somente com Pessoas e podem receber plano ou configuração explícita.
A interface chama Atividades de "Tipos de atividade", sem alteração do modelo.

## Como testar (dados fictícios)
1. Atualize e migre conforme README. Verifique que as duas casas permanecem com os menus anteriores.
2. Como superusuário, acesse Módulos por instituição; adicione CEAL + Participações, desmarque Habilitado.
3. Selecione CEAL: menu, indicadores, lista de participantes do grupo e Minhas participações são ocultados.
   URLs diretas (lista, detalhe, novo, editar, excluir) retornam 403. Dados não são apagados.
4. Selecione Luz de Maria: Participações continua disponível para perfis autorizados.
5. Reabilite a configuração CEAL e confirme que os registros anteriores voltaram a aparecer.
6. Desabilite Sócios e trabalhadores no CEAL: Grupos e Participações também ficam indisponíveis.
   Reabilite ou remova a configuração explícita para retornar ao plano.
7. Um administrador local não acessa a configuração técnica. Mesmo com flag habilitada, usuário comum
   não recebe privilégios administrativos.
8. Para testar diferentes planos, crie um plano de referência no Admin com apenas Associados e associe uma
   instituição fictícia nova. Configure permissões de usuário separadamente.

## Limites e decisões
A configuração comercial não substitui o controle de perfis. O superusuário não contorna a habilitação
no portal de domínio, mas pode gerenciar configurações técnicas. Módulos desligados não são removidos
do banco nem dispensam regras de integridade: se um vínculo oculto impede inativação, reabilite-o
temporariamente para regularização autorizada. Comandos locais/ORM não são uma API comercial; a política
é aplicada ao portal e deve ser reutilizada em futuras rotas, APIs, relatórios e tarefas.
A v0.4.2 incluirá Central de Ajuda e documentação funcional contextual; o financeiro é v0.5.
