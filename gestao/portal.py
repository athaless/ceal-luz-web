"""Registry and authorization helpers for the institutional interface."""
from dataclasses import dataclass
from django.http import Http404
from django.urls import reverse

from .models import Pessoa, Socio, Atividade, Grupo, Participacao


@dataclass(frozen=True)
class Modulo:
    model: type
    title: str
    singular: str
    icon: str
    fields: tuple
    columns: tuple
    search: tuple
    related: tuple = ()
    parents: tuple = ()


MODULOS = {
    "pessoas": Modulo(Pessoa, "Pessoas", "Pessoa", "people",
        ("nome", "email", "telefone", "ativo", "usuario"),
        (("nome", "Nome"), ("email", "E-mail"), ("telefone", "Telefone"), ("ativo", "Situação")),
        ("nome", "email", "telefone")),
    "socios": Modulo(Socio, "Sócios", "Sócio", "member",
        ("pessoa", "matricula", "ingresso", "ativo"),
        (("matricula", "Matrícula"), ("pessoa", "Pessoa"), ("ingresso", "Ingresso"), ("ativo", "Situação")),
        ("matricula", "pessoa__nome"), ("pessoa",), (Pessoa,)),
    "atividades": Modulo(Atividade, "Atividades", "Atividade", "activity",
        ("codigo", "nome", "descricao", "ativo"),
        (("codigo", "Código"), ("nome", "Nome"), ("ativo", "Situação")),
        ("codigo", "nome", "descricao")),
    "grupos": Modulo(Grupo, "Grupos de trabalho", "Grupo de trabalho", "group",
        ("atividade", "nome", "dia_semana", "horario", "modalidade", "ativo"),
        (("nome", "Grupo"), ("atividade", "Atividade"), ("dia_semana", "Dia"), ("horario", "Horário"),
         ("modalidade", "Modalidade"), ("ativo", "Situação")),
        ("nome", "atividade__nome", "atividade__codigo"), ("atividade",), (Atividade,)),
    "participacoes": Modulo(Participacao, "Participações", "Participação", "link",
        ("pessoa", "grupo", "tipo", "funcao", "entrada", "saida"),
        (("pessoa", "Pessoa"), ("grupo", "Grupo"), ("tipo", "Tipo"), ("funcao", "Função"),
         ("entrada", "Entrada"), ("saida", "Saída")),
        ("pessoa__nome", "grupo__nome"), ("pessoa", "grupo"), (Pessoa, Grupo)),
}


def get_module(slug):
    if slug not in MODULOS:
        raise Http404
    return MODULOS[slug]


def can(user, model, action):
    if not user.is_authenticated or not user.is_active or not user.is_staff:
        return False
    return user.has_perm(f"gestao.{action}_{model._meta.model_name}")


def can_view(user, model):
    return can(user, model, "view") or can(user, model, "change")


def can_write(user, mod, action):
    return can(user, mod.model, action) and all(can_view(user, parent) for parent in mod.parents)


def module_navigation(request):
    user = request.user
    current = request.resolver_match.kwargs.get("slug") if request.resolver_match else None
    return {"portal_nav": [
        {"slug": slug, "title": mod.title, "icon": mod.icon,
         "url": reverse("module_list", args=[slug]), "active": slug == current}
        for slug, mod in MODULOS.items() if can_view(user, mod.model)
    ]}
