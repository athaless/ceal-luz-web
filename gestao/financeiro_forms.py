from datetime import date
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Socio
from .financeiro_models import FormaPagamento


class CompetenciaField(forms.CharField):
    widget = forms.DateInput(attrs={"type": "month", "placeholder": "AAAA-MM"}, format="%Y-%m")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, max_length=7, **kwargs)

    def clean(self, value):
        value = super().clean(value)
        try:
            if len(value) != 7 or value[4] != "-":
                raise ValueError
            d = date.fromisoformat(value + "-01")
            if not 1900 <= d.year <= 2100:
                raise ValueError
            return d
        except ValueError:
            raise ValidationError("Informe mês e ano válidos.") from None


class GeracaoForm(forms.Form):
    competencia = CompetenciaField(label="Competência")


class CompromissoForm(forms.Form):
    vigencia = CompetenciaField(label="Competência inicial", help_text="O valor vale a partir deste mês, até uma nova vigência.")
    valor = forms.DecimalField(label="Valor mensal (R$)", max_digits=12, decimal_places=2, min_value=0, localize=True)
    dia_vencimento = forms.IntegerField(label="Dia do vencimento", min_value=1, max_value=28, initial=10,
        help_text="Escolha de 1 a 28 para ser válido em todos os meses.")
    observacao = forms.CharField(label="Observação (opcional)", max_length=250, required=False)

    def __init__(self, *args, socio, **kwargs):
        super().__init__(*args, **kwargs)
        self.socio = socio
        if socio.modalidade_contribuicao != Socio.Modalidade.MENSAL:
            self.initial["valor"] = 0
            self.fields["valor"].disabled = True

    def clean_valor(self):
        valor = self.cleaned_data["valor"]
        if self.socio.modalidade_contribuicao == Socio.Modalidade.MENSAL and valor <= 0:
            raise ValidationError("Informe um valor positivo para a modalidade Mensal; use Isento para valor zero.")
        return valor


class RecebimentoForm(forms.Form):
    data = forms.DateField(label="Data do recebimento", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d", "%d/%m/%Y"])
    forma = forms.ChoiceField(label="Forma de pagamento", choices=FormaPagamento.choices)
    referencia = forms.CharField(label="Referência / observação (opcional)", max_length=250, required=False)

    def clean_data(self):
        data = self.cleaned_data["data"]
        if data > timezone.localdate():
            raise ValidationError("A data do recebimento não pode ser futura.")
        return data


class MensalidadesChoice(forms.ModelMultipleChoiceField):
    def label_from_instance(self, m):
        valor = f"{m.valor:.2f}".replace(".", ",")
        return f"{m.competencia:%m/%Y} — R$ {valor} · vencimento {m.vencimento:%d/%m/%Y}"


class PagamentoForm(RecebimentoForm):
    def __init__(self, *args, mensalidades, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["mensalidades"] = MensalidadesChoice(queryset=mensalidades, widget=forms.CheckboxSelectMultiple,
            label="Mensalidades a quitar", help_text="Selecione uma ou mais competências. O total é calculado pelo sistema.")
        self.order_fields(["mensalidades", "data", "forma", "referencia"])


class AbonoForm(forms.Form):
    motivo = forms.CharField(label="Motivo do abono", max_length=250, widget=forms.Textarea(attrs={"rows": 3}))


class DoacaoForm(RecebimentoForm):
    doador = forms.CharField(label="Doador (opcional)", max_length=180, required=False)
    valor = forms.DecimalField(label="Valor da doação (R$)", max_digits=12, decimal_places=2, min_value=Decimal("0.01"), localize=True)
    observacao = forms.CharField(label="Observação (opcional)", max_length=250, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop("referencia")
        self.order_fields(["doador", "valor", "data", "forma", "observacao"])
