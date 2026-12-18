from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Modulo(models.Model):
    codigo = models.SlugField(max_length=40, unique=True)
    nome = models.CharField(max_length=120)
    disponivel = models.BooleanField(default=False, help_text="Funcionalidade entregue nesta versão do software.")
    essencial = models.BooleanField(default=False, help_text="Módulo obrigatório, independente de plano.")

    class Meta:
        verbose_name = "módulo"
        verbose_name_plural = "módulos"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Plano(models.Model):
    codigo = models.SlugField(max_length=40, unique=True)
    nome = models.CharField(max_length=120)
    descricao = models.TextField(blank=True)
    modulos = models.ManyToManyField(Modulo, through="PlanoModulo", blank=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class PlanoModulo(models.Model):
    plano = models.ForeignKey(Plano, on_delete=models.CASCADE)
    modulo = models.ForeignKey(Modulo, on_delete=models.PROTECT)

    class Meta:
        verbose_name = "módulo do plano"
        verbose_name_plural = "módulos do plano"
        constraints = [models.UniqueConstraint(fields=["plano", "modulo"], name="plano_modulo_unico")]


class Instituicao(models.Model):
    codigo = models.SlugField(max_length=30, unique=True)
    nome = models.CharField(max_length=120)
    ativo = models.BooleanField(default=True)
    plano = models.ForeignKey(Plano, null=True, blank=True, on_delete=models.PROTECT,
        help_text="Plano de referência. Sem plano, somente módulos essenciais e liberações explícitas.")

    class Meta:
        verbose_name = "instituição"
        verbose_name_plural = "instituições"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class InstituicaoModulo(models.Model):
    instituicao = models.ForeignKey(Instituicao, on_delete=models.PROTECT)
    modulo = models.ForeignKey(Modulo, on_delete=models.PROTECT)
    habilitado = models.BooleanField(default=True,
        help_text="Sobrescreve o plano de referência; excluir esta configuração volta ao plano.")

    class Meta:
        verbose_name = "módulo da instituição"
        verbose_name_plural = "módulos por instituição"
        ordering = ["instituicao__nome", "modulo__nome"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "modulo"], name="instituicao_modulo_unico")]

    def clean(self):
        super().clean()
        if self.modulo_id and self.modulo.essencial and not self.habilitado:
            raise ValidationError({"habilitado": "Módulo essencial não pode ser desabilitado."})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.instituicao} — {self.modulo}"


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

    def validate_vinculos(self):
        if self.ativo or not self.pk:
            return
        if Socio.objects.filter(pessoa_id=self.pk, ativo=True).exists():
            raise ValidationError({"ativo": "Inative primeiro o vínculo de sócio."})
        if Participacao.objects.filter(pessoa_id=self.pk, saida__isnull=True).exists():
            raise ValidationError({"ativo": "Encerre primeiro as participações abertas desta pessoa."})

    def clean(self):
        super().clean()
        self.validate_vinculos()

    def save(self, *args, **kwargs):
        self.validate_vinculos()
        return super().save(*args, **kwargs)

    class Meta:
        ordering = ["nome", "pk"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "usuario"], name="pessoa_conta_instituicao_unica")]

    def __str__(self):
        return self.nome


class Socio(BaseAtivavel):
    class Modalidade(models.TextChoices):
        MENSAL = "MENSAL", "Mensal"
        ISENTO = "ISENTO", "Isento"
        ESPONTANEA = "ESPONTANEA", "Espontânea"
        A_DEFINIR = "A_DEFINIR", "A definir (sem compromisso registrado)"

    scope_fields = ('pessoa',)
    pessoa = models.OneToOneField(Pessoa, on_delete=models.PROTECT, related_name="socio")
    matricula = models.CharField("matrícula", max_length=40)
    ingresso = models.DateField("data de ingresso")
    modalidade_contribuicao = models.CharField("modalidade de contribuição", max_length=12,
        choices=Modalidade.choices, default=Modalidade.A_DEFINIR)

    def validate_membership(self):
        if self.pk and Trabalhador.objects.filter(socio_id=self.pk).exists():
            if Trabalhador.objects.filter(socio_id=self.pk, ativo=True).exists():
                if not self.ativo:
                    raise ValidationError({"ativo": "Inative primeiro o vínculo de trabalhador."})
                if self.modalidade_contribuicao not in (self.Modalidade.MENSAL, self.Modalidade.ISENTO):
                    raise ValidationError({"modalidade_contribuicao": "Trabalhador ativo deve ser mensal ou isento."})
        if self.ativo and self.pessoa_id and not Pessoa.objects.filter(pk=self.pessoa_id, ativo=True).exists():
            raise ValidationError({"pessoa": "Reative o cadastro da pessoa antes de manter um sócio ativo."})

    def validate_identidade(self):
        if self.pk:
            anterior = Socio.objects.filter(pk=self.pk).values("pessoa_id", "matricula").first()
            if anterior:
                if anterior["matricula"] != self.matricula:
                    raise ValidationError({"matricula": "A matrícula emitida não pode ser alterada."})
                if anterior["pessoa_id"] != self.pessoa_id:
                    raise ValidationError({"pessoa": "A pessoa vinculada ao sócio não pode ser trocada."})
        if not self.matricula or not self.matricula.strip():
            raise ValidationError({"matricula": "Informe ou gere uma matrícula."})

    def clean(self):
        super().clean()
        self.validate_identidade()
        self.validate_membership()

    def save(self, *args, **kwargs):
        if not self.pk and not self.matricula and self.instituicao_id and self.ingresso:
            from .matriculas import sugerir_matricula
            self.matricula = sugerir_matricula(self.instituicao_id, self.ingresso)
        self.validate_identidade()
        self.validate_membership()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Sócio não pode ser excluído; use a inativação.")

    class Meta:
        verbose_name = "sócio"
        verbose_name_plural = "sócios"
        ordering = ["pessoa__nome", "pk"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "matricula"], name="socio_matricula_instituicao_unica")]

    def __str__(self):
        return f"{self.pessoa} ({self.matricula})"


class Trabalhador(BaseAtivavel):
    scope_fields = ("socio",)
    socio = models.OneToOneField(Socio, on_delete=models.PROTECT, related_name="trabalhador", verbose_name="sócio")
    ingresso = models.DateField("data de ingresso")

    class Meta:
        verbose_name = "trabalhador"
        verbose_name_plural = "trabalhadores"
        ordering = ["socio__pessoa__nome", "pk"]

    def validate_membership(self):
        if not self.socio_id:
            return
        if self.pk and Trabalhador.objects.filter(pk=self.pk).exclude(socio_id=self.socio_id).exists():
            raise ValidationError({"socio": "O vínculo de sócio não pode ser trocado."})
        if self.ativo:
            if not Pessoa.objects.filter(pk=self.socio.pessoa_id, ativo=True).exists():
                raise ValidationError({"socio": "Reative o cadastro da pessoa antes de ativar o trabalhador."})
            if not self.socio.ativo or self.socio.modalidade_contribuicao not in (Socio.Modalidade.MENSAL, Socio.Modalidade.ISENTO):
                raise ValidationError({"socio": "Escolha um sócio ativo, mensal ou isento."})
            if self.ingresso and self.ingresso < self.socio.ingresso:
                raise ValidationError({"ingresso": "O ingresso não pode anteceder o ingresso como sócio."})
        elif self.pk:
            if Grupo.objects.filter(responsavel_id=self.pk).exists():
                raise ValidationError({"ativo": "Substitua ou retire a responsabilidade pelos grupos antes de inativar."})
            if Participacao.objects.filter(instituicao_id=self.instituicao_id, pessoa_id=self.socio.pessoa_id,
                                             tipo="trabalhador", saida__isnull=True).exists():
                raise ValidationError({"ativo": "Encerre as participações de trabalhador antes de inativar."})

    def clean(self):
        super().clean()
        self.validate_membership()

    def save(self, *args, **kwargs):
        self.validate_membership()
        return super().save(*args, **kwargs)

    def __str__(self):
        return str(self.socio.pessoa)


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
    scope_fields = ('atividade', 'responsavel')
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
    responsavel = models.ForeignKey(Trabalhador, null=True, blank=True, on_delete=models.PROTECT,
        related_name="grupos_responsavel", verbose_name="dirigente responsável",
        help_text="Um trabalhador ativo da mesma instituição. Obrigatório para novos grupos ativos.")
    nome = models.CharField(max_length=120)
    dia_semana = models.IntegerField(choices=Dia.choices)
    horario = models.TimeField("horário", null=True, blank=True)
    modalidade = models.CharField(max_length=12, choices=Modalidade.choices, default=Modalidade.PRESENCIAL)

    class Meta:
        ordering = ["dia_semana", "horario", "nome"]
        constraints = [models.UniqueConstraint(fields=["instituicao", "nome"], name="grupo_nome_instituicao_unico")]

    def validate_responsavel(self):
        if self.ativo and not self.responsavel_id:
            # Grupos ativos preexistentes sem responsável permanecem visíveis para regularização.
            if not self.pk or not Grupo.objects.filter(pk=self.pk, ativo=True, responsavel__isnull=True).exists():
                raise ValidationError({"responsavel": "Informe um dirigente responsável para ativar o grupo."})
        if self.responsavel_id and not Trabalhador.objects.filter(pk=self.responsavel_id, ativo=True,
            socio__ativo=True, socio__pessoa__ativo=True).exists():
            raise ValidationError({"responsavel": "O dirigente deve ser um trabalhador ativo."})

    def clean(self):
        super().clean()
        self.validate_responsavel()

    def save(self, *args, **kwargs):
        self.validate_responsavel()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.nome


class Participacao(BaseInstitucional):
    scope_fields = ('pessoa', 'grupo')
    class Tipo(models.TextChoices):
        IDE = "ide", "IDE"
        TRABALHADOR = "trabalhador", "Trabalhador"
        ESTUDANTE = "estudante", "Estudante / participante"

    class Funcao(models.TextChoices):
        ATENDIDO = "atendido", "Atendido"
        ESTUDANTE = "estudante", "Estudante / participante"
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
        help_text="IDE: Atendido. Estudante: Estudante / participante. Trabalhador: funções de trabalho, Atendido ou Estudante.",
    )
    entrada = models.DateField("data de entrada")
    saida = models.DateField("data de saída", null=True, blank=True)

    class Meta:
        verbose_name = "participação"
        verbose_name_plural = "participações"
        ordering = ["-entrada", "pk"]
        constraints = [
            models.CheckConstraint(condition=Q(tipo="ide", funcao="atendido") | Q(tipo="estudante", funcao="estudante") | Q(
                tipo="trabalhador", funcao__in=["atendido", "estudante", "dirigente", "facilitador", "operador",
                                                "palestrante", "trabalhador", "coordenador"]),
                name="participacao_tipo_funcao"),
            models.CheckConstraint(condition=Q(saida__isnull=True) | Q(saida__gte=models.F("entrada")),
                                   name="participacao_datas_validas"),
            models.UniqueConstraint(fields=["pessoa", "grupo", "tipo", "funcao"],
                                    condition=Q(saida__isnull=True), name="participacao_aberta_unica"),
        ]

    def trabalhador_valido(self):
        return Trabalhador.objects.filter(instituicao_id=self.instituicao_id, socio__instituicao_id=self.instituicao_id,
            socio__pessoa_id=self.pessoa_id, socio__pessoa__ativo=True, socio__ativo=True, ativo=True,
            socio__modalidade_contribuicao__in=[Socio.Modalidade.MENSAL, Socio.Modalidade.ISENTO]).exists()

    @property
    def pendente_regularizacao(self):
        return self.tipo == self.Tipo.TRABALHADOR and self.saida is None and not self.trabalhador_valido()

    def validate_pessoa(self):
        if self.saida is None and self.pessoa_id and not Pessoa.objects.filter(pk=self.pessoa_id, ativo=True).exists():
            raise ValidationError({"pessoa": "Reative o cadastro da pessoa antes de registrar participação aberta."})

    def validate_trabalhador(self):
        if self.tipo != self.Tipo.TRABALHADOR or not self.pessoa_id:
            return
        # Só registros preexistentes podem ser encerrados sem vínculo ativo.
        if self.saida and self.pk and Participacao.objects.filter(pk=self.pk, tipo=self.Tipo.TRABALHADOR,
            pessoa_id=self.pessoa_id, grupo_id=self.grupo_id, instituicao_id=self.instituicao_id).exists():
            return
        if not self.trabalhador_valido():
            raise ValidationError({"pessoa": "Cadastre um trabalhador ativo, vinculado a sócio mensal ou isento desta casa."})

    def save(self, *args, **kwargs):
        self.validate_pessoa()
        self.validate_trabalhador()
        return super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        self.validate_pessoa()
        self.validate_trabalhador()
        if self.tipo == self.Tipo.ESTUDANTE and self.funcao != self.Funcao.ESTUDANTE:
            raise ValidationError({"funcao": "Estudante deve ter a função Estudante / participante."})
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
