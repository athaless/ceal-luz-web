# CEAL / LUZ — Sistema de gestão institucional

**POC v0.3** — Django 5.2 LTS, templates HTML e SQLite (Python 3.12 ou 3.13 recomendado).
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

1. Entrar com o superusuário, selecionar a instituição e consultar os cinco cadastros.
2. Cadastrar uma Pessoa e criar seu vínculo administrativo de Sócio.
3. Cadastrar uma Atividade e um ou mais Grupos; cada grupo pertence à atividade.
4. Registrar a Pessoa como IDE (somente função Atendido) ou Trabalhador (qualquer função,
   inclusive Atendido). Exemplo: Trabalhador/Dirigente em Saúde e Trabalhador/Atendido em Reiki.
5. Pesquisar, filtrar, consultar, adicionar e alterar os cadastros pela interface própria do CEAL/LUZ.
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

| Perfil | Pessoas | Sócios | Atividades | Grupos | Participações |
|---|---|---|---|---|---|
| SUPER_ADMIN (superusuário nativo) | CRUD | CRUD | CRUD | CRUD | CRUD |
| ADMIN | CRUD | CRUD | CRUD | CRUD | CRUD |
| SECRETARIA | C/R/U | C/R/U | C/R/U | C/R/U | C/R/U |
| TESOURARIA | R | C/R/U | — | — | — |
| COORDENADOR | R | — | R | R | C/R/U |
| USUARIO | — | — | — | — | Apenas os próprios vínculos no dashboard |

C = criar, R = consultar/pesquisar, U = alterar, D = excluir. Os perfis operacionais têm acesso apenas aos módulos autorizados da instituição selecionada,
ainda não são limitados a grupos de trabalho específicos. O acesso é validado pelo backend Django.

## Testes

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

## Limitações e próximo passo

A POC v0.3 oferece interface própria, com menu lateral, dashboard e cadastros de Pessoas,
Sócios, Atividades, Grupos e Participações. A administração técnica de usuários e perfis
continua no Django Admin, reservado ao superusuário técnico. Os cadastros de domínio ficam exclusivamente no portal.
Ainda não há cadastro formal de Trabalhador, dirigente único, mensalidades, doações, biblioteca, presença, autoinscrição, recuperação de senha por e-mail,
auditoria institucional completa ou restrições por grupo de trabalho. O campo ativo dos cadastros de domínio é informativo; para bloquear acesso a uma casa, desative o Acesso institucional, ou desative a conta para bloquear login em todas.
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
