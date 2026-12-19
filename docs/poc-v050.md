# POC v0.5.0 — Financeiro

Primeira tesouraria operacional da IVENA. Dados fictícios exclusivamente; não é contabilidade completa nem integração bancária.

## Arquitetura e acesso

A camada financeira utiliza o monólito Django e os vínculos institucionais existentes. Os modelos `CompromissoContribuicao`, `Mensalidade`, `Pagamento`, `AlocacaoPagamento` e `Doacao` ficam no app gestao, separados em financeiro_models.py. Serviços transacionais em financeiro.py; views e forms próprios. Nenhum CRUD financeiro genérico nem registro no Django Admin.

O perfil Tesouraria, Administrador ou superadministrador técnico pode acessar o financeiro da instituição selecionada e autorizada, desde que o módulo Financeiro esteja disponível, habilitado e sua dependência Associados ativa. Outros perfis não veem menu ou dados. POST financeiro exige CSRF e identificador da instituição ativa. Listas, consultas, serviços e seleção de mensalidades filtram relacionamentos pelo mesmo escopo.

Migration 0011 cria tabelas (não altera Sócio nem seus gatilhos de matrícula), torna o módulo disponível e o inclui no plano Piloto existente, preservando overrides. Planos customizados continuam dependendo da configuração do superadministrador. Não cria contribuições, valores, cobranças ou credenciais automaticamente.

## Decisões provisórias para homologação

- Vigência é mensal, primeiro dia da competência; o último compromisso anterior ou igual ao mês é aplicado. Valor individual positivo para Mensal, zero para Isento e Espontânea. Dia de vencimento de 1 a 28, sugestão inicial 10. A vigência é imutável; só se registra uma posterior à última e aos títulos existentes.
- O cadastro de Sócio continua sendo a fonte da modalidade e situação *atuais*. Não se altera a modalidade através de um pagamento. Alteração de modalidade requer cadastrar nova vigência (salvo espontâneo, que não gera cobranças); inconsistência com a modalidade vigente bloqueia geração para esse sócio. Selecione explicitamente a competência para início da nova contribuição.
- Geração manual para o mês selecionado, recorrente sob demanda, considerando sócios hoje ativos com pessoa ativa e ingresso até a competência. O mês de ingresso é integral, sem rateio. Não se tenta inferir retrospectivamente o estado histórico de ativação; títulos antigos e já antecipados nunca são apagados, inclusive após inativação.
- Isenções exigem vigência zero e produzem mensalidade Isenta sem recebimento. Sócio sem compromisso válido aparece como pendência na visão financeira e não tem valor inventado.
- Pagamento é recebimento integral de uma ou mais mensalidades abertas do mesmo sócio, inclusive inativo. Total calculado no servidor; cada alocação é única por título. Não existe quitação parcial, saldo excedente ou estorno nesta POC. Data real não futura. Abono integral exige motivo, preserva valor original e não registra recebimento.
- Doação tem data, valor positivo, forma e identificação textual opcional; não se aloca a títulos e não exige Pessoa cadastrada. Sem detecção automática de lançamentos de doação duplicados; conferir antes de confirmar.
- Visão financeira por competência e entradas por data real; não confundir os totais. Histórico básico por sócio; listas por mês paginadas. Não há relatório contábil, recibo oficial, exportação ou portal do sócio.
- Sem alteração/exclusão de registros financeiros pelo portal. Modelos e constraints validam valores, vínculos e unicidade. Operações de geração, recebimento e abono são atômicas; SQLite pode reportar bloqueio e exigir nova tentativa após revisão. Antes de produção, revisar concorrência, correções/estornos auditáveis, backups e privacidade.

## Windows

Pare o servidor, atualize o código, faça cópia local de db.sqlite3 e execute:

```powershell
Copy-Item db.sqlite3 ("db-backup-v050-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".sqlite3")
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Não reverta a migration 0011 em uma base com lançamentos: a reversão removeria as novas tabelas. Para testes, prefira banco de demonstração e backup. Consulte a [Central de Ajuda — Financeiro](manual/financeiro.md).

A conta da futura testadora e o deploy externo serão discutidos em outra etapa.
