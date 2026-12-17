from django.shortcuts import render
from django.urls import reverse

from .models import Pessoa, Socio, Atividade, Grupo, Participacao


def dashboard(request):
    user = request.user
    cards = []
    modules = [
        (Pessoa, "Pessoas", Pessoa.objects.filter(ativo=True)),
        (Socio, "Sócios", Socio.objects.filter(ativo=True)),
        (Atividade, "Atividades", Atividade.objects.filter(ativo=True)),
        (Grupo, "Grupos", Grupo.objects.filter(ativo=True)),
        (Participacao, "Participações abertas", Participacao.objects.filter(saida__isnull=True)),
    ]
    if user.is_staff:
        for model, title, queryset in modules:
            name = model._meta.model_name
            if user.has_perm(f"gestao.view_{name}") or user.has_perm(f"gestao.change_{name}"):
                cards.append({
                    "title": title, "count": queryset.count(),
                    "url": reverse(f"admin:gestao_{name}_changelist"),
                })
    # Contas comuns só recebem seus próprios vínculos, nunca dados de terceiros.
    pessoais = Participacao.objects.filter(pessoa__usuario=user).select_related("grupo", "grupo__atividade")
    return render(request, "home.html", {
        "cards": cards,
        "pessoais": pessoais,
        "perfis": user.groups.order_by("name").values_list("name", flat=True),
    })
