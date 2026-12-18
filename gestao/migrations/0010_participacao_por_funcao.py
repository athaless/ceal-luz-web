from django.db import migrations, models
from django.db.models import Count, Q


def verificar_duplicidades(apps, schema_editor):
    Participacao = apps.get_model("gestao", "Participacao")
    duplicadas = (Participacao.objects.using(schema_editor.connection.alias)
                  .filter(saida__isnull=True).values("pessoa_id", "grupo_id", "funcao")
                  .annotate(total=Count("pk")).filter(total__gt=1))
    if duplicadas.exists():
        ids = list(duplicadas[:10])
        raise RuntimeError(
            "Existem participações abertas da mesma pessoa/grupo/função com tipos diferentes. "
            "Na versão anterior, encerre conscientemente os vínculos duplicados antes de migrar; "
            f"nenhum registro será descartado. Identificadores: {ids}"
        )


class Migration(migrations.Migration):
    dependencies = [("gestao", "0009_proteger_matricula")]
    operations = [
        migrations.RunPython(verificar_duplicidades),
        migrations.RemoveConstraint(model_name="participacao", name="participacao_tipo_funcao"),
        migrations.RemoveConstraint(model_name="participacao", name="participacao_aberta_unica"),
        migrations.RenameField(model_name="participacao", old_name="tipo", new_name="tipo_legado"),
        migrations.AlterField(model_name="participacao", name="tipo_legado",
                              field=models.CharField(max_length=12, blank=True, default="", editable=False)),
        migrations.AlterField(model_name="participacao", name="funcao", field=models.CharField(
            "função", max_length=16, choices=[("atendido", "Atendido"), ("estudante", "Estudante / participante"),
                ("dirigente", "Dirigente"), ("facilitador", "Facilitador"), ("operador", "Operador de TI"),
                ("palestrante", "Palestrante"), ("trabalhador", "Trabalhador"), ("coordenador", "Coordenador")],
            help_text="Atendido ou Estudante: qualquer pessoa ativa. Funções de trabalho exigem vínculo de trabalhador ativo nesta instituição.")),
        migrations.AddConstraint(model_name="participacao", constraint=models.CheckConstraint(
            condition=Q(funcao__in=["atendido", "estudante", "dirigente", "facilitador", "operador", "palestrante", "trabalhador", "coordenador"]),
            name="participacao_funcao_valida")),
        migrations.AddConstraint(model_name="participacao", constraint=models.UniqueConstraint(
            fields=["pessoa", "grupo", "funcao"], condition=Q(saida__isnull=True), name="participacao_aberta_unica",
            violation_error_message="Esta pessoa já possui uma participação aberta neste grupo com esta função. Edite o cadastro existente.")),
    ]
