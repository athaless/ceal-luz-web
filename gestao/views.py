from datetime import date, time

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .models import Pessoa, Socio, Atividade, Grupo, Participacao
from .portal import MODULOS, get_module, can, can_view, can_write


def dashboard(request):
    user = request.user
    cards = []
    for slug, mod in MODULOS.items():
        if can_view(user, mod.model):
            queryset = mod.model.objects.all()
            queryset = queryset.filter(saida__isnull=True) if mod.model is Participacao else queryset.filter(ativo=True)
            cards.append({
                "title": "Participações abertas" if mod.model is Participacao else mod.title,
                "count": queryset.count(), "icon": mod.icon,
                "url": reverse("module_list", args=[slug]) + ("?status=open" if mod.model is Participacao else "?status=active"),
            })
    pessoais = Participacao.objects.filter(pessoa__usuario=user).select_related("grupo", "grupo__atividade")
    grupos = Grupo.objects.filter(ativo=True).select_related("atividade")[:6] if can_view(user, Grupo) else []
    return render(request, "home.html", {
        "cards": cards, "pessoais": pessoais, "grupos": grupos,
        "perfis": user.groups.order_by("name").values_list("name", flat=True),
    })


def display_value(obj, field):
    method = getattr(obj, f"get_{field}_display", None)
    value = method() if method else getattr(obj, field)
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
        "cells": [{"value": display_value(obj, field),
                   "badge": field == "ativo" or field == "tipo",
                   "inactive": field == "ativo" and not obj.ativo}
                  for field, _ in mod.columns],
    } for obj in queryset]


@login_required
def module_list(request, slug):
    mod = get_module(slug)
    if not can_view(request.user, mod.model):
        raise PermissionDenied
    qs = mod.model.objects.select_related(*mod.related) if mod.related else mod.model.objects.all()
    query = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "")
    tipo = request.GET.get("tipo", "")
    funcao = request.GET.get("funcao", "")
    grupo = request.GET.get("grupo", "")
    grupos = []
    if query:
        condition = Q()
        for field in mod.search:
            condition |= Q(**{field + "__icontains": query})
        qs = qs.filter(condition)
    if mod.model is Participacao:
        if status in ("open", "closed"):
            qs = qs.filter(saida__isnull=status == "open")
        if tipo in Participacao.Tipo.values:
            qs = qs.filter(tipo=tipo)
        if funcao in Participacao.Funcao.values:
            qs = qs.filter(funcao=funcao)
        if can_view(request.user, Grupo):
            grupos = Grupo.objects.all()
            if grupo.isdecimal() and len(grupo) <= 18:
                qs = qs.filter(grupo_id=int(grupo))
    elif status in ("active", "inactive"):
        qs = qs.filter(ativo=status == "active")
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "gestao/list.html", {
        "mod": mod, "slug": slug, "rows": _rows(page, mod), "page_obj": page,
        "q": query, "status": status, "tipo": tipo, "funcao": funcao, "grupo": grupo,
        "funcoes": Participacao.Funcao.choices, "grupos": grupos, "paginacao": params.urlencode(),
        "can_add": can_write(request.user, mod, "add"),
        "can_edit": can_write(request.user, mod, "change"),
        "can_delete": can(request.user, mod.model, "delete"),
    })


def _form_class(user, mod):
    fields = tuple(f for f in mod.fields if f != "usuario" or user.is_superuser)
    widgets = {f: forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
               for f in fields if f in ("entrada", "saida", "ingresso")}
    if "horario" in fields:
        widgets["horario"] = forms.TimeInput(format="%H:%M", attrs={"type": "time"})
    return forms.modelform_factory(mod.model, fields=fields, widgets=widgets)


@login_required
@require_http_methods(["GET", "POST"])
def module_form(request, slug, pk=None):
    mod = get_module(slug)
    if not can_write(request.user, mod, "add" if pk is None else "change"):
        raise PermissionDenied
    obj = get_object_or_404(mod.model, pk=pk) if pk is not None else None
    Form = _form_class(request.user, mod)
    form = Form(request.POST if request.method == "POST" else None, instance=obj)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save()
        except IntegrityError:
            form.add_error(None, "Não foi possível salvar: os dados conflitam com um registro existente.")
        else:
            messages.success(request, f"{mod.singular}: registro salvo com sucesso.")
            if can_view(request.user, mod.model):
                return redirect("module_detail", slug=slug, pk=saved.pk)
            return redirect("home")
    return render(request, "gestao/form.html", {"mod": mod, "slug": slug, "form": form, "obj": obj})


@login_required
def module_detail(request, slug, pk):
    mod = get_module(slug)
    if not can_view(request.user, mod.model):
        raise PermissionDenied
    obj = get_object_or_404(mod.model, pk=pk)
    fields = [{"label": mod.model._meta.get_field(field).verbose_name.capitalize(),
               "value": display_value(obj, field)} for field in mod.fields
              if field != "usuario" or request.user.is_superuser]
    roster = None
    if mod.model is Grupo and can_view(request.user, Participacao):
        roster = obj.participacoes.filter(saida__isnull=True).select_related("pessoa").order_by("tipo", "pessoa__nome")
    return render(request, "gestao/detail.html", {
        "mod": mod, "slug": slug, "obj": obj, "fields": fields, "roster": roster,
        "can_edit": can_write(request.user, mod, "change"), "can_delete": can(request.user, mod.model, "delete"),
        "show_roster": roster is not None,
    })


@login_required
@require_http_methods(["GET", "POST"])
def module_delete(request, slug, pk):
    mod = get_module(slug)
    if not can(request.user, mod.model, "delete"):
        raise PermissionDenied
    obj = get_object_or_404(mod.model, pk=pk)
    if request.method == "POST":
        try:
            with transaction.atomic():
                obj.delete()
        except (ProtectedError, IntegrityError):
            messages.error(request, "O registro possui vínculos e não pode ser excluído. Considere inativá-lo ou encerrar a participação.")
            return redirect("module_detail", slug=slug, pk=pk) if can_view(request.user, mod.model) else redirect("home")
        messages.success(request, "Registro excluído com sucesso.")
        return redirect("module_list", slug=slug) if can_view(request.user, mod.model) else redirect("home")
    return render(request, "gestao/delete.html", {"mod": mod, "slug": slug, "obj": obj})
