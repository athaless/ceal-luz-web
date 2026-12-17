from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class Pessoa(models.Model):
    nome = models.CharField("nome completo", max_length=180)
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    ativo = models.BooleanField(default=True)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="pessoa",
        verbose_name="conta de acesso",
    )

    class Meta:
        ordering = ["nome", "pk"]

    def __str__(self):
        return self.nome


class Socio(models.Model):
    pessoa = models.OneToOneField(Pessoa, on_delete=models.PROTECT, related_name="socio")
    matricula = models.CharField("matrícula", max_length=40, unique=True)
    ingresso = models.DateField("data de ingresso")
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "sócio"
        verbose_name_plural = "sócios"
        ordering = ["pessoa__nome", "pk"]

    def __str__(self):
        return f"{self.pessoa} ({self.matricula})"


class Atividade(models.Model):
    codigo = models.CharField("código", max_length=30, unique=True)
    nome = models.CharField(max_length=120)
    descricao = models.TextField("descrição", blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome", "pk"]

    def __str__(self):
        return f"{self.codigo} — {self.nome}"


class Grupo(models.Model):
    class Dia(models.IntegerChoices):
        SEGUNDA = 0, "Segunda"
        TERCA = 1, "Terça"
        QUARTA = 2, "Quarta"
        QUINTA = 3, "Quinta"
        SEXTA = 4, "Sexta"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    class Modalidade(models.TextChoices):
        PRESENCIAL = "presencial", "Presencial"
        ONLINE = "online", "Online"
        HIBRIDO = "hibrido", "Híbrido"

    atividade = models.ForeignKey(Atividade, on_delete=models.PROTECT, related_name="grupos")
    nome = models.CharField(max_length=120, unique=True)
    dia_semana = models.IntegerField(choices=Dia.choices)
    horario = models.TimeField("horário", null=True, blank=True)
    modalidade = models.CharField(max_length=12, choices=Modalidade.choices, default=Modalidade.PRESENCIAL)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["dia_semana", "horario", "nome"]

    def __str__(self):
        return self.nome


class Participacao(models.Model):
    class Tipo(models.TextChoices):
        IDE = "ide", "IDE"
        TRABALHADOR = "trabalhador", "Trabalhador"

    class Funcao(models.TextChoices):
        ATENDIDO = "atendido", "Atendido"
        DIRIGENTE = "dirigente", "Dirigente"
        FACILITADOR = "facilitador", "Facilitador"
        OPERADOR = "operador", "Operador de TI"
        PALESTRANTE = "palestrante", "Palestrante"
        TRABALHADOR = "trabalhador", "Trabalhador"
        COORDENADOR = "coordenador", "Coordenador"

    pessoa = models.ForeignKey(Pessoa, on_delete=models.PROTECT, related_name="participacoes")
    grupo = models.ForeignKey(Grupo, on_delete=models.PROTECT, related_name="participacoes")
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    funcao = models.CharField("função", max_length=16, choices=Funcao.choices)
    entrada = models.DateField("data de entrada")
    saida = models.DateField("data de saída", null=True, blank=True)

    class Meta:
        verbose_name = "participação"
        verbose_name_plural = "participações"
        ordering = ["-entrada", "pk"]
        constraints = [
            models.CheckConstraint(condition=Q(tipo="ide", funcao="atendido") | Q(
                tipo="trabalhador", funcao__in=["dirigente", "facilitador", "operador",
                                                "palestrante", "trabalhador", "coordenador"]),
                name="participacao_tipo_funcao"),
            models.CheckConstraint(condition=Q(saida__isnull=True) | Q(saida__gte=models.F("entrada")),
                                   name="participacao_datas_validas"),
            models.UniqueConstraint(fields=["pessoa", "grupo", "tipo", "funcao"],
                                    condition=Q(saida__isnull=True), name="participacao_aberta_unica"),
        ]

    def clean(self):
        super().clean()
        if self.tipo == self.Tipo.IDE and self.funcao != self.Funcao.ATENDIDO:
            raise ValidationError({"funcao": "IDE deve ter a função Atendido."})
        if self.tipo == self.Tipo.TRABALHADOR and self.funcao == self.Funcao.ATENDIDO:
            raise ValidationError({"funcao": "Trabalhador deve ter uma função de trabalho."})
        if self.saida and self.entrada and self.saida < self.entrada:
            raise ValidationError({"saida": "A saída não pode ser anterior à entrada."})

    def __str__(self):
        return f"{self.pessoa} — {self.grupo} ({self.get_funcao_display()})"
