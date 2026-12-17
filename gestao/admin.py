from django.contrib import admin
from django.contrib.auth.admin import UserAdmin, GroupAdmin
from django.contrib.auth.models import User, Group as AuthGroup

from .models import Pessoa, Socio, Atividade, Grupo, Participacao


# Gestão de contas e privilégios fica exclusivamente com o superusuário.
class SuperuserOnlyMixin:
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


admin.site.unregister(User)
admin.site.unregister(AuthGroup)
admin.site.register(User, type("RestrictedUserAdmin", (SuperuserOnlyMixin, UserAdmin), {}))
admin.site.register(AuthGroup, type("RestrictedGroupAdmin", (SuperuserOnlyMixin, GroupAdmin), {}))


@admin.register(Pessoa)
class PessoaAdmin(admin.ModelAdmin):
    list_display = ("nome", "email", "telefone", "ativo")
    search_fields = ("nome", "email", "telefone")
    list_filter = ("ativo",)

    def get_exclude(self, request, obj=None):
        # Não exibir contas nem permitir associação POST por perfis operacionais.
        return None if request.user.is_superuser else ("usuario",)


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ("matricula", "pessoa", "ingresso", "ativo")
    search_fields = ("matricula", "pessoa__nome")
    list_filter = ("ativo",)
    autocomplete_fields = ("pessoa",)


@admin.register(Atividade)
class AtividadeAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "ativo")
    search_fields = ("codigo", "nome")
    list_filter = ("ativo",)


@admin.register(Grupo)
class GrupoAdmin(admin.ModelAdmin):
    list_display = ("nome", "atividade", "dia_semana", "horario", "modalidade", "ativo")
    search_fields = ("nome", "atividade__nome", "atividade__codigo")
    list_filter = ("atividade", "dia_semana", "modalidade", "ativo")
    autocomplete_fields = ("atividade",)


@admin.register(Participacao)
class ParticipacaoAdmin(admin.ModelAdmin):
    list_display = ("pessoa", "grupo", "tipo", "funcao", "entrada", "saida")
    search_fields = ("pessoa__nome", "grupo__nome")
    list_filter = ("tipo", "funcao", "grupo", ("saida", admin.EmptyFieldListFilter))
    autocomplete_fields = ("pessoa", "grupo")
    list_select_related = ("pessoa", "grupo")
