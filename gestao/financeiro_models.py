"""Registros financeiros da instituição. Operações de negócio em financeiro.py."""
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .models import BaseInstitucional, Socio


class RegistroFinanceiro(BaseInstitucional):
    """Registros de auditoria não são excluídos ou editados pelo portal."""
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Registro financeiro histórico não pode ser alterado.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Registro financeiro não pode ser excluído.")


class CompromissoContribuicao(RegistroFinanceiro):
    scope_fields = ("socio",)
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="compromissos")
    modalidade = models.CharField(max_length=12, choices=[
        (Socio.Modalidade.MENSAL, "Mensal"), (Socio.Modalidade.ISENTO, "Isento"),
        (Socio.Modalidade.ESPONTANEA, "Espontânea")])
    vigencia = models.DateField("competência inicial")
    valor = models.DecimalField(max_digits=12, decimal_places=2)
    dia_vencimento = models.PositiveSmallIntegerField(default=10)
    observacao = models.CharField("observação", max_length=250, blank=True)

    class Meta:
        ordering = ["-vigencia", "-pk"]
        verbose_name = "compromisso de contribuição"
        verbose_name_plural = "compromissos de contribuição"
        constraints = [
            models.UniqueConstraint(fields=["socio", "vigencia"], name="compromisso_socio_vigencia_unica"),
            models.CheckConstraint(condition=Q(modalidade="MENSAL", valor__gt=0) |
                Q(modalidade__in=["ISENTO", "ESPONTANEA"], valor=0), name="compromisso_modalidade_valor"),
            models.CheckConstraint(condition=Q(dia_vencimento__gte=1, dia_vencimento__lte=28), name="compromisso_dia_valido"),
        ]

    def clean(self):
        super().clean()
        if self.vigencia and self.vigencia.day != 1:
            raise ValidationError({"vigencia": "Informe o primeiro dia da competência."})
        if not self.socio_id or not self.vigencia:
            return
        if not self.socio.ativo or not self.socio.pessoa.ativo:
            raise ValidationError("O sócio deve estar ativo.")
        if self.modalidade != self.socio.modalidade_contribuicao:
            raise ValidationError("A modalidade deve corresponder ao cadastro atual do sócio.")
        if self.vigencia < self.socio.ingresso.replace(day=1):
            raise ValidationError({"vigencia": "A vigência não pode anteceder o ingresso como sócio."})
        if CompromissoContribuicao.objects.filter(socio_id=self.socio_id, vigencia__gte=self.vigencia).exclude(pk=self.pk).exists():
            raise ValidationError({"vigencia": "Informe uma competência posterior à última vigência registrada."})
        if Mensalidade.objects.filter(socio_id=self.socio_id, competencia__gte=self.vigencia).exists():
            raise ValidationError({"vigencia": "Já há mensalidades nesta competência ou posteriores. Preserve-as e escolha uma vigência seguinte."})

    def __str__(self):
        return f"{self.socio} — {self.vigencia:%m/%Y}"


class Mensalidade(BaseInstitucional):
    class Situacao(models.TextChoices):
        ABERTO = "ABERTO", "Em aberto"
        PAGO = "PAGO", "Pago"
        ISENTO = "ISENTO", "Isento"
        ABONADO = "ABONADO", "Abonado"

    scope_fields = ("socio", "compromisso")
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="mensalidades")
    compromisso = models.ForeignKey(CompromissoContribuicao, on_delete=models.PROTECT, related_name="mensalidades")
    competencia = models.DateField("competência")
    vencimento = models.DateField()
    valor = models.DecimalField("valor original", max_digits=12, decimal_places=2)
    situacao = models.CharField(max_length=10, choices=Situacao.choices, default=Situacao.ABERTO)
    abono_motivo = models.CharField("motivo do abono", max_length=250, blank=True)
    abono_data = models.DateField("data do abono", null=True, blank=True)

    class Meta:
        ordering = ["-competencia", "socio__pessoa__nome", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["socio", "competencia"], name="mensalidade_socio_competencia_unica"),
            models.CheckConstraint(condition=Q(situacao="ISENTO", valor=0) |
                Q(situacao__in=["ABERTO", "PAGO", "ABONADO"], valor__gt=0), name="mensalidade_valor_situacao"),
            models.CheckConstraint(condition=(Q(situacao="ABONADO", abono_data__isnull=False) & ~Q(abono_motivo="")) |
                (~Q(situacao="ABONADO") & Q(abono_data__isnull=True, abono_motivo="")), name="mensalidade_abono_consistente"),
        ]
        indexes = [models.Index(fields=["instituicao", "competencia", "situacao"], name="mensalidade_inst_comp_sit")]

    @property
    def vencida(self):
        return self.situacao == self.Situacao.ABERTO and self.vencimento < timezone.localdate()

    def clean(self):
        super().clean()
        if self.competencia and self.competencia.day != 1:
            raise ValidationError({"competencia": "Use o primeiro dia da competência."})
        if self.compromisso_id and self.socio_id and self.competencia:
            c = self.compromisso
            if c.socio_id != self.socio_id or c.vigencia > self.competencia or c.modalidade == Socio.Modalidade.ESPONTANEA:
                raise ValidationError("Compromisso incompatível com o sócio ou competência.")
            if self.valor != c.valor or self.vencimento != self.competencia.replace(day=c.dia_vencimento):
                raise ValidationError("Valor e vencimento devem preservar o compromisso aplicado.")
        if self.pk:
            anterior = Mensalidade.objects.get(pk=self.pk)
            for campo in ("instituicao_id", "socio_id", "compromisso_id", "competencia", "vencimento", "valor"):
                if getattr(anterior, campo) != getattr(self, campo):
                    raise ValidationError("Os dados originais da mensalidade não podem ser alterados.")
            if anterior.situacao != self.Situacao.ABERTO or self.situacao not in (self.Situacao.PAGO, self.Situacao.ABONADO):
                raise ValidationError("Só mensalidades em aberto podem ser quitadas ou abonadas.")
            if self.situacao == self.Situacao.PAGO and not AlocacaoPagamento.objects.filter(mensalidade_id=self.pk).exists():
                raise ValidationError("Pagamento exige uma alocação de recebimento.")
        elif self.situacao not in (self.Situacao.ABERTO, self.Situacao.ISENTO):
            raise ValidationError("Uma nova mensalidade deve estar em aberto ou isenta.")
        if self.situacao == self.Situacao.ABONADO and (not self.abono_motivo.strip() or not self.abono_data):
            raise ValidationError("Informe o motivo e a data do abono.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Mensalidades não podem ser excluídas.")

    def __str__(self):
        return f"{self.socio} — {self.competencia:%m/%Y}"


class FormaPagamento(models.TextChoices):
    PIX = "PIX", "Pix"
    DINHEIRO = "DINHEIRO", "Dinheiro"
    TRANSFERENCIA = "TRANSFERENCIA", "Transferência"
    CARTAO = "CARTAO", "Cartão"
    OUTRO = "OUTRO", "Outro"


class Pagamento(RegistroFinanceiro):
    scope_fields = ("socio",)
    socio = models.ForeignKey(Socio, on_delete=models.PROTECT, related_name="pagamentos")
    data = models.DateField("data do recebimento")
    valor = models.DecimalField(max_digits=12, decimal_places=2)
    forma = models.CharField("forma de pagamento", max_length=15, choices=FormaPagamento.choices)
    referencia = models.CharField("referência / observação", max_length=250, blank=True)

    class Meta:
        ordering = ["-data", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(valor__gt=0), name="pagamento_valor_positivo")]
        indexes = [models.Index(fields=["instituicao", "data"], name="pagamento_inst_data")]

    def clean(self):
        super().clean()
        if self.data and self.data > timezone.localdate():
            raise ValidationError({"data": "A data do recebimento não pode ser futura."})


class AlocacaoPagamento(RegistroFinanceiro):
    scope_fields = ("pagamento", "mensalidade")
    pagamento = models.ForeignKey(Pagamento, on_delete=models.PROTECT, related_name="alocacoes")
    mensalidade = models.OneToOneField(Mensalidade, on_delete=models.PROTECT, related_name="alocacao")
    valor = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(valor__gt=0), name="alocacao_valor_positivo")]

    def clean(self):
        super().clean()
        if self.pagamento_id and self.mensalidade_id:
            m, p = self.mensalidade, self.pagamento
            if m.socio_id != p.socio_id or m.situacao != Mensalidade.Situacao.ABERTO or self.valor != m.valor:
                raise ValidationError("A alocação deve quitar integralmente uma mensalidade aberta do mesmo sócio.")


class Doacao(RegistroFinanceiro):
    data = models.DateField("data do recebimento")
    doador = models.CharField("doador (opcional)", max_length=180, blank=True)
    valor = models.DecimalField(max_digits=12, decimal_places=2)
    forma = models.CharField("forma de pagamento", max_length=15, choices=FormaPagamento.choices)
    observacao = models.CharField("observação", max_length=250, blank=True)

    class Meta:
        verbose_name = "doação"
        verbose_name_plural = "doações"
        ordering = ["-data", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(valor__gt=0), name="doacao_valor_positivo")]
        indexes = [models.Index(fields=["instituicao", "data"], name="doacao_inst_data")]

    def clean(self):
        super().clean()
        if self.data and self.data > timezone.localdate():
            raise ValidationError({"data": "A data do recebimento não pode ser futura."})
