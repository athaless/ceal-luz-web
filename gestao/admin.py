"""Technical administration only; tenant-specific CRUD is provided by the portal."""
from django.contrib import admin
from django.contrib.auth.models import Group

from .models import Instituicao, AcessoInstitucional


# Never grant administrative console access based on legacy global groups/staff.
def technical_permission(request):
    return request.user.is_active and request.user.is_staff and request.user.is_superuser


admin.site.has_permission = technical_permission
admin.site.unregister(Group)


@admin.register(Instituicao)
class InstituicaoAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nome", "ativo")
    search_fields = ("codigo", "nome")
    list_filter = ("ativo",)


@admin.register(AcessoInstitucional)
class AcessoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "instituicao", "perfil", "ativo")
    list_filter = ("instituicao", "perfil", "ativo")
    search_fields = ("usuario__username", "instituicao__nome")
    autocomplete_fields = ("usuario", "instituicao")
