# POC v0.4 — Gestão institucional

## O que mudou
- Sócio tem modalidade Mensal, Isento, Espontânea ou A definir (cadastro ainda não classificado). Trabalhador ativo exige sócio ativo Mensal ou Isento da mesma instituição. A modalidade é somente classificação cadastral nesta fase, sem valor, vigência ou cobrança.
- Trabalhador é um vínculo 0:1 por sócio; tem ingresso, estado independente, datas de ativação/inativação e eventos básicos de cadastro. Não é possível excluir trabalhador pelo portal, trocar o seu sócio ou trocar a pessoa de sócio com histórico de trabalhador.
- O dirigente responsável é uma referência única no grupo, diferente da função operacional de uma participação. Um trabalhador ativo pode responder por vários grupos. Novo grupo ativo exige dirigente; grupo inativo pode não ter. Grupos anteriores sem referência permanecem visíveis como pendentes.
- Participações de trabalhador exigem cadastro formal ativo. IDE tem função Atendido, estudante/participante tem função Estudante, trabalhador pode assumir funções operacionais, Atendido ou Estudante. O registro nominal de visitantes não é obrigatório.
- Para inativar trabalhador, encerre suas participações abertas do tipo Trabalhador e transfira ou remova suas responsabilidades (para grupo ativo, substitua o dirigente ou inative o grupo). Sócio permanece ativo. Sócio com trabalhador ativo não pode ser inativado ou ter modalidade espontânea/indefinida.
- ADMIN, SECRETARIA e TESOURARIA podem cadastrar/alterar trabalhadores, COORDENADOR consulta, USUARIO não acessa o cadastro. Não há exclusão de trabalhador pelo portal, inclusive para superusuário.
- Reutilização do isolamento institucional da v0.3 em listas, formulários, vínculos e URLs. Não há autorização automática pela função em grupo.

## Migração dos dados anteriores
A migration 0007 mantém pessoas, sócios, atividades, grupos e participações. Para sócio ativo com participação de trabalhador aberta, infere o vínculo formal de trabalhador e classifica o sócio como Mensal, sem definir valor ou gerar cobrança. O ingresso inferido é a primeira entrada aberta ou a data de ingresso como sócio, a que for posterior; datas históricas de ativação ficam vazias. Revise essas inferências com a administração, inclusive se a modalidade correta é Isento. Sócios sem evidência ficam A definir.
Participação anterior de trabalhador sem sócio ativo não cria sócio, matrícula ou compromisso automaticamente: fica sinalizada para regularização. Cadastre o vínculo correto ou encerre a participação, preservando o histórico. Não se presume dirigente a partir da função antiga de participação; indique-o no cadastro do grupo.
Backup obrigatório antes de migrar. Data migration irreversível.

## Teste manual (dados fictícios)
1. Selecione CEAL; cadastre pessoa e sócio espontâneo. Tente cadastrá-lo como trabalhador: não deve estar disponível.
2. Altere modalidade para Isento, crie trabalhador e atribua-o como dirigente de dois grupos ativos.
3. Registre trabalhador como Atendido em outro grupo e estudante não trabalhador num grupo de estudo.
4. Tente inativar trabalhador com atribuições abertas. Substitua os dirigentes ou inative os grupos e retire as atribuições; encerre as participações; então inative e reative o trabalhador. O sócio permanece ativo.
5. Alterne para LUZ e confirme ausência dos registros do CEAL.
6. Verifique grupos antigos pendentes de dirigente, participações antigas pendentes e modalidades A definir.

## Limitações
Dados fictícios apenas. Compromisso financeiro com vigência/valor, competências, pagamentos, doações e relatórios ficam para v0.5+. Histórico de eventos é básico, não guarda versão integral dos dados; datas de ativação/inativação registram a última ocorrência. Não há histórico completo da troca de dirigente, aprovação de ingresso, frequência ou per-grupo ACL. Participação referencia Pessoa e Grupo; o vínculo de trabalhador é verificado via Sócio, não por FK direta. Não há restrições cruzadas no banco para todos os invariantes; bulk_create, QuerySet.update e SQL direto podem contornar as validações. Para produção, revisar transações concorrentes, acesso, privacidade, auditoria, backups e retenção.

## Correção após teste funcional
Pessoa não pode ser inativada enquanto tiver sócio ativo ou participação aberta (IDE, estudante ou trabalhador).
Sócio ativo, trabalhador ativo, dirigente e participação aberta exigem pessoa ativa. Registros já encerrados continuam preservados.
Se a versão anterior permitiu inativar uma pessoa com vínculo ativo, reative a pessoa pelo portal e repita o teste; o patch não altera automaticamente os dados existentes.
As validações são de modelo/portal, sem alteração de esquema. A conta de acesso continua independente.
