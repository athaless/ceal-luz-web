# POC v0.3 — Separação institucional

## Implementação

- Instituições CEAL e Luz de Maria na mesma base SQLite, dados institucionais sempre associados a uma instituição.
- Conta Django global; vínculo AcessoInstitucional único por conta/casa, perfil local e estado ativo.
- Seleção de casa por POST protegido por CSRF; o servidor revalida acesso a cada requisição. Sem seleção, nenhuma consulta institucional é liberada. Se houver apenas uma casa autorizada, ela é escolhida inicialmente.
- Listas, buscas, detalhes, indicadores, participações pessoais, formulários e vínculos limitados à casa ativa. IDs de outra casa não dão acesso.
- Perfil técnico superusuário pode selecionar todas as casas ativas. Django Admin restrito ao técnico; operações de domínio ficam no portal.
- Cadastro Pessoa separado por instituição para evitar compartilhamento implícito de dados pessoais. Uma conta pode estar vinculada a uma Pessoa em cada casa; identidade única global independente de login não está implementada.
- Datas de criação/alteração/ativação/inativação nos cadastros e eventos do portal com tipo, data, conta e ID. Não há histórico de valores anteriores nem interface de auditoria completa; alterações fora do portal não geram eventos automaticamente.
- Códigos de atividade, nomes de grupos e matrículas são únicos dentro da instituição, não globalmente.
- Migrations preservam os dados existentes numa instituição de legado, sem assumir que pertençam a CEAL ou LUZ. Nenhuma autorização global antiga é copiada. Datas de criação dos registros antigos representam a migração; datas históricas desconhecidas de ativação/inativação ficam vazias.

## Validação local

1. Faça backup do SQLite e aplique migrations conforme README.
2. Entre como superusuário. Se houver mais de uma instituição, selecione CEAL.
3. Cadastre dados fictícios e alterne para Luz de Maria; os registros anteriores não aparecem.
4. Pelo Django Admin, crie uma conta normal (sem staff e sem superusuário), conceda ADMIN no CEAL e USUARIO no LUZ.
5. Entre com essa conta, teste a seleção, o menu e a tentativa de abrir URL de outro perfil/casa. Revogue o vínculo e confirme que não é mais possível selecionar essa casa.
6. Opcionalmente, use seed_demo --instituicao ceal e seed_demo --instituicao luz para os dados fictícios.
7. Execute manage.py check, manage.py makemigrations --check --dry-run e manage.py test.

## Limites

A separação é lógica, não são bancos independentes. Os controles do portal e as validações de modelo não substituem uma política de isolamento no banco: bulk_create, QuerySet.update e SQL direto podem contornar validações de modelo; não use tais operações de escrita para dados institucionais. Não é uma versão para produção. Revisar isolamento, concorrência, privacidade, backups, auditoria e retenção antes de dados reais. Perfis são fixos por casa e ainda não existe restrição por grupo de trabalho; exclusão física permitida pelos perfis autorizados continua na POC.

## Próximas entregas

- v0.4: Trabalhador formal (necessariamente Sócio da mesma instituição), responsável único por grupo, funções operacionais distintas de atendimento e participação de estudantes.
- v0.5: contribuição recorrente/espontânea, vigências e mensalidades com isenção/abono; pagamento e alocação, doações em separado.
- Depois: relatórios, auditoria completa, solicitações de reajuste, biblioteca e presença, conforme priorização.
