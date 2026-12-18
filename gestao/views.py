from datetime import date, time

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.utils.dateparse import parse_date
from django.views.decorators.cache import never_cache
from .forms import SocioForm
from .autocomplete import FIELDS, configure_field
from .matriculas import sugerir_matricula
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .models import Pessoa, Socio, Trabalhador, Atividade, Grupo, Participacao, EventoCadastro
from .portal import MODULOS, get_module, module_enabled, can, can_view, can_write, scoped, tenant_context, instituicoes_disponiveis


def dashboard(request):
    user = request.user
    cards = []
    for slug, mod in MODULOS.items():
        if can_view(request, mod.model):
            queryset = scoped(request, mod.model)
            queryset = queryset.filter(saida__isnull=True) if mod.model is Participacao else queryset.filter(ativo=True)
            cards.append({
                "title": "Participações abertas" if mod.model is Participacao else mod.title,
                "count": queryset.count(), "icon": mod.icon,
                "url": reverse("module_list", args=[slug]) + ("?status=open" if mod.model is Participacao else "?status=active"),
            })
    pessoais = scoped(request, Participacao).filter(pessoa__usuario=user).select_related("grupo", "grupo__atividade")
    grupos = scoped(request, Grupo).filter(ativo=True).select_related("atividade")[:6] if can_view(request, Grupo) else []
    return render(request, "home.html", {
        "cards": cards, "pessoais": pessoais, "grupos": grupos,
        "show_pessoais": module_enabled(request, Participacao),
        "perfis": [tenant_context(request)[1]] if tenant_context(request)[1] else [],
    })


def display_value(obj, field):
    method = getattr(obj, f"get_{field}_display", None)
    value = method() if method else getattr(obj, field)
    if field == "responsavel" and value is None:
        return "Pendente de definição"
    if isinstance(value, bool):
        return "Ativo" if value else "Inativo"
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value) if value not in (None, "") else "—"


def _rows(queryset, mod):
    return [{
        "pk": obj.pk,
        "pendente": isinstance(obj, Participacao) and obj.pendente_regularizacao,
        "cells": [{"value": display_value(obj, field),
                   "badge": field == "ativo",
                   "inactive": field == "ativo" and not obj.ativo}
                  for field, _ in mod.columns],
    } for obj in queryset]


@login_required
def module_list(request, slug):
    mod = get_module(slug)
    if not can_view(request, mod.model):
        raise PermissionDenied
    qs = scoped(request, mod.model)
    if mod.related:
        qs = qs.select_related(*mod.related)
    query = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "")
    funcao = request.GET.get("funcao", "")
    grupo = request.GET.get("grupo", "")
    grupo_filtro = None
    if query:
        condition = Q()
        for field in mod.search:
            condition |= Q(**{field + "__icontains": query})
        qs = qs.filter(condition)
    if mod.model is Participacao:
        if status in ("open", "closed"):
            qs = qs.filter(saida__isnull=status == "open")
        if funcao in Participacao.Funcao.values:
            qs = qs.filter(funcao=funcao)
        if can_view(request, Grupo):
            if grupo.isdecimal() and len(grupo) <= 18:
                qs = qs.filter(grupo_id=int(grupo))
            filter_form = forms.Form(initial={"grupo": grupo})
            filter_form.fields["grupo"] = forms.ModelChoiceField(queryset=Grupo.objects.none(), required=False, empty_label="Todos")
            institution, _, _ = tenant_context(request)
            configure_field(request, slug, "grupo", filter_form.fields["grupo"], mod.model(instituicao=institution), filter_mode=True)
            grupo_filtro = filter_form["grupo"]
    elif status in ("active", "inactive"):
        qs = qs.filter(ativo=status == "active")
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "gestao/list.html", {
        "mod": mod, "slug": slug, "rows": _rows(page, mod), "page_obj": page,
        "q": query, "status": status, "funcao": funcao, "grupo": grupo,
        "funcoes": Participacao.Funcao.choices, "grupo_filtro": grupo_filtro, "paginacao": params.urlencode(),
        "can_add": can_write(request, mod, "add"),
        "can_edit": can_write(request, mod, "change"),
        "can_delete": can(request, mod.model, "delete"),
    })


def _form_class(request, mod):
    user = request.user
    fields = tuple(f for f in mod.fields if f != "usuario" or user.is_superuser)
    widgets = {f: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
               for f in fields if f in ("entrada", "saida", "ingresso")}
    if "horario" in fields:
        widgets["horario"] = forms.TimeInput(format="%H:%M", attrs={"type": "time"})
    return forms.modelform_factory(mod.model, form=SocioForm if mod.model is Socio else forms.ModelForm, fields=fields, widgets=widgets)


@login_required
@require_http_methods(["GET", "POST"])
def module_form(request, slug, pk=None):
    mod = get_module(slug)
    if not can_write(request, mod, "add" if pk is None else "change"):
        raise PermissionDenied
    obj = get_object_or_404(scoped(request, mod.model), pk=pk) if pk is not None else None
    Form = _form_class(request, mod)
    institution, _, _ = tenant_context(request)
    instance = obj or mod.model(instituicao=institution)
    form = Form(request.POST if request.method == "POST" else None, instance=instance)
    for field, form_field in form.fields.items():
        if slug == "grupos" and field == "atividade":
            # Small institutional reference list: conventional select, still scoped for POST.
            form_field.queryset = scoped(request, Atividade)
        elif (slug, field) in FIELDS:
            if field == "socio" and instance.pk:
                form_field.disabled = True
            configure_field(request, slug, field, form_field, instance)
    if request.method == "POST" and request.POST.get("instituicao_contexto", str(institution.pk)) != str(institution.pk):
        raise PermissionDenied
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save(commit=False)
                saved.instituicao = institution
                saved.atualizado_por = request.user
                if obj is None:
                    saved.criado_por = request.user
                saved.save()
                EventoCadastro.objects.create(instituicao=institution, usuario=request.user,
                    modelo=mod.model._meta.model_name, registro_id=saved.pk,
                    evento="criacao" if obj is None else ("ativacao" if "ativo" in form.changed_data and saved.ativo else
                                                         "inativacao" if "ativo" in form.changed_data else "alteracao"))
        except ValidationError as exc:
            form.add_error(None, "; ".join(exc.messages))
        except IntegrityError:
            if mod.model is Participacao and saved.saida is None and Participacao.objects.filter(
                instituicao=institution, pessoa_id=saved.pessoa_id, grupo_id=saved.grupo_id,
                funcao=saved.funcao, saida__isnull=True).exclude(pk=obj.pk if obj else None).exists():
                form.add_error(None, "Esta pessoa já possui uma participação aberta neste grupo com esta função. Edite o cadastro existente.")
            else:
                form.add_error(None, "Não foi possível salvar: os dados conflitam com um registro existente. Se for matrícula, solicite uma nova sugestão.")
        except OperationalError as exc:
            if mod.model is Socio and "locked" in str(exc).lower():
                form.add_error(None, "Banco ocupado por outro cadastro. Confira a matrícula e tente novamente.")
            else:
                raise
        else:
            messages.success(request, f"{mod.singular}: registro salvo com sucesso.")
            if can_view(request, mod.model):
                return redirect("module_detail", slug=slug, pk=saved.pk)
            return redirect("home")
    return render(request, "gestao/form.html", {"mod": mod, "slug": slug, "form": form, "obj": obj})


@login_required
def module_detail(request, slug, pk):
    mod = get_module(slug)
    if not can_view(request, mod.model):
        raise PermissionDenied
    obj = get_object_or_404(scoped(request, mod.model), pk=pk)
    fields = [{"label": mod.model._meta.get_field(field).verbose_name.capitalize(),
               "value": display_value(obj, field)} for field in mod.fields
              if field != "usuario" or request.user.is_superuser]
    if isinstance(obj, Trabalhador):
        for field, label in [("data_ativacao", "Última ativação"), ("data_inativacao", "Última inativação")]:
            fields.append({"label": label, "value": display_value(obj, field)})
    roster = None
    if mod.model is Grupo and can_view(request, Participacao):
        roster = scoped(request, Participacao).filter(grupo=obj, saida__isnull=True).select_related("pessoa").order_by("funcao", "pessoa__nome")
    return render(request, "gestao/detail.html", {
        "mod": mod, "slug": slug, "obj": obj, "fields": fields, "roster": roster,
        "can_edit": can_write(request, mod, "change"), "can_delete": can(request, mod.model, "delete"),
        "show_roster": roster is not None,
    })


@login_required
@require_http_methods(["GET", "POST"])
def module_delete(request, slug, pk):
    mod = get_module(slug)
    if not can(request, mod.model, "delete"):
        raise PermissionDenied
    obj = get_object_or_404(scoped(request, mod.model), pk=pk)
    if request.method == "POST":
        try:
            with transaction.atomic():
                id_registro = obj.pk
                institution = obj.instituicao
                obj.delete()
                EventoCadastro.objects.create(instituicao=institution, usuario=request.user,
                    modelo=mod.model._meta.model_name, registro_id=id_registro, evento="exclusao")
        except (ProtectedError, IntegrityError):
            messages.error(request, "O registro possui vínculos e não pode ser excluído. Considere inativá-lo ou encerrar a participação.")
            return redirect("module_detail", slug=slug, pk=pk) if can_view(request, mod.model) else redirect("home")
        messages.success(request, "Registro excluído com sucesso.")
        return redirect("module_list", slug=slug) if can_view(request, mod.model) else redirect("home")
    return render(request, "gestao/delete.html", {"mod": mod, "slug": slug, "obj": obj})

@login_required
@require_http_methods(["POST"])
def selecionar_instituicao(request):
    target = request.POST.get("instituicao", "")
    if not target.isdecimal() or len(target) > 18:
        raise PermissionDenied
    institution = instituicoes_disponiveis(request.user).filter(pk=int(target)).first()
    if institution is None:
        raise PermissionDenied
    request.session["instituicao_id"] = institution.pk
    return redirect("home")


@login_required
@require_http_methods(["GET"])
@never_cache
def matricula_sugerida(request):
    mod = get_module("socios")
    if not can_write(request, mod, "add"):
        raise PermissionDenied
    institution, _, _ = tenant_context(request)
    if request.GET.get("instituicao") != str(institution.pk):
        raise PermissionDenied
    try:
        ingresso = parse_date(request.GET.get("ingresso", ""))
        if not ingresso:
            raise ValueError
        return JsonResponse({"matricula": sugerir_matricula(institution.pk, ingresso)})
    except (ValueError, ValidationError):
        return JsonResponse({"erro": "Informe uma data de ingresso válida ou digite uma matrícula."}, status=400)
