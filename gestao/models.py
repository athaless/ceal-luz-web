from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Instituicao(models.Model):
    codigo = models.SlugField(max_length=30, unique=True)
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "instituição"
        verbose_name_plural = "instituições"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class AcessoInstitucional(models.Model):
    class Perfil(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        SECRETARIA = "SECRETARIA", "Secretaria"
        TESOURARIA = "TESOURARIA", "Tesouraria"
        COORDENADOR = "COORDENADOR", "Coordenador"
        USUARIO = "USUARIO", "Usuário"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    instituicao = models.ForeignKey(Instituicao, on_delete=models.PROTECT)
    perfil = models.CharField(max_length=15, choices=Perfil.choices)
    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "acesso institucional"
        verbose_name_plural = "acessos institucionais"
        constraints = [models.UniqueConstraint(fields=["usuario", "instituicao"], name="acesso_usuario_instituicao_unico")]

    def __str__(self):
        return f"{self.usuario} — {self.instituicao} ({self.perfil})"


class BaseInstitucional(models.Model):
    instituicao = models.ForeignKey(Instituicao, on_delete=models.PROTECT)
    data_criacao = models.DateTimeField(default=timezone.now, editable=False)
    data_atualizacao = models.DateTimeField(auto_now=True)
    criado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
                                   on_delete=models.SET_NULL, related_name="+")
    atualizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, editable=False,
                                      on_delete=models.SET_NULL, related_name="+")
    scope_fields = ()

    class Meta:
        abstract = True

    def validate_scope(self):
        for field in self.scope_fields:
            if getattr(self, field + "_id", None) and getattr(self, field).instituicao_id != self.instituicao_id:
                raise ValidationError({field: "Registro pertence a outra instituição."})
        if self.pk and type(self).objects.filter(pk=self.pk).exclude(instituicao_id=self.instituicao_id).exists():
            raise ValidationError("Não é permitido transferir registros entre instituições.")

    def clean(self):
        super().clean()
        self.validate_scope()

    def save(self, *args, **kwargs):
        self.validate_scope()
        return super().save(*args, **kwargs)


class BaseAtivavel(BaseInstitucional):
    ativo = models.BooleanField(default=True)
    data_ativacao = models.DateField(null=True, blank=True, editable=False)
    data_inativacao = models.DateField(null=True, blank=True, editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        previous = type(self).objects.filter(pk=self.pk).values_list("ativo", flat=True).first() if self.pk else None
        if previous is None or previous != self.ativo:
            field = "data_ativacao" if self.ativo else "data_inativacao"
            setattr(self, field, timezone.localdate())
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {field, "data_atualizacao"}
        return super().save(*args, **kwargs)


class Pessoa(BaseAtivavel):
    nome = models.CharField("nome completo", max_length=180)
    email = models.EmailField(blank=True)
    telefone = models.CharField(max_length=30, blank=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="pessoas_institucionais",
        verbose_name="conta de acesso",
    )

    class Meta:
        ordering = ["nome", "pk"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "usuario"], name="pessoa_conta_instituicao_unica")]

    def __str__(self):
        return self.nome


class Socio(BaseAtivavel):
    scope_fields = ('pessoa',)
    pessoa = models.OneToOneField(Pessoa, on_delete=models.PROTECT, related_name="socio")
    matricula = models.CharField("matrícula", max_length=40)
    ingresso = models.DateField("data de ingresso")

    class Meta:
        verbose_name = "sócio"
        verbose_name_plural = "sócios"
        ordering = ["pessoa__nome", "pk"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "matricula"], name="socio_matricula_instituicao_unica")]

    def __str__(self):
        return f"{self.pessoa} ({self.matricula})"


class Atividade(BaseAtivavel):
    codigo = models.CharField("código", max_length=30)
    nome = models.CharField(max_length=120)
    descricao = models.TextField("descrição", blank=True)

    class Meta:
        ordering = ["nome", "pk"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "codigo"], name="atividade_codigo_instituicao_unico")]

    def __str__(self):
        return f"{self.codigo} — {self.nome}"


class Grupo(BaseAtivavel):
    scope_fields = ('atividade',)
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
    nome = models.CharField(max_length=120)
    dia_semana = models.IntegerField(choices=Dia.choices)
    horario = models.TimeField("horário", null=True, blank=True)
    modalidade = models.CharField(max_length=12, choices=Modalidade.choices, default=Modalidade.PRESENCIAL)

    class Meta:
        ordering = ["dia_semana", "horario", "nome"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "nome"], name="grupo_nome_instituicao_unico")]

    def __str__(self):
        return self.nome


class Participacao(BaseInstitucional):
    scope_fields = ('pessoa', 'grupo')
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
    funcao = models.CharField(
        "função", max_length=16, choices=Funcao.choices,
        help_text="IDE: somente Atendido. Trabalhador: qualquer função, inclusive Atendido.",
    )
    entrada = models.DateField("data de entrada")
    saida = models.DateField("data de saída", null=True, blank=True)

    class Meta:
        verbose_name = "participação"
        verbose_name_plural = "participações"
        ordering = ["-entrada", "pk"]
        constraints = [
            models.CheckConstraint(condition=Q(tipo="ide", funcao="atendido") | Q(
                tipo="trabalhador", funcao__in=["atendido", "dirigente", "facilitador", "operador",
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
        if self.saida and self.entrada and self.saida < self.entrada:
            raise ValidationError({"saida": "A saída não pode ser anterior à entrada."})

    def __str__(self):
        return f"{self.pessoa} — {self.grupo} ({self.get_funcao_display()})"


class EventoCadastro(models.Model):
    instituicao = models.ForeignKey(Instituicao, on_delete=models.PROTECT)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    modelo = models.CharField(max_length=30)
    registro_id = models.PositiveBigIntegerField()
    evento = models.CharField(max_length=30)
    data = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data"]
