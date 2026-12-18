from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Socio
from .matriculas import sugerir_matricula


class SocioForm(forms.ModelForm):
    class Meta:
        model = Socio
        fields = ("pessoa", "matricula", "ingresso", "modalidade_contribuicao", "ativo")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["matricula"].disabled = True
            self.fields["pessoa"].disabled = True
            self.fields["matricula"].help_text = "Matrícula emitida: não pode ser alterada nem reutilizada."
        else:
            self.fields["matricula"].required = False
            self.fields["matricula"].help_text = "Formato sugerido AAAAMM-NNNN, pela data de ingresso. Edite antes de salvar ou deixe vazio para gerar. Não use CPF/RG."
            self.fields["matricula"].widget.attrs["placeholder"] = "Gerada automaticamente se vazia"
            if not self.initial.get("ingresso"):
                self.initial["ingresso"] = timezone.localdate()

    def clean(self):
        data = super().clean()
        if self.instance.pk:
            for field, original in [("matricula", self.instance.matricula), ("pessoa", str(self.instance.pessoa_id))]:
                if field in self.data and self.data[field] != original:
                    self.add_error(field, "Este identificador é imutável após o cadastro.")
            return data
        if "matricula" in data and not data["matricula"] and data.get("ingresso"):
            try:
                data["matricula"] = sugerir_matricula(self.instance.instituicao_id, data["ingresso"])
            except ValidationError as exc:
                self.add_error("matricula", exc)
        if data.get("matricula") and Socio.objects.filter(instituicao_id=self.instance.instituicao_id,
                                                        matricula=data["matricula"]).exists():
            self.add_error("matricula", "Esta matrícula já está cadastrada nesta instituição. Escolha outra ou solicite uma nova sugestão.")
        return data
