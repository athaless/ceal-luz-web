# Decisões da POC v0.1

A fundação Django/SQLite foi preservada. A POC concretiza a arquitetura conceitual
registrada em arquitetura.md; as decisões específicas abaixo complementam a proposta original.

- Pessoa tem vínculo opcional 1:1 com a conta Django. Um cadastro existe sem login.
- Sócio é cadastro complementar 1:1 com Pessoa, com matrícula única e data de ingresso.
- Atividade é o tipo de trabalho; Grupo é sua organização em dia, horário e modalidade.
- Participação liga Pessoa e Grupo com tipo (IDE ou trabalhador), função e datas.
  IDE é um tipo de participação, não uma segunda pessoa nem uma permissão.
  IDE só pode ter função Atendido; Trabalhador pode exercer qualquer função cadastrada,
  inclusive Atendido (por exemplo, dirigente em Saúde e atendido em Reiki).
- Uma pessoa pode acumular funções em um grupo e participar de vários grupos.
  A mesma combinação pessoa/grupo/tipo/função não pode ter dois vínculos abertos.
  Data de saída encerra um vínculo; não pode anteceder a entrada.
- Excluir entidades referenciadas é bloqueado para preservar os relacionamentos.
- Não exigimos vínculo de Sócio para ser trabalhador até validação da regra de negócio.
- SUPER_ADMIN é o superusuário do Django. Grupos de autorização Django implementam os
  demais perfis conforme a matriz do README; não se confundem com Grupos de trabalho.
  ADMIN pode operar todos os cadastros do domínio, mas não conceder privilégios.
  USUARIO vê apenas as próprias participações, diferentemente da proposta de acesso
  geral a Pessoas na arquitetura inicial, por privacidade.
- O dashboard apresenta contagens dos módulos permitidos e links para os cadastros.
  O Django Admin fornece formulários, validação, pesquisa, filtros e CRUD.
- A autorização dos perfis operacionais é por módulo, global, não por escopo de grupo.
  Não utilizar dados reais até validar regras de acesso por registro com a instituição.
- O seed é opcional, idempotente para os registros de demonstração e não cria credenciais.
- Status de atividade/pessoa/sócio/grupo não revoga acesso nem encerra participações automaticamente.
- Gestão de mensalidades e biblioteca, presença, inscrição e hospedagem ficam para etapas futuras.
