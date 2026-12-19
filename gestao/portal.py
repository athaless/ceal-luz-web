"""Registry and authorization helpers for the institutional interface."""
from dataclasses import dataclass
from django.http import Http404
from django.db.models import Q
from django.urls import reverse

from .features import MODEL_FEATURES, modulos_habilitados
from .models import Pessoa, Socio, Trabalhador, Atividade, Grupo, Participacao, Instituicao, AcessoInstitucional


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
        ("pessoa", "matricula", "ingresso", "modalidade_contribuicao", "ativo"),
        (("matricula", "Matrícula"), ("pessoa", "Pessoa"), ("ingresso", "Ingresso"), ("modalidade_contribuicao", "Contribuição"), ("ativo", "Situação")),
        ("matricula", "pessoa__nome"), ("pessoa",), (Pessoa,)),
    "trabalhadores": Modulo(Trabalhador, "Trabalhadores", "Trabalhador", "worker",
        ("socio", "ingresso", "ativo"),
        (("socio", "Sócio"), ("ingresso", "Ingresso"), ("ativo", "Situação")),
        ("socio__pessoa__nome", "socio__matricula"), ("socio", "socio__pessoa"), (Socio,)),
    "atividades": Modulo(Atividade, "Tipos de atividade", "Tipo de atividade", "activity",
        ("codigo", "nome", "descricao", "ativo"),
        (("codigo", "Código"), ("nome", "Nome"), ("ativo", "Situação")),
        ("codigo", "nome", "descricao")),
    "grupos": Modulo(Grupo, "Grupos de trabalho", "Grupo de trabalho", "group",
        ("atividade", "nome", "dia_semana", "horario", "modalidade", "responsavel", "ativo"),
        (("nome", "Grupo"), ("atividade", "Atividade"), ("dia_semana", "Dia"), ("horario", "Horário"),
         ("modalidade", "Modalidade"), ("responsavel", "Dirigente"), ("ativo", "Situação")),
        ("nome", "atividade__nome", "atividade__codigo", "responsavel__socio__pessoa__nome"), ("atividade", "responsavel__socio__pessoa"), (Atividade, Trabalhador)),
    "participacoes": Modulo(Participacao, "Participações", "Participação", "link",
        ("pessoa", "grupo", "funcao", "entrada", "saida"),
        (("pessoa", "Pessoa"), ("grupo", "Grupo"), ("funcao", "Função"),
         ("entrada", "Entrada"), ("saida", "Saída")),
        ("pessoa__nome", "grupo__nome"), ("pessoa", "grupo"), (Pessoa, Grupo)),
}


def get_module(slug):
    if slug not in MODULOS:
        raise Http404
    return MODULOS[slug]



ALL_MODELS = ("pessoa", "socio", "trabalhador", "atividade", "grupo", "participacao")
ROLE_RULES = {
    "ADMIN": {m: ("add", "change", "delete", "view") for m in ALL_MODELS},
    "SECRETARIA": {m: ("add", "change", "view") for m in ALL_MODELS},
    "TESOURARIA": {"pessoa": ("view",), "socio": ("add", "change", "view"), "trabalhador": ("add", "change", "view")},
    "COORDENADOR": {"pessoa": ("view",), "trabalhador": ("view",), "atividade": ("view",), "grupo": ("view",),
                    "participacao": ("add", "change", "view")},
    "USUARIO": {},
}


def instituicoes_disponiveis(user):
    if not user.is_authenticated or not user.is_active:
        return Instituicao.objects.none()
    if user.is_superuser:
        return Instituicao.objects.filter(ativo=True)
    return Instituicao.objects.filter(ativo=True, acessoinstitucional__usuario=user,
                                      acessoinstitucional__ativo=True)


def tenant_context(request):
    if hasattr(request, "_tenant_context"):
        return request._tenant_context
    available = list(instituicoes_disponiveis(request.user))
    selected_id = request.session.get("instituicao_id")
    institution = next((i for i in available if i.pk == selected_id), None)
    if selected_id is None and len(available) == 1:
        institution = available[0]
    role = None
    if institution:
        if request.user.is_superuser:
            role = "SUPER_ADMIN"
        else:
            role = AcessoInstitucional.objects.filter(usuario=request.user, instituicao=institution,
                                                       ativo=True).values_list("perfil", flat=True).first()
    request._tenant_context = (institution, role, available)
    return request._tenant_context


def financeiro_habilitado(request):
    institution, role, _ = tenant_context(request)
    if not institution or role not in ("SUPER_ADMIN", "ADMIN", "TESOURARIA"):
        return False
    if not hasattr(request, "_enabled_features"):
        request._enabled_features = modulos_habilitados(institution)
    return "financeiro" in request._enabled_features


def module_enabled(request, model):
    institution, role, _ = tenant_context(request)
    if not institution or not role:
        return False
    # Cache within a single request only. Next request reflects flag changes.
    if not hasattr(request, "_enabled_features"):
        request._enabled_features = modulos_habilitados(institution)
    return MODEL_FEATURES.get(model._meta.model_name) in request._enabled_features


def can(request, model, action):
    institution, role, _ = tenant_context(request)
    if not module_enabled(request, model):
        return False
    if model in (Socio, Trabalhador) and action == "delete":
        return False
    return bool(institution and (role == "SUPER_ADMIN" or
        action in ROLE_RULES.get(role, {}).get(model._meta.model_name, ())))


def can_view(request, model):
    return can(request, model, "view") or can(request, model, "change")


def can_write(request, mod, action):
    return can(request, mod.model, action) and all(can_view(request, parent) for parent in mod.parents)


def scoped(request, model):
    institution, role, _ = tenant_context(request)
    if not institution or not role or not module_enabled(request, model):
        return model.objects.none()
    qs = model.objects.filter(instituicao=institution)
    # Defense in depth against inconsistent legacy / manually modified database records.
    for field in model.scope_fields:
        condition = Q(**{field + "__instituicao": institution})
        if model._meta.get_field(field).null:
            condition |= Q(**{field + "__isnull": True})
        qs = qs.filter(condition)
    if model is Trabalhador:
        qs = qs.filter(socio__pessoa__instituicao=institution)
    if model is Grupo:
        qs = qs.filter(Q(responsavel__isnull=True) | Q(responsavel__socio__instituicao=institution,
                    responsavel__socio__pessoa__instituicao=institution))
    if model is Participacao:
        qs = qs.filter(grupo__in=scoped(request, Grupo))
    return qs


def module_navigation(request):
    institution, role, available = tenant_context(request)
    current = request.resolver_match.kwargs.get("slug") if request.resolver_match else None
    return {"instituicao_atual": institution, "perfil_atual": role, "instituicoes_disponiveis": available,
            "financeiro_nav": financeiro_habilitado(request),
            "portal_nav": [
        {"slug": slug, "title": mod.title, "icon": mod.icon,
         "url": reverse("module_list", args=[slug]), "active": slug == current}
        for slug, mod in MODULOS.items() if can_view(request, mod.model)
    ]}
