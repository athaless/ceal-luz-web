from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.urls import path
from gestao.views import dashboard

admin.site.site_header = "CEAL / LUZ — Administração"
admin.site.site_title = "CEAL / LUZ"
admin.site.index_title = "Gestão do sistema"

urlpatterns = [
    path("", login_required(dashboard), name="home"),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
]
