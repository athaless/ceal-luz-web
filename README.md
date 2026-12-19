# IVENA — Gestão de instituições e comunidades

**POC v0.5.0** — Django 5.2 LTS, templates HTML e SQLite (Python 3.12 ou 3.13 recomendado).
IVENA (i-VÊ-na) é o nome do produto antes chamado CEAL/LUZ. CEAL e Luz de Maria continuam sendo instituições independentes; o repositório permanece `athaless/ceal-luz-web`.

A documentação de domínio permanece em [docs](docs/). A [arquitetura-alvo multi-tenant](docs/arquitetura.md) e as [regras de negócio revisadas](docs/regras-negocio.md) orientam as próximas entregas; a separação institucional já está implementada. A POC destina-se exclusivamente à demonstração local com dados fictícios.

## Executar no Windows (PowerShell)

Na pasta do repositório, execute:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py seed_demo --instituicao ceal
.\.venv\Scripts\python.exe manage.py seed_demo --instituicao luz
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Se tiver Python 3.12, substitua `-3.13` por `-3.12`. Se já tiver ambiente virtual e superusuário,
não precisa recriá-los. O comando de seed é opcional e não cria contas nem senhas. Use o usuário
e a senha escolhidos em `createsuperuser`.

- [Login e dashboard](http://127.0.0.1:8000/)
- [Administração](http://127.0.0.1:8000/admin/)

Para parar o servidor, pressione Ctrl+C. O SQLite é criado em `db.sqlite3` após as migrations.
Antes de atualizar uma base existente, pare o servidor e faça uma cópia local do arquivo.
A base SQLite, o ambiente virtual e segredos não devem ser versionados.

## O que demonstrar

1. Entrar com o superusuário, selecionar a instituição e consultar os seis cadastros.
2. Cadastrar uma Pessoa e criar seu vínculo administrativo de Sócio, modalidade Mensal ou Isento para trabalhadores.
3. Cadastrar o Trabalhador vinculado ao Sócio. Cadastrar uma Atividade e um ou mais Grupos ativos com dirigente responsável.
4. Registrar, quando desejado, a participação nominal como IDE/Atendido, Estudante/Estudante ou Trabalhador (inclusive Atendido ou Estudante).
5. Pesquisar, filtrar, consultar, adicionar e alterar os cadastros pela interface própria da IVENA.
   Abra um Grupo de trabalho para consultar as participações abertas desse grupo.
6. Encerrar um vínculo preenchendo a data de saída. O histórico permanece.
7. Criar um usuário comum no Admin, conceder Acesso institucional e vinculá-lo a uma Pessoa da mesma casa (campo Conta de acesso);
   ao entrar com esse usuário, verificar que ele vê somente suas próprias participações.

## Perfis

O superusuário técnico acessa o Django Admin e cria contas, instituições e vínculos em
**Acessos institucionais**. Para cada conta, escolha a instituição e exatamente um perfil.
Não marque staff ou superusuário para usuários operacionais. Grupos globais do Django da
v0.2 não concedem acesso na v0.3. Só o superusuário gerencia contas, acessos e o vínculo
Pessoa–Usuário. Um login pode ter um perfil distinto em cada casa.
Desde a v0.4.1, o acesso também depende dos módulos habilitados para a casa (veja
[configuração de módulos](docs/poc-v041.md)). Pessoas é o núcleo obrigatório.

| Perfil | Pessoas | Sócios | Trabalhadores | Atividades | Grupos | Participações |
|---|---|---|---|---|---|---|
| SUPER_ADMIN (superusuário nativo) | CRUD | C/R/U | C/R/U | CRUD | CRUD | CRUD |
| ADMIN | CRUD | C/R/U | C/R/U | CRUD | CRUD | CRUD |
| SECRETARIA | C/R/U | C/R/U | C/R/U | C/R/U | C/R/U | C/R/U |
| TESOURARIA | R | C/R/U | C/R/U | — | — | — |
| COORDENADOR | R | — | R | R | R | C/R/U |
| USUARIO | — | — | — | — | — | Apenas os próprios vínculos no dashboard |

C = criar, R = consultar/pesquisar, U = alterar, D = excluir. Os perfis operacionais têm acesso apenas aos módulos autorizados da instituição selecionada,
ainda não são limitados a grupos de trabalho específicos. O acesso é validado pelo backend Django.

## Testes

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

## Limitações e próximo passo

A POC v0.5.0 oferece interface própria, com menu lateral, dashboard e cadastros de Pessoas,
Sócios, Trabalhadores, Atividades, Grupos e Participações. A administração técnica de usuários e perfis
continua no Django Admin, reservado ao superusuário técnico. Os cadastros de domínio ficam exclusivamente no portal.
Ainda não há compromissos com valor e vigência, mensalidades, doações, biblioteca, presença, autoinscrição, recuperação de senha por e-mail,
auditoria institucional completa ou restrições por grupo de trabalho. O estado ativo de Sócio e Trabalhador é validado nas regras de vínculo; para bloquear acesso a uma casa, desative o Acesso institucional, ou desative a conta para bloquear login em todas.
Antes de uso real, revisar privacidade, minimização de dados, perfis e escopo, retenção,
HTTPS, backups, segredos, auditoria e PostgreSQL para concorrência. Não exponha o servidor
de desenvolvimento nem use dados pessoais reais nesta etapa.

Veja [decisões da POC v0.1](docs/poc-v01.md) e [interface v0.2](docs/poc-v02.md).

## Atualização da v0.2

Pare o servidor com Ctrl+C. Na pasta do projeto, com a branch v0.3 baixada:

```powershell
if (Test-Path db.sqlite3) { Copy-Item db.sqlite3 ("db-backup-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3") }
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Mantenha o backup fora do Git (por exemplo, mova-o para uma pasta local de backups).
O superusuário anterior continua válido. Se houver cadastros anteriores, ficarão na instituição
**Demonstração anterior (legado)**, sem atribuição automática às casas reais. CEAL e Luz de Maria
são criadas vazias. Nenhum perfil antigo é convertido automaticamente: conceda acesso explícito
no Admin, se necessário. A migração de dados não é reversível; restaure o backup para voltar à v0.2.
Veja [detalhes da v0.3](docs/poc-v03.md).

## Atualização da v0.3 para v0.4

Pare o servidor, faça backup do banco, obtenha a branch v0.4 e execute:

```powershell
git fetch origin
git switch --track origin/feature/poc-v04
if (Test-Path db.sqlite3) { Copy-Item db.sqlite3 ("db-backup-v03-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3") }
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

A migração preserva os cadastros e não gera cobranças. Revise sócios com modalidade
A definir, participações antigas pendentes e grupos sem dirigente. Se precisar voltar à
v0.3, restaure o backup; a migração de dados é irreversível.
Veja [POC v0.4](docs/poc-v04.md).


## Atualização da v0.4 para v0.4.1

Pare o servidor, confira se está na branch v0.4.1 e faça backup:

```powershell
git fetch origin
git switch --track origin/feature/poc-v041
if (Test-Path db.sqlite3) { Copy-Item db.sqlite3 ("db-backup-v04-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3") }
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Com superusuário, acesse **Módulos por instituição** e cadastre uma configuração para a
casa e o módulo Participações. Desmarque Habilitado; o menu e o acesso por URL passam a
ser bloqueados nessa casa, inclusive para superusuário no portal. Reative para restaurar
o acesso aos dados preservados. Os cadastros existentes recebem o plano piloto sem
cobrança. Novas instituições sem plano têm somente o núcleo Pessoas.


## Atualização para v0.4.2

Pare o servidor e faça backup do SQLite. Baixe a branch v0.4.2 e instale as dependências
(agora inclui markdown-it-py), aplique migrations e rode testes:

```powershell
git fetch origin
git switch --track origin/feature/poc-v042
Copy-Item db.sqlite3 ("db-backup-v041-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3")
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

A Central de Ajuda fica no menu lateral. O manual está em docs/manual.
No cadastro de Sócios, a matrícula é sugerida a partir da data de ingresso,
permanece editável antes de salvar e depois é imutável. Sócio não pode ser excluído.
Veja [POC v0.4.2](docs/poc-v042.md) e [Definition of Done](AGENTS.md).


## Atualização para v0.4.3

Pare o servidor e faça backup do SQLite antes de aplicar a migration 0010.
Na branch desta versão, execute:

```powershell
Copy-Item db.sqlite3 ("db-backup-v042-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3")
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Se a migration indicar duplicidades abertas da mesma pessoa/grupo/função, volte
à versão anterior e regularize conscientemente os registros conflitantes; a
migration interrompe sem excluir registros. Veja [POC v0.4.3](docs/poc-v043.md).


## Atualização para v0.4.4

Atualize o código e execute `python manage.py migrate`, `python manage.py test` e
`python manage.py runserver`. A v0.4.4 não acrescenta migrations nem dependências; se
vier de v0.4.2 ou anterior, siga as instruções de backup e migration 0010 da v0.4.3.
Os campos de seleção pesquisáveis exigem JavaScript. Veja [POC v0.4.4](docs/poc-v044.md).

## Atualização para v0.4.5

Refinamento do cadastro de grupos: Tipo de atividade utiliza seleção tradicional. Sem migrations ou dependências novas.

## Atualização para v0.4.6

Nova identidade IVENA, sem migrations nem dependências novas. Atualize o código,
reinicie o servidor e recarregue a página (Ctrl+F5). Veja [POC v0.4.6](docs/poc-v046.md).


## Atualização para v0.5.0 — Financeiro

Faça backup local do SQLite antes de migrar. A migration 0011 disponibiliza o
Financeiro no plano Piloto, respeitando overrides e dependências; não cria valores
ou cobranças automaticamente. O perfil Tesouraria pode registrar compromissos,
gerar mensalidades e receber, abonar ou registrar doações somente na casa autorizada.
Use dados fictícios. Veja [POC v0.5.0](docs/poc-v050.md) e [manual do Financeiro](docs/manual/financeiro.md).

```powershell
Copy-Item db.sqlite3 ("db-backup-v050-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3")
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```
