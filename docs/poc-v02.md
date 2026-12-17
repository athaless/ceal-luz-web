# POC v0.2 — Interface institucional

Mantém a arquitetura da v0.1, Django 5.2 e SQLite. Nenhuma alteração de esquema.

- Login e dashboard próprios, navegação lateral e layout responsivo.
- Cinco módulos com listagem paginada, busca, filtros, detalhes, criação, edição e exclusão confirmada.
- Grupos de trabalho mostram participações abertas (apenas para quem pode visualizar participações).
- Regras de acesso verificadas no servidor em todas as rotas, independentemente da navegação visível.
- Superusuário ainda é o único autorizado a associar um login a Pessoa; operações de conta
  e perfis permanecem no Django Admin.
- Usuários comuns veem suas próprias participações, não o cadastro global.
- Exclusões referenciadas são bloqueadas; CSRF protegido pelo Django.
- Identidade visual provisória em verde, com monograma textual CL, sem logotipo oficial.
- Acessos por módulo seguem a matriz da v0.1; restrições por grupo/registro ainda pendentes.
- CSS local sem framework ou CDN. Não há API separada, dependência frontend ou nova migration.

## Atualizar v0.1

Com servidor parado, na pasta do projeto:

```powershell
git fetch origin
git switch --track origin/feature/poc-v02
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Se já existir a branch local, use `git switch feature/poc-v02` e `git pull`.
Use somente dados fictícios; não execute seed novamente para testar a interface.
