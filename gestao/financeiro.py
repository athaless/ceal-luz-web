"""Operações transacionais; valores jamais vêm do valor total informado pelo cliente."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Socio, CompromissoContribuicao, Mensalidade, Pagamento, AlocacaoPagamento, Doacao

ZERO = Decimal("0.00")


def socios_da(instituicao):
    return Socio.objects.filter(instituicao=instituicao, pessoa__instituicao=instituicao).select_related("pessoa")


def compromissos_da(instituicao):
    return CompromissoContribuicao.objects.filter(instituicao=instituicao, socio__in=socios_da(instituicao))


def mensalidades_da(instituicao):
    return Mensalidade.objects.filter(instituicao=instituicao, socio__in=socios_da(instituicao),
        compromisso__in=compromissos_da(instituicao), compromisso__socio_id=F("socio_id"))


def pagamentos_da(instituicao):
    return Pagamento.objects.filter(instituicao=instituicao, socio__in=socios_da(instituicao))


def doacoes_da(instituicao):
    return Doacao.objects.filter(instituicao=instituicao)


def _auditoria(usuario):
    return {"criado_por": usuario, "atualizado_por": usuario}


@transaction.atomic
def registrar_compromisso(instituicao, socio_id, usuario, vigencia, valor, dia_vencimento, observacao=""):
    socio = socios_da(instituicao).select_for_update().get(pk=socio_id)
    return CompromissoContribuicao.objects.create(instituicao=instituicao, socio=socio,
        modalidade=socio.modalidade_contribuicao, vigencia=vigencia, valor=valor,
        dia_vencimento=dia_vencimento, observacao=observacao, **_auditoria(usuario))


@transaction.atomic
def gerar_mensalidades(instituicao, competencia, usuario):
    if competencia.day != 1:
        raise ValidationError("Informe uma competência válida.")
    resultados = {"criadas": 0, "existentes": 0, "pendentes": 0, "espontaneos": 0}
    compromissos = {}
    for c in compromissos_da(instituicao).filter(vigencia__lte=competencia).order_by("socio_id", "-vigencia", "-pk"):
        compromissos.setdefault(c.socio_id, c)
    existentes = set(mensalidades_da(instituicao).filter(competencia=competencia).values_list("socio_id", flat=True))
    socios = socios_da(instituicao).filter(ativo=True, pessoa__ativo=True).select_for_update()
    for socio in socios:
        if socio.ingresso.replace(day=1) > competencia:
            continue
        if socio.pk in existentes:
            resultados["existentes"] += 1
            continue
        if socio.modalidade_contribuicao == Socio.Modalidade.ESPONTANEA:
            resultados["espontaneos"] += 1
            continue
        c = compromissos.get(socio.pk)
        if not c or c.modalidade != socio.modalidade_contribuicao or c.modalidade == Socio.Modalidade.A_DEFINIR:
            resultados["pendentes"] += 1
            continue
        # A obrigação é integral no mês de ingresso; nunca altera títulos gerados.
        Mensalidade.objects.create(instituicao=instituicao, socio=socio, compromisso=c, competencia=competencia,
            vencimento=competencia.replace(day=c.dia_vencimento), valor=c.valor,
            situacao=Mensalidade.Situacao.ISENTO if c.modalidade == Socio.Modalidade.ISENTO else Mensalidade.Situacao.ABERTO,
            **_auditoria(usuario))
        resultados["criadas"] += 1
    return resultados


@transaction.atomic
def receber(instituicao, socio_id, mensalidade_ids, data, forma, referencia, usuario):
    socio = socios_da(instituicao).select_for_update().get(pk=socio_id)
    ids = set(mensalidade_ids)
    if not ids:
        raise ValidationError("Selecione pelo menos uma mensalidade em aberto.")
    mensalidades = list(mensalidades_da(instituicao).select_for_update().filter(
        socio=socio, pk__in=ids, situacao=Mensalidade.Situacao.ABERTO))
    if len(mensalidades) != len(ids):
        raise ValidationError("Seleção inválida: só é possível quitar mensalidades abertas deste sócio.")
    total = sum((m.valor for m in mensalidades), ZERO)
    pagamento = Pagamento.objects.create(instituicao=instituicao, socio=socio, data=data,
        valor=total, forma=forma, referencia=referencia, **_auditoria(usuario))
    for mensalidade in mensalidades:
        AlocacaoPagamento.objects.create(instituicao=instituicao, pagamento=pagamento,
            mensalidade=mensalidade, valor=mensalidade.valor, **_auditoria(usuario))
        mensalidade.situacao = Mensalidade.Situacao.PAGO
        mensalidade.atualizado_por = usuario
        mensalidade.save()
    return pagamento


@transaction.atomic
def abonar(instituicao, mensalidade_id, motivo, usuario):
    m = mensalidades_da(instituicao).select_for_update().get(pk=mensalidade_id)
    if m.situacao != Mensalidade.Situacao.ABERTO or not motivo.strip() or AlocacaoPagamento.objects.filter(mensalidade=m).exists():
        raise ValidationError("Apenas mensalidades em aberto e sem recebimento podem ser abonadas, com motivo.")
    m.situacao = Mensalidade.Situacao.ABONADO
    m.abono_data = timezone.localdate()
    m.abono_motivo = motivo.strip()
    m.atualizado_por = usuario
    m.save()
    return m
