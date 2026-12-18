from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.urls import path
from gestao import views, help as help_views
from gestao.autocomplete import autocomplete_lookup

admin.site.site_header = "CEAL / LUZ — Administração"
admin.site.site_title = "CEAL / LUZ"
admin.site.index_title = "Gestão do sistema"

urlpatterns = [
    path("", login_required(views.dashboard), name="home"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("instituicao/selecionar/", views.selecionar_instituicao, name="selecionar_instituicao"),
    path("gestao/socios/sugerir-matricula/", views.matricula_sugerida, name="matricula_sugerida"),
    path("gestao/<slug:slug>/pesquisa/<slug:field>/", autocomplete_lookup, name="autocomplete_lookup"),
    path("gestao/<slug:slug>/", views.module_list, name="module_list"),
    path("gestao/<slug:slug>/novo/", views.module_form, name="module_add"),
    path("gestao/<slug:slug>/<int:pk>/", views.module_detail, name="module_detail"),
    path("gestao/<slug:slug>/<int:pk>/editar/", views.module_form, name="module_edit"),
    path("gestao/<slug:slug>/<int:pk>/excluir/", views.module_delete, name="module_delete"),
    path("ajuda/", help_views.help_index, name="help_index"),
    path("ajuda/<slug:slug>/", help_views.help_topic, name="help_topic"),
    path("admin/", admin.site.urls),
]
