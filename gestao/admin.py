"""Technical administration only; tenant-specific CRUD is provided by the portal."""
from django.contrib import admin
from django.contrib.auth.models import Group

from .models import Instituicao, AcessoInstitucional, Modulo, Plano, PlanoModulo, InstituicaoModulo
from .features import modulos_habilitados


# Never grant administrative console access based on legacy global groups/staff.
def technical_permission(request):
    return request.user.is_active and request.user.is_staff and request.user.is_superuser


admin.site.has_permission = technical_permission
admin.site.unregister(Group)


class InstituicaoModuloInline(admin.TabularInline):
    model = InstituicaoModulo
    extra = 0
    autocomplete_fields = ("modulo",)


@admin.register(Instituicao)
class InstituicaoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "ativo", "plano", "modulos_efetivos")
    list_select_related = ("plano",)
    inlines = [InstituicaoModuloInline]

    @admin.display(description="Módulos efetivos (códigos)")
    def modulos_efetivos(self, obj):
        return ", ".join(sorted(modulos_habilitados(obj))) or "Nenhum"
    search_fields = ("codigo", "nome")
    list_filter = ("ativo",)


@admin.register(AcessoInstitucional)
class AcessoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "instituicao", "perfil", "ativo")
    list_filter = ("instituicao", "perfil", "ativo")
    search_fields = ("usuario__username", "instituicao__nome")
    autocomplete_fields = ("usuario", "instituicao")


@admin.register(Modulo)
class ModuloAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "disponivel", "essencial")
    list_filter = ("disponivel", "essencial")
    search_fields = ("codigo", "nome")
    readonly_fields = ("codigo", "nome", "disponivel", "essencial")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class PlanoModuloInline(admin.TabularInline):
    model = PlanoModulo
    autocomplete_fields = ("modulo",)
    extra = 1


@admin.register(Plano)
class PlanoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome")
    search_fields = ("codigo", "nome")
    inlines = [PlanoModuloInline]


@admin.register(InstituicaoModulo)
class InstituicaoModuloAdmin(admin.ModelAdmin):
    list_display = ("instituicao", "modulo", "habilitado", "efetivo")
    list_filter = ("instituicao", "modulo", "habilitado")
    search_fields = ("instituicao__nome", "modulo__nome")
    autocomplete_fields = ("instituicao", "modulo")
    list_select_related = ("instituicao", "modulo")

    @admin.display(boolean=True, description="Acesso efetivo")
    def efetivo(self, obj):
        return obj.modulo.codigo in modulos_habilitados(obj.instituicao)
