"""Portal da tesouraria: escopo institucional obrigatório em todas as rotas."""
from functools import wraps
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, OperationalError
from django.db.models import Q, Sum, OuterRef, Subquery, F, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import financeiro as fin
from .financeiro_forms import GeracaoForm, CompromissoForm, PagamentoForm, AbonoForm, DoacaoForm
from .models import Socio, Mensalidade, Doacao, AlocacaoPagamento
from .portal import financeiro_habilitado, tenant_context


def acesso(view):
    @wraps(view)
    @login_required
    @never_cache
    def wrapped(request, *args, **kwargs):
        if not financeiro_habilitado(request):
            raise PermissionDenied
        instituicao = tenant_context(request)[0]
        if request.method == "POST" and request.POST.get("instituicao_contexto") != str(instituicao.pk):
            raise PermissionDenied
        return view(request, instituicao, *args, **kwargs)
    return wrapped


def _periodo(request):
    raw = request.GET.get("mes", "")
    if raw:
        form = GeracaoForm({"competencia": raw})
        if form.is_valid():
            return form.cleaned_data["competencia"]
        raise Http404("Competência inválida.")
    return timezone.localdate().replace(day=1)


def _proximo(mes):
    return date(mes.year + (mes.month == 12), mes.month % 12 + 1, 1)


def _total(qs):
    return qs.aggregate(total=Sum("valor"))["total"] or fin.ZERO


def _paginacao(request, qs):
    params = request.GET.copy()
    params.pop("page", None)
    return {"page_obj": Paginator(qs, 20).get_page(request.GET.get("page")), "paginacao": params.urlencode()}


def _form(request, form, titulo, subtitulo, voltar, acao, *, aviso="", **context):
    return render(request, "financeiro/form.html", {"form": form, "titulo": titulo,
        "subtitulo": subtitulo, "voltar": voltar, "acao": acao, "aviso": aviso, **context})


def _erro(form, exc):
    if isinstance(exc, ValidationError):
        form.add_error(None, "; ".join(exc.messages))
    elif isinstance(exc, OperationalError):
        if "locked" not in str(exc).lower():
            raise exc
        form.add_error(None, "Banco ocupado. Recarregue a tela e confira o histórico antes de tentar novamente.")
    else:
        form.add_error(None, "Operação em conflito com outro registro. Confira o histórico e tente novamente.")


@acesso
@require_http_methods(["GET"])
def dashboard(request, instituicao):
    mes = _periodo(request)
    titulos = fin.mensalidades_da(instituicao).filter(competencia=mes)
    aberto = titulos.filter(situacao=Mensalidade.Situacao.ABERTO)
    pago = titulos.filter(situacao=Mensalidade.Situacao.PAGO)
    abonado = titulos.filter(situacao=Mensalidade.Situacao.ABONADO)
    pagamentos = fin.pagamentos_da(instituicao).filter(data__gte=mes, data__lt=_proximo(mes))
    doacoes = fin.doacoes_da(instituicao).filter(data__gte=mes, data__lt=_proximo(mes))
    ativos = fin.socios_da(instituicao).filter(ativo=True, pessoa__ativo=True, ingresso__lt=_proximo(mes))
    vigencia = fin.compromissos_da(instituicao).filter(socio_id=OuterRef("pk"), vigencia__lte=mes).order_by("-vigencia")
    pendentes = ativos.exclude(modalidade_contribuicao=Socio.Modalidade.ESPONTANEA).annotate(
        modalidade_vigente=Subquery(vigencia.values("modalidade")[:1])).filter(
        Q(modalidade_vigente__isnull=True) | ~Q(modalidade_vigente=F("modalidade_contribuicao")))
    return render(request, "financeiro/dashboard.html", {
        "mes": mes, "previsto": _total(titulos), "quitado": _total(pago),
        "aberto": _total(aberto), "abonado": _total(abonado),
        "recebido": _total(pagamentos), "doado": _total(doacoes),
        "vencidos": aberto.filter(vencimento__lt=timezone.localdate()).count(),
        "abertos": aberto.count(), "pagos": pago.count(), "abonados": abonado.count(),
        "isentos": titulos.filter(situacao=Mensalidade.Situacao.ISENTO).count(),
        "socios_ativos": ativos.count(), "pendentes": pendentes.count(),
    })


@acesso
@require_http_methods(["GET"])
def socios(request, instituicao):
    q = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "")
    mes = _periodo(request)
    atual = fin.compromissos_da(instituicao).filter(socio_id=OuterRef("pk"), vigencia__lte=mes).order_by("-vigencia")
    qs = fin.socios_da(instituicao).annotate(
        valor_vigente=Subquery(atual.values("valor")[:1]), modalidade_vigente=Subquery(atual.values("modalidade")[:1]))
    if q:
        qs = qs.filter(Q(pessoa__nome__icontains=q) | Q(matricula__icontains=q))
    if status == "active":
        qs = qs.filter(ativo=True)
    elif status == "inactive":
        qs = qs.filter(ativo=False)
    elif status == "pending":
        qs = qs.filter(ativo=True, pessoa__ativo=True).exclude(modalidade_contribuicao=Socio.Modalidade.ESPONTANEA).filter(
            Q(modalidade_vigente__isnull=True) | ~Q(modalidade_vigente=F("modalidade_contribuicao")))
    return render(request, "financeiro/socios.html", {"q": q, "status": status, "mes": mes, **_paginacao(request, qs)})


@acesso
@require_http_methods(["GET"])
def socio(request, instituicao, pk):
    obj = get_object_or_404(fin.socios_da(instituicao), pk=pk)
    titulos = fin.mensalidades_da(instituicao).filter(socio=obj)
    pagamentos = fin.pagamentos_da(instituicao).filter(socio=obj)
    return render(request, "financeiro/socio.html", {"socio": obj,
        "compromissos": fin.compromissos_da(instituicao).filter(socio=obj).select_related("criado_por"),
        "mensalidades": titulos.select_related("atualizado_por")[:60],
        "pagamentos": pagamentos.select_related("criado_por")[:30], "aberto": _total(titulos.filter(situacao="ABERTO")),
        "tem_abertas": titulos.filter(situacao="ABERTO").exists(),
        "pode_compromisso": obj.ativo and obj.pessoa.ativo and obj.modalidade_contribuicao != Socio.Modalidade.A_DEFINIR})


@acesso
@require_http_methods(["GET", "POST"])
def compromisso(request, instituicao, pk):
    obj = get_object_or_404(fin.socios_da(instituicao), pk=pk)
    if not obj.ativo or not obj.pessoa.ativo or obj.modalidade_contribuicao == Socio.Modalidade.A_DEFINIR:
        raise PermissionDenied("Defina uma modalidade de contribuição e mantenha o sócio ativo.")
    mes = timezone.localdate().replace(day=1)
    ultima = fin.compromissos_da(instituicao).filter(socio=obj).first()
    ultimo_titulo = fin.mensalidades_da(instituicao).filter(socio=obj).order_by("-competencia").first()
    vigencia = max(mes, obj.ingresso.replace(day=1),
                  _proximo(ultima.vigencia) if ultima else mes,
                  _proximo(ultimo_titulo.competencia) if ultimo_titulo else mes)
    form = CompromissoForm(request.POST if request.method == "POST" else None, socio=obj,
        initial={"vigencia": vigencia.strftime("%Y-%m"), "valor": ultima.valor if ultima and ultima.modalidade == obj.modalidade_contribuicao else None,
                 "dia_vencimento": ultima.dia_vencimento if ultima else 10})
    if request.method == "POST" and form.is_valid():
        try:
            fin.registrar_compromisso(instituicao, pk, request.user, **form.cleaned_data)
        except (ValidationError, IntegrityError, OperationalError) as exc:
            _erro(form, exc)
        else:
            messages.success(request, "Nova vigência registrada. Os valores anteriores foram preservados.")
            return redirect("financeiro_socio", pk=pk)
    return _form(request, form, "Nova vigência de contribuição", f"{obj} · {obj.get_modalidade_contribuicao_display()}",
        reverse("financeiro_socio", args=[pk]), "Registrar vigência",
        aviso="O registro é definitivo nesta POC. Escolha uma competência sem mensalidades já geradas.")


@acesso
@require_http_methods(["GET", "POST"])
def gerar(request, instituicao):
    form = GeracaoForm(request.POST if request.method == "POST" else None, initial={"competencia": _periodo(request).strftime("%Y-%m")})
    if request.method == "POST" and form.is_valid():
        mes = form.cleaned_data["competencia"]
        try:
            resultado = fin.gerar_mensalidades(instituicao, mes, request.user)
        except (ValidationError, IntegrityError, OperationalError) as exc:
            _erro(form, exc)
        else:
            messages.success(request, "{criadas} mensalidade(s) gerada(s); {existentes} já existente(s); "
                "{pendentes} sócio(s) sem compromisso válido; {espontaneos} espontâneo(s) sem cobrança.".format(**resultado))
            return redirect(reverse("financeiro_mensalidades") + f"?mes={mes:%Y-%m}")
    return _form(request, form, "Gerar mensalidades", str(instituicao), reverse("financeiro_mensalidades"),
        "Gerar competência", aviso="Gera apenas para sócios hoje ativos, com compromisso vigente e modalidade mensal ou isenta. "
        "Sócios espontâneos não são cobrados. Competências já existentes não são alteradas.")


@acesso
@require_http_methods(["GET"])
def mensalidades(request, instituicao):
    mes = _periodo(request)
    q = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "")
    qs = fin.mensalidades_da(instituicao).filter(competencia=mes).select_related("socio__pessoa")
    if q:
        qs = qs.filter(Q(socio__pessoa__nome__icontains=q) | Q(socio__matricula__icontains=q))
    if status in Mensalidade.Situacao.values:
        qs = qs.filter(situacao=status)
    elif status == "VENCIDO":
        qs = qs.filter(situacao="ABERTO", vencimento__lt=timezone.localdate())
    return render(request, "financeiro/mensalidades.html", {"mes": mes, "q": q, "status": status,
        "situacoes": Mensalidade.Situacao.choices, **_paginacao(request, qs)})


@acesso
@require_http_methods(["GET", "POST"])
def pagamento(request, instituicao, pk):
    obj = get_object_or_404(fin.socios_da(instituicao), pk=pk)
    qs = fin.mensalidades_da(instituicao).filter(socio=obj, situacao="ABERTO").order_by("competencia")
    preselecionada = request.GET.get("mensalidade", "")
    initial_ids = []
    if preselecionada.isdecimal() and len(preselecionada) <= 18:
        initial_ids = list(qs.filter(pk=int(preselecionada)).values_list("pk", flat=True))
    form = PagamentoForm(request.POST if request.method == "POST" else None, mensalidades=qs,
        initial={"data": timezone.localdate(), "mensalidades": initial_ids})
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data.copy()
        ids = [m.pk for m in dados.pop("mensalidades")]
        try:
            fin.receber(instituicao, pk, ids, usuario=request.user, **dados)
        except (ValidationError, IntegrityError, OperationalError) as exc:
            _erro(form, exc)
        else:
            messages.success(request, "Recebimento registrado e mensalidades quitadas.")
            return redirect("financeiro_socio", pk=pk)
    return _form(request, form, "Registrar recebimento", str(obj), reverse("financeiro_socio", args=[pk]),
        "Confirmar recebimento", aviso="Registre apenas valores efetivamente recebidos. A quitação é integral. "
        "Não há pagamento parcial nem estorno nesta POC.", recebimento=True, sem_abertas=not qs.exists())


@acesso
@require_http_methods(["GET", "POST"])
def abono(request, instituicao, pk):
    obj = get_object_or_404(fin.mensalidades_da(instituicao).select_related("socio__pessoa"), pk=pk)
    if obj.situacao != "ABERTO":
        raise PermissionDenied("Somente mensalidades em aberto podem ser abonadas.")
    form = AbonoForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            fin.abonar(instituicao, pk, usuario=request.user, **form.cleaned_data)
        except (ValidationError, IntegrityError, OperationalError) as exc:
            _erro(form, exc)
        else:
            messages.success(request, "Mensalidade abonada. Nenhum recebimento foi registrado.")
            return redirect("financeiro_socio", pk=obj.socio_id)
    return _form(request, form, "Abonar mensalidade", f"{obj} · R$ {obj.valor:.2f}",
        reverse("financeiro_socio", args=[obj.socio_id]), "Confirmar abono",
        aviso="O abono dispensa a cobrança, mas não registra pagamento. O motivo será preservado no histórico.")


@acesso
@require_http_methods(["GET"])
def recebimentos(request, instituicao):
    mes = _periodo(request)
    q = request.GET.get("q", "").strip()[:200]
    alocacoes = AlocacaoPagamento.objects.filter(instituicao=instituicao,
        mensalidade__in=fin.mensalidades_da(instituicao),
        pagamento__in=fin.pagamentos_da(instituicao), mensalidade__socio_id=F("pagamento__socio_id")
        ).select_related("mensalidade").order_by("mensalidade__competencia")
    qs = fin.pagamentos_da(instituicao).filter(data__gte=mes, data__lt=_proximo(mes)
        ).select_related("socio__pessoa","criado_por").prefetch_related(Prefetch("alocacoes", queryset=alocacoes))
    if q:
        qs = qs.filter(Q(socio__pessoa__nome__icontains=q) | Q(socio__matricula__icontains=q))
    return render(request, "financeiro/recebimentos.html", {"mes": mes, "q": q, "total": _total(qs), **_paginacao(request, qs)})


@acesso
@require_http_methods(["GET"])
def doacoes(request, instituicao):
    mes = _periodo(request)
    q = request.GET.get("q", "").strip()[:200]
    qs = fin.doacoes_da(instituicao).filter(data__gte=mes, data__lt=_proximo(mes)).select_related("criado_por")
    if q:
        qs = qs.filter(doador__icontains=q)
    return render(request, "financeiro/doacoes.html", {"mes": mes, "q": q, "total": _total(qs), **_paginacao(request, qs)})


@acesso
@require_http_methods(["GET", "POST"])
def doacao(request, instituicao):
    form = DoacaoForm(request.POST if request.method == "POST" else None, initial={"data": timezone.localdate()})
    if request.method == "POST" and form.is_valid():
        try:
            obj = Doacao.objects.create(instituicao=instituicao, criado_por=request.user, atualizado_por=request.user, **form.cleaned_data)
        except (ValidationError, IntegrityError, OperationalError) as exc:
            _erro(form, exc)
        else:
            messages.success(request, "Doação registrada. Nenhuma mensalidade foi alterada.")
            return redirect(reverse("financeiro_doacoes") + f"?mes={obj.data:%Y-%m}")
    return _form(request, form, "Registrar doação", str(instituicao), reverse("financeiro_doacoes"), "Registrar doação",
        aviso="Uma doação é espontânea e não quita mensalidades. Deixe o doador em branco se não identificado.")
