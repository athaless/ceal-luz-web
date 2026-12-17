from django.db import migrations


# "USUARIO" não tem acesso administrativo. SUPER_ADMIN é o is_superuser nativo.
ROLES = {
    "ADMIN": {model: ("add", "change", "delete", "view") for model in
              ("pessoa", "socio", "atividade", "grupo", "participacao")},
    "SECRETARIA": {model: ("add", "change", "view") for model in
                   ("pessoa", "socio", "atividade", "grupo", "participacao")},
    "TESOURARIA": {"pessoa": ("view",), "socio": ("add", "change", "view")},
    "COORDENADOR": {"pessoa": ("view",), "atividade": ("view",), "grupo": ("view",),
                    "participacao": ("add", "change", "view")},
    "USUARIO": {},
}


def criar_perfis(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")
    db = schema_editor.connection.alias
    for name, modules in ROLES.items():
        group, _ = Group.objects.using(db).get_or_create(name=name)
        for model, actions in modules.items():
            ct, _ = ContentType.objects.using(db).get_or_create(app_label="gestao", model=model)
            for action in actions:
                # Na primeira migração, post_migrate ainda não gerou essas permissões.
                perm, _ = Permission.objects.using(db).get_or_create(
                    content_type=ct, codename=f"{action}_{model}",
                    defaults={"name": f"Can {action} {model}"},
                )
                group.permissions.add(perm)


class Migration(migrations.Migration):
    dependencies = [
        ("gestao", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [
        # Intencionalmente não removemos grupos/usuários se a migration for revertida.
        migrations.RunPython(criar_perfis, migrations.RunPython.noop),
    ]
