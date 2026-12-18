# CEAL/LUZ — instruções do repositório

Preserve o monólito Django, SQLite para demonstração, isolamento institucional, perfis e módulos. Não use dados pessoais reais nem credenciais no código. Não realizar merge sem autorização do mantenedor.

## Definition of Done
- Regras de negócio validadas no backend; proteger vínculos entre instituições.
- Testar permissão por perfil e disponibilidade de módulo, incluindo URL direta e POST forjado.
- Escrever testes positivos e negativos; executar `python manage.py test`, `python manage.py check` e `python manage.py makemigrations --check --dry-run`.
- Revisar migrations, backup e preservação de histórico. Não excluir Sócio ou alterar sua matrícula/Pessoa. Ao reconstruir a tabela gestao_socio em migrations SQLite, reinstalar e testar os gatilhos da migration 0009. Portar os gatilhos antes de migrar para outro banco.
- Atualizar documentação técnica, regras de negócio, README quando necessário, manual do usuário em docs/manual e novidades quando houver mudança funcional.
- Abrir PR com escopo, testes, limitações e decisões. Dados fictícios apenas; sem merge automático.
