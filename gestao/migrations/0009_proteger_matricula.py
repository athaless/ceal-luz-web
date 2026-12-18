"""SQLite is the POC database; keep identity guards after future table rebuilds."""
from django.db import migrations


def instalar_guardas(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        raise NotImplementedError("Portar os gatilhos de matrícula para o novo banco antes de migrar.")
    schema_editor.execute("""
        CREATE TRIGGER gestao_socio_identidade_imutavel
        BEFORE UPDATE ON gestao_socio
        WHEN NEW.matricula IS NOT OLD.matricula OR NEW.pessoa_id IS NOT OLD.pessoa_id
          OR NEW.instituicao_id IS NOT OLD.instituicao_id OR NEW.id IS NOT OLD.id
        BEGIN SELECT RAISE(ABORT, 'Identidade e matrícula do sócio são imutáveis'); END
    """)
    schema_editor.execute("""
        CREATE TRIGGER gestao_socio_sem_exclusao
        BEFORE DELETE ON gestao_socio
        BEGIN SELECT RAISE(ABORT, 'Sócio não pode ser excluído'); END
    """)


def remover_guardas(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        schema_editor.execute("DROP TRIGGER IF EXISTS gestao_socio_identidade_imutavel")
        schema_editor.execute("DROP TRIGGER IF EXISTS gestao_socio_sem_exclusao")


class Migration(migrations.Migration):
    dependencies = [("gestao", "0008_configuracao_modulos")]
    operations = [migrations.RunPython(instalar_guardas, remover_guardas)]
