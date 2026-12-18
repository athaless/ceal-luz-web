"""Institution-scoped lookups shared by portal forms and their search endpoint."""
from copy import copy
from functools import partial
import unicodedata

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Case, F, Func, IntegerField, Q, Value, When, CharField
from django.http import Http404, JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import Pessoa, Socio, Trabalhador, Atividade, Grupo
from .portal import can_view, can_write, get_module, scoped, tenant_context


# Explicit allowlist: URL parameters never pick arbitrary models or model attributes.
FIELDS = {
    ("pessoas", "usuario"): ("username", "first_name", "last_name"),
    ("socios", "pessoa"): ("nome",),
    ("trabalhadores", "socio"): ("pessoa__nome", "matricula"),
    ("grupos", "atividade"): ("nome", "codigo"),
    ("grupos", "responsavel"): ("socio__pessoa__nome", "socio__matricula"),
    ("participacoes", "pessoa"): ("nome",),
    ("participacoes", "grupo"): ("nome", "atividade__nome", "atividade__codigo"),
}
PAGE_SIZE = 20
MIN_QUERY = 3


def lookup_queryset(request, slug, field, instance):
    """Same eligibility set for lookup, rendering a selected ID and POST validation."""
    if (slug, field) not in FIELDS:
        raise Http404
    if field == "usuario":
        if not request.user.is_superuser:
            raise PermissionDenied
        institution, _, _ = tenant_context(request)
        return get_user_model().objects.filter(
            Q(acessoinstitucional__instituicao=institution, acessoinstitucional__ativo=True)
            | Q(is_superuser=True), is_active=True).distinct()
    model = get_module(slug).model._meta.get_field(field).related_model
    if not can_view(request, model):
        raise PermissionDenied
    qs = scoped(request, model)
    if field == "responsavel":
        return qs.filter(ativo=True, socio__ativo=True, socio__pessoa__ativo=True).select_related("socio__pessoa")
    if field == "socio":
        return qs.filter(Q(ativo=True, pessoa__ativo=True, modalidade_contribuicao__in=["MENSAL", "ISENTO"])
                         | Q(pk=getattr(instance, "socio_id", None))).select_related("pessoa")
    if model is Grupo:
        return qs.select_related("atividade")
    return qs


def choice_label(obj, *, show_matricula=False):
    # No contact details; membership number visible only to permitted profiles.
    label = str(obj)
    if isinstance(obj, Pessoa) and show_matricula:
        socio = getattr(obj, "socio", None)
        if socio and socio.instituicao_id == obj.instituicao_id:
            label += f" ({socio.matricula})"
    if isinstance(obj, (Pessoa, Atividade, Grupo, Socio, Trabalhador)):
        if isinstance(obj, Trabalhador):
            label = f"{obj} ({obj.socio.matricula})"
        if not obj.ativo:
            label += " — Inativo"
        label += f" · #{obj.pk}"
    return label


def result_row(obj, *, show_matricula=False):
    label = choice_label(obj, show_matricula=show_matricula)
    if isinstance(obj, Pessoa):
        detail = []
        if show_matricula:
            socio = getattr(obj, "socio", None)
            if socio and socio.instituicao_id == obj.instituicao_id:
                detail.append(f"Matrícula: {socio.matricula}")
        if not obj.ativo:
            detail.append("Inativo")
        detail.append(f"#{obj.pk}")
        return {"id": obj.pk, "label": label, "title": obj.nome, "detail": " · ".join(detail)}
    title, sep, identifier = label.rpartition(" · #")
    return {"id": obj.pk, "label": label, "title": title if sep else label,
            "detail": f"#{identifier}" if sep else ""}


class SearchSelect(forms.Select):
    """Render only the selected item, but retain the full authorized validation queryset."""
    def optgroups(self, name, value, attrs=None):
        choices = self.choices
        if not hasattr(choices, "queryset"):
            return super().optgroups(name, value, attrs)
        ids = [v for v in value if str(v).isdecimal() and len(str(v)) <= 18]
        selected = choices.queryset.filter(pk__in=ids)
        clone = copy(self)
        clone.choices = [("", choices.field.empty_label or "Selecione")] + [
            (str(obj.pk), choices.field.label_from_instance(obj)) for obj in selected]
        return super(SearchSelect, clone).optgroups(name, value, attrs)


def configure_field(request, slug, field, form_field, instance, *, filter_mode=False):
    queryset = lookup_queryset(request, slug, field, instance)
    institution, _, _ = tenant_context(request)
    show_matricula = field == "pessoa" and can_view(request, Socio)
    if show_matricula:
        queryset = queryset.select_related("socio")
    form_field.queryset = queryset
    # Disabled identity fields still render just their selected option.
    attrs = {"data-lookup": reverse("autocomplete_lookup", args=[slug, field]),
             "data-instituicao": institution.pk, "data-registro": instance.pk or "",
             "data-modo": "filtro" if filter_mode else "formulario",
             "data-min-query": MIN_QUERY}
    form_field.widget = SearchSelect(attrs=attrs, choices=form_field.choices)
    form_field.label_from_instance = partial(choice_label, show_matricula=show_matricula)


def normalized(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value or "").casefold())
                   if not unicodedata.combining(c))


def query_results(qs, fields, term, page, *, show_matricula=False):
    # SQLite LIKE has limited Unicode handling. Register a read-only function per connection.
    # No schema change; migrating to another DB requires porting this expression.
    if connection.vendor != "sqlite":
        raise NotImplementedError("Portar normalização de autocomplete para o novo banco.")
    connection.ensure_connection()
    connection.connection.create_function("ceal_normalize", 1, normalized, deterministic=True)
    aliases = {f"ac_{i}": Func(F(field), function="ceal_normalize", output_field=CharField())
               for i, field in enumerate(fields)}
    qs = qs.annotate(**aliases)
    condition = Q()
    prefix = Q()
    for alias in aliases:
        condition |= Q(**{alias + "__contains": term})
        prefix |= Q(**{alias + "__startswith": term})
    qs = qs.filter(condition).annotate(ac_rank=Case(When(prefix, then=Value(0)),
                    default=Value(1), output_field=IntegerField())).order_by("ac_rank", "ac_0", "pk")
    start = (page - 1) * PAGE_SIZE
    rows = list(qs[start:start + PAGE_SIZE + 1])
    return {"results": [result_row(obj, show_matricula=show_matricula) for obj in rows[:PAGE_SIZE]],
            "more": len(rows) > PAGE_SIZE}


@login_required
@require_GET
@never_cache
def autocomplete_lookup(request, slug, field):
    if (slug, field) not in FIELDS:
        raise Http404
    mod = get_module(slug)
    institution, _, _ = tenant_context(request)
    if not institution or request.GET.get("instituicao") != str(institution.pk):
        raise PermissionDenied
    record = request.GET.get("registro", "")
    mode = request.GET.get("modo", "formulario")
    if mode == "filtro":
        if (slug, field) != ("participacoes", "grupo") or record or not can_view(request, mod.model):
            raise PermissionDenied
        instance = mod.model(instituicao=institution)
    elif mode == "formulario":
        if not can_write(request, mod, "change" if record else "add"):
            raise PermissionDenied
        if record:
            if not record.isdecimal() or len(record) > 18:
                raise Http404
            instance = scoped(request, mod.model).filter(pk=int(record)).first()
            if instance is None:
                raise Http404
        else:
            instance = mod.model(instituicao=institution)
    else:
        raise PermissionDenied
    qs = lookup_queryset(request, slug, field, instance)
    raw = request.GET.get("q", "").strip()
    page = request.GET.get("page", "1")
    if len(raw) > 120 or not page.isdecimal() or len(page) > 5 or not 1 <= int(page) <= 10000:
        return JsonResponse({"erro": "Pesquisa inválida."}, status=400)
    term = normalized(raw)
    if len(term) < MIN_QUERY:
        return JsonResponse({"results": [], "more": False})
    fields = FIELDS[(slug, field)]
    # Matrícula can only be searched when the caller may see Sócio records.
    show_matricula = field == "pessoa" and can_view(request, Socio)
    if show_matricula:
        fields += ("socio__matricula",)
        # Related record must belong to the current institution as well.
        qs = qs.filter(Q(socio__isnull=True) | Q(socio__instituicao=institution)).select_related("socio")
    return JsonResponse(query_results(qs, fields, term, int(page), show_matricula=show_matricula))
