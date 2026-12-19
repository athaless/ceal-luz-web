from datetime import date
from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Atividade, Grupo, Participacao, Pessoa, Socio, Trabalhador, Instituicao, AcessoInstitucional, EventoCadastro, Modulo, Plano, PlanoModulo, InstituicaoModulo
from .features import modulos_habilitados


class POCTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.ceal = Instituicao.objects.get(codigo="ceal")
        cls.luz = Instituicao.objects.get(codigo="luz")
        cls.admin = User.objects.create_user("admin-poc", is_staff=True)
        AcessoInstitucional.objects.create(usuario=cls.admin, instituicao=cls.ceal, perfil="ADMIN")
        cls.secretaria = User.objects.create_user("secretaria", is_staff=True)
        AcessoInstitucional.objects.create(usuario=cls.secretaria, instituicao=cls.ceal, perfil="SECRETARIA")
        cls.coord = User.objects.create_user("coord", is_staff=True)
        AcessoInstitucional.objects.create(usuario=cls.coord, instituicao=cls.ceal, perfil="COORDENADOR")
        cls.tesouraria = User.objects.create_user("tesouraria", is_staff=True)
        AcessoInstitucional.objects.create(usuario=cls.tesouraria, instituicao=cls.ceal, perfil="TESOURARIA")
        cls.comum = User.objects.create_user("comum")
        AcessoInstitucional.objects.create(usuario=cls.comum, instituicao=cls.ceal, perfil="USUARIO")
        cls.pessoa = Pessoa.objects.create(instituicao=cls.ceal, nome="Pessoa de teste", usuario=cls.comum)
        cls.outra = Pessoa.objects.create(instituicao=cls.ceal, nome="Pessoa reservada")
        cls.socio = Socio.objects.create(instituicao=cls.ceal, pessoa=cls.pessoa, matricula="T1", ingresso=date(2026, 1, 1), modalidade_contribuicao="MENSAL")
        cls.trabalhador = Trabalhador.objects.create(instituicao=cls.ceal, socio=cls.socio, ingresso=date(2026, 1, 1))
        cls.atividade = Atividade.objects.create(instituicao=cls.ceal, codigo="PSE", nome="PSE")
        cls.grupo = Grupo.objects.create(instituicao=cls.ceal, atividade=cls.atividade, responsavel=cls.trabalhador, nome="PSE-Teste", dia_semana=0)
        cls.grupo2 = Grupo.objects.create(instituicao=cls.ceal, atividade=cls.atividade, responsavel=cls.trabalhador, nome="Outro Grupo", dia_semana=2)
        cls.part = Participacao.objects.create(instituicao=cls.ceal, pessoa=cls.pessoa, grupo=cls.grupo, funcao="atendido", entrada=date(2026, 1, 1))
        Participacao.objects.create(instituicao=cls.ceal, pessoa=cls.pessoa, grupo=cls.grupo2, funcao="operador", entrada=date(2026, 1, 1))
        Participacao.objects.create(instituicao=cls.ceal, pessoa=cls.outra, grupo=cls.grupo, funcao="atendido", entrada=date(2026, 1, 1))

    def test_multiplos_papeis(self):
        self.assertEqual(self.pessoa.participacoes.count(), 2)
        self.assertEqual(self.pessoa.socio.matricula, "T1")

    def test_validacao_funcao(self):
        with self.assertRaises(ValidationError):
            Participacao(instituicao=self.ceal, pessoa=self.outra, grupo=self.grupo, funcao="operador",
                          entrada=date(2026, 1, 1)).full_clean()
        with self.assertRaises(ValidationError):
            Participacao.objects.create(instituicao=self.ceal, pessoa=self.outra, grupo=self.grupo,
                                         funcao="operador", entrada=date(2026, 1, 1))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Participacao.objects.create(instituicao=self.ceal, pessoa=self.pessoa, grupo=self.grupo,
                                         funcao="invalida", entrada=date(2026, 1, 1))

    def test_duplicidade_aberta(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Participacao.objects.create(instituicao=self.ceal, pessoa=self.pessoa, grupo=self.grupo, funcao="atendido", entrada=date(2026, 2, 1))

    def test_relacoes_protegidas(self):
        with self.assertRaises(ProtectedError):
            self.pessoa.delete()

    def test_dashboard_usuario_apenas_proprios(self):
        self.client.force_login(self.comum)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "PSE-Teste")
        self.assertContains(response, "Outro Grupo")
        self.assertNotContains(response, "Pessoa reservada")
        self.assertEqual(len(response.context["cards"]), 0)
        self.assertEqual(len(response.context["pessoais"]), 2)
        self.assertEqual(self.client.get(reverse("module_list", args=["pessoas"])).status_code, 403)

    def test_admin_cadastra_e_nao_gerencia_contas(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("module_add", args=["pessoas"]), {
            "nome": "Nova Demo", "email": "demo@example.invalid", "ativo": "on", "usuario": self.comum.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(Pessoa.objects.get(nome="Nova Demo").usuario)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin:gestao_acessoinstitucional_changelist")).status_code, 302)
        self.assertContains(self.client.get(reverse("home")), "Participações abertas")

    def test_secretaria_nao_exclui(self):
        self.client.force_login(self.secretaria)
        url = reverse("module_delete", args=["grupos", self.grupo.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)

    def test_coordenador_nao_edita_pessoas_nem_grupos(self):
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(reverse("module_add", args=["participacoes"])).status_code, 200)
        self.assertEqual(self.client.post(reverse("module_edit", args=["pessoas", self.pessoa.pk]),
                                         {"nome": "Alteração"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("module_add", args=["grupos"]), {"nome": "Novo"}).status_code, 403)

    def test_tesouraria_nao_acessa_participacoes(self):
        self.client.force_login(self.tesouraria)
        self.assertEqual(self.client.get(reverse("module_list", args=["socios"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("module_list", args=["participacoes"])).status_code, 403)
        self.assertEqual(self.client.get(reverse("module_edit", args=["participacoes", self.part.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("module_add", args=["pessoas"])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("home")), "Participações abertas")

    @override_settings(DEBUG=True)
    def test_seed_idempotente(self):
        call_command("seed_demo", instituicao="ceal", stdout=StringIO())
        counts = [m.objects.count() for m in (Pessoa, Socio, Atividade, Grupo, Participacao)]
        call_command("seed_demo", instituicao="ceal", stdout=StringIO())
        self.assertEqual(counts, [m.objects.count() for m in (Pessoa, Socio, Atividade, Grupo, Participacao)])

    def test_crud_integrado_portal(self):
        self.client.force_login(self.admin)
        def add(model, data):
            result = self.client.post(reverse("module_add", args=[{"pessoa":"pessoas","socio":"socios","trabalhador":"trabalhadores","atividade":"atividades","grupo":"grupos","participacao":"participacoes"}[model]]), data)
            if result.status_code != 302:
                self.fail(f"Cadastro de {model}: {result.status_code} — {result.context['form'].errors}")
        add("pessoa", {"nome": "Cadastro Completo", "ativo": "on"})
        p = Pessoa.objects.get(nome="Cadastro Completo")
        add("socio", {"pessoa": p.pk, "matricula": "C1", "ingresso": "16/12/2026", "modalidade_contribuicao": "MENSAL", "ativo": "on"})
        add("trabalhador", {"socio": p.socio.pk, "ingresso": "16/12/2026", "ativo": "on"})
        add("atividade", {"codigo": "AUTOCON", "nome": "Autoconhecimento", "ativo": "on"})
        a = Atividade.objects.get(codigo="AUTOCON")
        add("grupo", {"atividade": a.pk, "nome": "AUTOCON-SABADO-9h30",
                      "dia_semana": 5, "horario": "09:30", "modalidade": "presencial", "responsavel": p.socio.trabalhador.pk, "ativo": "on"})
        g = Grupo.objects.get(nome="AUTOCON-SABADO-9h30")
        add("participacao", {"pessoa": p.pk, "grupo": g.pk, "funcao": "operador", "entrada": "16/12/2026"})
        part = Participacao.objects.get(pessoa=p, grupo=g)
        url = reverse("module_edit", args=["participacoes", part.pk])
        r = self.client.post(url, {"pessoa": p.pk, "grupo": g.pk, "funcao": "operador", "entrada": "16/12/2026", "saida": "17/12/2026"})
        self.assertEqual(r.status_code, 302)
        part.refresh_from_db()
        self.assertEqual(part.saida, date(2026, 12, 17))
        r = self.client.post(reverse("module_delete", args=["participacoes", part.pk]), {"post": "yes"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Participacao.objects.filter(pk=part.pk).exists())

    def test_data_saida_invalida(self):
        p = Participacao(instituicao=self.ceal, pessoa=self.pessoa, grupo=self.grupo2, funcao="atendido",
                         entrada=date(2026, 2, 1), saida=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            p.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            p.save()

    def test_trabalhador_pode_ser_atendido_em_outro_grupo(self):
        reiki = Atividade.objects.create(instituicao=self.ceal, codigo="REIKI", nome="Reiki")
        grupo = Grupo.objects.create(instituicao=self.ceal, atividade=reiki, responsavel=self.trabalhador, nome="REIKI-TESTE", dia_semana=3)
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse("module_add", args=["participacoes"]), {
            "pessoa": self.pessoa.pk, "grupo": grupo.pk, "funcao": "atendido", "entrada": "16/12/2026",
        })
        self.assertEqual(resposta.status_code, 302)
        p = Participacao.objects.get(pessoa=self.pessoa, grupo=grupo)
        p.full_clean()
        self.assertEqual(p.funcao, "atendido")
        self.assertTrue(self.pessoa.participacoes.filter(funcao="operador").exists())

    def test_todas_funcoes_trabalhador_e_publico(self):
        for funcao in Participacao.Funcao.values:
            with self.subTest(funcao=funcao):
                p = Participacao(instituicao=self.ceal, pessoa=self.outra, grupo=self.grupo2,
                                 funcao=funcao, entrada=date(2026, 1, 1))
                if funcao in Participacao.FUNCOES_TRABALHO:
                    with self.assertRaises(ValidationError):
                        p.full_clean()
                    with self.assertRaises(ValidationError):
                        p.save()
                else:
                    p.full_clean()
                    p.save()
        socio = Socio.objects.create(instituicao=self.ceal, pessoa=self.outra, matricula="OUTRA", ingresso=date(2026, 1, 1), modalidade_contribuicao="ISENTO")
        Trabalhador.objects.create(instituicao=self.ceal, socio=socio, ingresso=date(2026, 1, 1))
        for funcao in Participacao.FUNCOES_TRABALHO:
            p = Participacao(instituicao=self.ceal, pessoa=self.outra, grupo=self.grupo2,
                             funcao=funcao, entrada=date(2026, 1, 1))
            p.full_clean()
            p.save()

    def test_portal_rejeita_pessoa_sem_vinculo_em_funcao_de_trabalho(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("module_add", args=["participacoes"]), {
            "pessoa": self.outra.pk, "grupo": self.grupo2.pk,
            "funcao": "dirigente", "entrada": "16/12/2026",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cadastre um trabalhador ativo")
        self.assertFalse(Participacao.objects.filter(pessoa=self.outra, grupo=self.grupo2, funcao="dirigente").exists())

    def test_portal_dashboard_e_menu_por_perfil(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("home"))
        for slug in ("pessoas", "socios", "atividades", "grupos", "participacoes"):
            self.assertContains(response, reverse("module_list", args=[slug]))
        self.client.force_login(self.tesouraria)
        response = self.client.get(reverse("home"))
        self.assertContains(response, reverse("module_list", args=["socios"]))
        self.assertNotContains(response, reverse("module_list", args=["participacoes"]))
        self.assertNotContains(response, reverse("module_list", args=["grupos"]))

    def test_portal_usuario_comum_e_anonimo(self):
        url = reverse("module_list", args=["pessoas"])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.comum)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.get(reverse("module_detail", args=["pessoas", self.pessoa.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("module_add", args=["pessoas"]), {"nome": "Invasão"}).status_code, 403)

    def test_portal_pessoa_crud_sem_elevar_privilegios(self):
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["pessoas"])
        self.assertNotContains(self.client.get(url), 'name="usuario"')
        result = self.client.post(url, {"nome": "Portal Teste", "ativo": "on", "usuario": self.comum.pk})
        self.assertEqual(result.status_code, 302)
        p = Pessoa.objects.get(nome="Portal Teste")
        self.assertIsNone(p.usuario)
        self.assertContains(self.client.get(reverse("module_detail", args=["pessoas", p.pk])), "Portal Teste")
        edit = reverse("module_edit", args=["pessoas", p.pk])
        self.assertEqual(self.client.post(edit, {"nome": "Portal Editado", "ativo": "on"}).status_code, 302)
        p.refresh_from_db()
        self.assertEqual(p.nome, "Portal Editado")
        delete = reverse("module_delete", args=["pessoas", p.pk])
        self.assertEqual(self.client.get(delete).status_code, 200)
        self.assertTrue(Pessoa.objects.filter(pk=p.pk).exists())
        self.assertEqual(self.client.post(delete).status_code, 302)
        self.assertFalse(Pessoa.objects.filter(pk=p.pk).exists())

    def test_portal_cadastra_todos_modulos_e_roster(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse("module_add", args=["pessoas"]),
                         {"nome": "Visitante Fictício", "ativo": "on"}).status_code, 302)
        p = Pessoa.objects.get(nome="Visitante Fictício")
        self.assertEqual(self.client.post(reverse("module_add", args=["socios"]),
                         {"pessoa": p.pk, "matricula": "PORTAL", "ingresso": "2026-01-01",
                          "modalidade_contribuicao": "ISENTO", "ativo": "on"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("module_add", args=["trabalhadores"]), {"socio": p.socio.pk, "ingresso": "2026-01-01", "ativo": "on"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("module_add", args=["atividades"]),
                         {"codigo": "REIKI", "nome": "Reiki", "ativo": "on"}).status_code, 302)
        a = Atividade.objects.get(codigo="REIKI")
        self.assertEqual(self.client.post(reverse("module_add", args=["grupos"]),
                         {"atividade": a.pk, "nome": "REIKI-TESTE", "dia_semana": 1,
                          "horario": "21:00", "modalidade": "presencial", "responsavel": p.socio.trabalhador.pk, "ativo": "on"}).status_code, 302)
        g = Grupo.objects.get(nome="REIKI-TESTE")
        url = reverse("module_add", args=["participacoes"])
        data = {"pessoa": p.pk, "grupo": g.pk, "funcao": "atendido",
                "entrada": "2026-01-01"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        response = self.client.get(reverse("module_detail", args=["grupos", g.pk]))
        self.assertContains(response, "Visitante Fictício")
        self.assertContains(response, "Atendido")
        self.assertContains(self.client.post(url, data), "Esta pessoa já possui uma participação aberta")

    def test_portal_permissoes_escrita_e_protecao_fk(self):
        self.client.force_login(self.secretaria)
        self.assertEqual(self.client.post(reverse("module_delete", args=["pessoas", self.pessoa.pk])).status_code, 403)
        self.client.force_login(self.coord)
        self.assertEqual(self.client.post(reverse("module_edit", args=["pessoas", self.pessoa.pk]),
                                         {"nome": "Alterado"}).status_code, 403)
        self.client.force_login(self.tesouraria)
        self.assertEqual(self.client.get(reverse("module_detail", args=["participacoes", self.part.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("module_add", args=["socios"])).status_code, 200)
        self.client.force_login(self.admin)
        response = self.client.post(reverse("module_delete", args=["pessoas", self.pessoa.pk]), follow=True)
        self.assertContains(response, "não pode ser excluído")
        self.assertTrue(Pessoa.objects.filter(pk=self.pessoa.pk).exists())

    def test_portal_busca_filtros_e_paginacao(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("module_list", args=["participacoes"]), {"q": "Outro Grupo", "funcao": "operador"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertContains(response, "Operador de TI")
        self.assertNotContains(response, "Pessoa reservada")
        Pessoa.objects.bulk_create([Pessoa(instituicao=self.ceal, nome=f"Fictícia {i:02}") for i in range(25)])
        response = self.client.get(reverse("module_list", args=["pessoas"]), {"q": "Fictícia", "page": 2})
        self.assertEqual(response.context["page_obj"].paginator.count, 25)
        self.assertEqual(len(response.context["rows"]), 5)

    def test_portal_csrf_e_metodos(self):
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        response = client.post(reverse("module_add", args=["pessoas"]), {"nome": "Sem token"})
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.put(reverse("module_delete", args=["pessoas", self.pessoa.pk])).status_code, 405)

    def test_isolamento_listas_urls_e_formularios(self):
        outra = Pessoa.objects.create(instituicao=self.luz, nome="Segredo LUZ")
        atividade = Atividade.objects.create(instituicao=self.luz, codigo="PSE", nome="Outro PSE")
        grupo = Grupo.objects.create(instituicao=self.luz, atividade=atividade, nome="Grupo LUZ", dia_semana=0, ativo=False)
        Participacao.objects.create(instituicao=self.luz, pessoa=outra, grupo=grupo,
                                     funcao="atendido", entrada=date(2026, 1, 1))
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(reverse("module_list", args=["pessoas"])), "Segredo LUZ")
        self.assertNotContains(self.client.get(reverse("module_list", args=["participacoes"]), {"q": "Segredo"}), "Segredo LUZ")
        self.assertNotContains(self.client.get(reverse("home")), "Grupo LUZ")
        for action in ("module_detail", "module_edit", "module_delete"):
            self.assertEqual(self.client.get(reverse(action, args=["pessoas", outra.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("module_delete", args=["pessoas", outra.pk])).status_code, 404)
        response = self.client.post(reverse("module_add", args=["participacoes"]), {
            "pessoa": outra.pk, "grupo": self.grupo.pk, "funcao": "atendido",
            "entrada": "2026-01-01",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("pessoa", response.context["form"].errors)
        self.assertEqual(self.client.post(reverse("selecionar_instituicao"), {"instituicao": self.luz.pk}).status_code, 403)
        with self.assertRaises(ValidationError):
            Grupo.objects.create(instituicao=self.ceal, atividade=atividade, nome="Inválido", dia_semana=0)

    def test_usuario_duas_casas_perfis_distintos_e_revogacao(self):
        acesso = AcessoInstitucional.objects.create(usuario=self.admin, instituicao=self.luz, perfil="USUARIO")
        Pessoa.objects.create(instituicao=self.luz, usuario=self.admin, nome="Minha pessoa LUZ")
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("home")), "Selecione uma instituição")
        self.assertEqual(self.client.get(reverse("module_list", args=["pessoas"])).status_code, 403)
        select = reverse("selecionar_instituicao")
        self.assertEqual(self.client.post(select, {"instituicao": self.ceal.pk}).status_code, 302)
        self.assertEqual(self.client.get(reverse("module_list", args=["pessoas"])).status_code, 200)
        self.assertEqual(self.client.post(select, {"instituicao": self.luz.pk}).status_code, 302)
        self.assertEqual(self.client.get(reverse("module_list", args=["pessoas"])).status_code, 403)
        acesso.ativo = False
        acesso.save()
        self.assertIsNone(self.client.get(reverse("home")).context["instituicao_atual"])
        self.assertEqual(self.client.post(select, {"instituicao": self.luz.pk}).status_code, 403)

    def test_auditoria_e_ciclo_de_vida(self):
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["pessoas"])
        self.assertEqual(self.client.post(url, {"nome": "Outra casa", "ativo": "on",
            "instituicao_contexto": self.luz.pk}).status_code, 403)
        self.assertEqual(self.client.post(url, {"nome": "Auditada", "ativo": "on"}).status_code, 302)
        obj = Pessoa.objects.get(nome="Auditada")
        self.assertEqual(obj.instituicao, self.ceal)
        self.assertEqual(obj.criado_por, self.admin)
        self.assertIsNotNone(obj.data_ativacao)
        edit = reverse("module_edit", args=["pessoas", obj.pk])
        self.assertEqual(self.client.post(edit, {"nome": "Auditada"}).status_code, 302)
        obj.refresh_from_db()
        self.assertFalse(obj.ativo)
        self.assertIsNotNone(obj.data_inativacao)
        self.assertEqual(self.client.post(edit, {"nome": "Auditada", "ativo": "on"}).status_code, 302)
        self.assertEqual(set(EventoCadastro.objects.filter(instituicao=self.ceal, modelo="pessoa",
            registro_id=obj.pk).values_list("evento", flat=True)), {"criacao", "inativacao", "ativacao"})

    def test_trabalhador_requer_socio_ativo_mensal_ou_isento(self):
        s = Socio.objects.create(instituicao=self.ceal, pessoa=self.outra, matricula="ESP", ingresso=date(2026, 1, 1),
                                 modalidade_contribuicao="ESPONTANEA")
        with self.assertRaises(ValidationError):
            Trabalhador.objects.create(instituicao=self.ceal, socio=s, ingresso=s.ingresso)
        s.modalidade_contribuicao = "ISENTO"
        s.ativo = False
        s.save()
        with self.assertRaises(ValidationError):
            Trabalhador.objects.create(instituicao=self.ceal, socio=s, ingresso=s.ingresso)
        s.ativo = True
        s.save()
        w = Trabalhador.objects.create(instituicao=self.ceal, socio=s, ingresso=s.ingresso)
        self.assertTrue(w.ativo)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Trabalhador.objects.create(instituicao=self.ceal, socio=s, ingresso=s.ingresso)

    def test_inativar_socio_ou_mudar_modalidade_com_trabalhador_ativo(self):
        self.socio.ativo = False
        with self.assertRaises(ValidationError):
            self.socio.save()
        self.socio.ativo = True
        self.socio.modalidade_contribuicao = "ESPONTANEA"
        with self.assertRaises(ValidationError):
            self.socio.save()

    def test_desligamento_e_reativacao_preservam_socio_e_historico(self):
        w = self.trabalhador
        self.client.force_login(self.admin)
        edit = reverse("module_edit", args=["trabalhadores", w.pk])
        data = {"socio": w.socio_id, "ingresso": "2026-01-01"}
        self.assertContains(self.client.post(edit, data), "Substitua ou retire")
        for g in (self.grupo, self.grupo2):
            g.ativo = False
            g.responsavel = None
            g.save()
        self.assertContains(self.client.post(edit, data), "Encerre as participações")
        p = Participacao.objects.get(pessoa=self.pessoa, funcao="operador")
        p.saida = date(2026, 12, 18)
        p.save()
        self.assertEqual(self.client.post(edit, data).status_code, 302)
        w.refresh_from_db()
        self.assertFalse(w.ativo)
        self.assertIsNotNone(w.data_inativacao)
        self.socio.refresh_from_db()
        self.assertTrue(self.socio.ativo)
        self.assertEqual(self.client.post(edit, {**data, "ativo": "on"}).status_code, 302)
        w.refresh_from_db()
        self.assertTrue(w.ativo)
        self.assertIsNotNone(w.data_inativacao)
        self.assertEqual(set(EventoCadastro.objects.filter(modelo="trabalhador", registro_id=w.pk).values_list("evento", flat=True)),
                         {"inativacao", "ativacao"})
        self.assertEqual(self.client.post(reverse("module_delete", args=["trabalhadores", w.pk])).status_code, 403)

    def test_dirigente_um_por_grupo_e_pode_responder_varios(self):
        self.assertEqual(self.trabalhador.grupos_responsavel.count(), 2)
        with self.assertRaises(ValidationError):
            Grupo.objects.create(instituicao=self.ceal, atividade=self.atividade, nome="Sem responsável", dia_semana=1)
        g = Grupo.objects.create(instituicao=self.ceal, atividade=self.atividade, nome="Inativo", dia_semana=1, ativo=False)
        g.ativo = True
        with self.assertRaises(ValidationError):
            g.save()
        g.responsavel = self.trabalhador
        g.save()
        self.assertEqual(g.responsavel_id, self.trabalhador.pk)

    def test_trabalhador_e_dirigente_nao_cruzam_instituicoes(self):
        outra = Pessoa.objects.create(instituicao=self.luz, nome="Pessoa LUZ")
        s = Socio.objects.create(instituicao=self.luz, pessoa=outra, matricula="T1", ingresso=date(2026, 1, 1),
                                 modalidade_contribuicao="ISENTO")
        w = Trabalhador.objects.create(instituicao=self.luz, socio=s, ingresso=s.ingresso)
        with self.assertRaises(ValidationError):
            Trabalhador.objects.create(instituicao=self.ceal, socio=s, ingresso=s.ingresso)
        with self.assertRaises(ValidationError):
            Grupo.objects.create(instituicao=self.ceal, atividade=self.atividade, nome="Inválido", dia_semana=1, responsavel=w)
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(reverse("module_list", args=["trabalhadores"])), "Pessoa LUZ")
        self.assertEqual(self.client.get(reverse("module_detail", args=["trabalhadores", w.pk])).status_code, 404)
        r = self.client.post(reverse("module_add", args=["grupos"]), {"atividade": self.atividade.pk,
            "nome":"Inválido", "dia_semana":1, "modalidade":"presencial", "ativo":"on", "responsavel":w.pk})
        self.assertIn("responsavel", r.context["form"].errors)

    def test_participacao_estudante_e_atendido_sem_vinculo(self):
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["participacoes"])
        data = {"pessoa":self.outra.pk, "grupo":self.grupo2.pk, "funcao":"estudante", "entrada":"2026-01-01"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, {**data, "funcao":"atendido"}).status_code, 302)
        self.assertContains(self.client.post(url, {**data, "funcao":"dirigente", "tipo":"trabalhador"}), "Cadastre um trabalhador ativo")
        self.assertContains(self.client.post(url, data), "Esta pessoa já possui uma participação aberta")
        self.assertEqual(self.outra.participacoes.filter(grupo=self.grupo2).count(), 2)
        response = self.client.get(url)
        self.assertNotIn("tipo", response.context["form"].fields)
        self.assertNotIn("tipo_legado", response.context["form"].fields)
        
    def test_registro_legado_sem_socio_pode_ser_encerrado(self):
        p = Participacao(instituicao=self.ceal, pessoa=self.outra, grupo=self.grupo2,
                         funcao="operador", entrada=date(2026, 1, 1))
        Participacao.objects.bulk_create([p])  # simula registro preexistente da v0.3
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("module_list", args=["participacoes"])), "Regularizar vínculo")
        p.saida = date(2026, 12, 18)
        p.save()
        self.assertFalse(p.pendente_regularizacao)

    def test_perfis_trabalhador(self):
        self.client.force_login(self.tesouraria)
        self.assertEqual(self.client.get(reverse("module_add", args=["trabalhadores"])).status_code, 200)
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(reverse("module_list", args=["trabalhadores"])).status_code, 200)
        self.assertEqual(self.client.get(reverse("module_add", args=["trabalhadores"])).status_code, 403)
        self.client.force_login(self.comum)
        self.assertEqual(self.client.get(reverse("module_list", args=["trabalhadores"])).status_code, 403)

    def test_pessoa_com_socio_ativo_nao_pode_ser_inativada(self):
        self.client.force_login(self.admin)
        url = reverse("module_edit", args=["pessoas", self.pessoa.pk])
        response = self.client.post(url, {"nome": self.pessoa.nome})
        self.assertContains(response, "Inative primeiro o vínculo de sócio.")
        self.pessoa.refresh_from_db()
        self.assertTrue(self.pessoa.ativo)
        self.pessoa.ativo = False
        with self.assertRaises(ValidationError):
            self.pessoa.save()

    def test_pessoa_com_participacao_aberta_nao_pode_ser_inativada(self):
        self.client.force_login(self.admin)
        url = reverse("module_edit", args=["pessoas", self.outra.pk])
        self.assertContains(self.client.post(url, {"nome": self.outra.nome}), "Encerre primeiro as participações")
        p = self.outra.participacoes.get()
        p.saida = date(2026, 12, 18)
        p.save()
        self.assertEqual(self.client.post(url, {"nome": self.outra.nome}).status_code, 302)
        self.outra.refresh_from_db()
        self.assertFalse(self.outra.ativo)
        self.assertTrue(self.outra.participacoes.filter(pk=p.pk).exists())

    def test_pessoa_inativa_nao_recebe_novo_vinculo_ativo(self):
        p = Pessoa.objects.create(instituicao=self.ceal, nome="Inativa", ativo=False)
        self.client.force_login(self.admin)
        r = self.client.post(reverse("module_add", args=["socios"]), {"pessoa":p.pk, "matricula":"INATIVA",
            "ingresso":"2026-01-01", "modalidade_contribuicao":"MENSAL", "ativo":"on"})
        self.assertContains(r, "Reative o cadastro da pessoa")
        self.assertFalse(Socio.objects.filter(pessoa=p).exists())
        for funcao in ["atendido", "estudante", "operador"]:
            r = self.client.post(reverse("module_add", args=["participacoes"]), {"pessoa":p.pk,
                "grupo":self.grupo.pk, "funcao":funcao, "entrada":"2026-01-01"})
            self.assertContains(r, "Reative o cadastro da pessoa")
        self.assertFalse(p.participacoes.exists())

    def test_legado_pessoa_inativa_com_vinculo_pode_ser_reativado(self):
        Pessoa.objects.filter(pk=self.pessoa.pk).update(ativo=False)  # simula erro da versão anterior
        self.trabalhador.refresh_from_db()
        with self.assertRaises(ValidationError):
            self.trabalhador.save()
        self.grupo.refresh_from_db()
        with self.assertRaises(ValidationError):
            self.grupo.save()
        self.pessoa.refresh_from_db()
        self.pessoa.ativo = True
        self.pessoa.save()
        self.grupo.save()
        self.trabalhador.save()

    def test_modulos_piloto_preservam_funcionalidades_e_futuros_fechados(self):
        for i in (self.ceal,self.luz):
            self.assertEqual(modulos_habilitados(i), {"pessoas","associados","grupos","participacoes","financeiro"})
        self.assertEqual(self.ceal.plano.codigo, "piloto")
        novo = Instituicao.objects.create(codigo="teste-novo",nome="Nova casa")
        self.assertEqual(modulos_habilitados(novo), {"pessoas"})
        futuro = Modulo.objects.get(codigo="biblioteca")
        InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=futuro, habilitado=True)
        self.assertNotIn("biblioteca", modulos_habilitados(self.ceal))

    def test_modulo_desligado_bloqueia_urls_e_preserva_dados(self):
        modulo = Modulo.objects.get(codigo="participacoes")
        flag = InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=modulo, habilitado=False)
        self.client.force_login(self.admin)
        url = reverse("module_list", args=["participacoes"])
        self.assertNotContains(self.client.get(reverse("home")), url)
        self.assertEqual(self.client.get(url, {"q":"Pessoa"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("module_add", args=["participacoes"])).status_code, 403)
        for action in ("module_detail","module_edit","module_delete"):
            self.assertEqual(self.client.get(reverse(action, args=["participacoes", self.part.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("module_delete", args=["participacoes",self.part.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("module_add", args=["participacoes"]), {"pessoa":self.pessoa.pk}).status_code, 403)
        group = self.client.get(reverse("module_detail", args=["grupos",self.grupo.pk]))
        self.assertNotContains(group, "Participações abertas neste grupo")
        self.assertTrue(Participacao.objects.filter(pk=self.part.pk).exists())
        flag.habilitado=True
        flag.save()
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.client.get(reverse("module_detail", args=["grupos",self.grupo.pk])), "Participações abertas neste grupo")

    def test_modulo_desligado_oculta_participacoes_pessoais(self):
        self.client.force_login(self.comum)
        self.assertContains(self.client.get(reverse("home")), "PSE-Teste")
        InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=Modulo.objects.get(codigo="participacoes"), habilitado=False)
        r = self.client.get(reverse("home"))
        self.assertNotContains(r, "Minhas participações")
        self.assertNotContains(r, "PSE-Teste")
        self.assertEqual(list(r.context["pessoais"]), [])

    def test_dependencias_transitivas_e_modulo_essencial(self):
        flag=InstituicaoModulo.objects.create(instituicao=self.ceal,modulo=Modulo.objects.get(codigo="associados"),habilitado=False)
        self.assertEqual(modulos_habilitados(self.ceal), {"pessoas"})
        self.client.force_login(self.admin)
        for slug in ("socios","trabalhadores","atividades","grupos","participacoes"):
            self.assertEqual(self.client.get(reverse("module_list",args=[slug])).status_code,403)
        self.assertEqual(self.client.get(reverse("module_list",args=["pessoas"])).status_code,200)
        with self.assertRaises(ValidationError):
            InstituicaoModulo.objects.create(instituicao=self.ceal,modulo=Modulo.objects.get(codigo="pessoas"),habilitado=False)
        flag.delete()
        self.assertEqual(modulos_habilitados(self.ceal), {"pessoas","associados","grupos","participacoes","financeiro"})

    def test_perfil_e_modulo_sao_controles_independentes(self):
        self.client.force_login(self.comum)
        self.assertEqual(self.client.get(reverse("module_list",args=["participacoes"])).status_code,403)
        self.client.force_login(self.admin)
        for name in ("admin:gestao_instituicaomodulo_changelist","admin:gestao_plano_changelist","admin:gestao_modulo_changelist"):
            self.assertEqual(self.client.get(reverse(name)).status_code,302)
        root=get_user_model().objects.create_superuser("tecnico")
        self.client.force_login(root)
        self.client.post(reverse("selecionar_instituicao"),{"instituicao":self.ceal.pk})
        InstituicaoModulo.objects.create(instituicao=self.ceal,modulo=Modulo.objects.get(codigo="participacoes"),habilitado=False)
        self.assertEqual(self.client.get(reverse("module_list",args=["participacoes"])).status_code,403)
        self.assertEqual(self.client.get(reverse("admin:gestao_instituicaomodulo_changelist")).status_code,200)
        self.assertEqual(self.client.get(reverse("admin:gestao_plano_changelist")).status_code,200)

    def test_plano_e_override_independente_por_instituicao(self):
        plano=Plano.objects.create(codigo="restrito",nome="Restrito")
        self.ceal.plano=plano
        self.ceal.save()
        self.assertEqual(modulos_habilitados(self.ceal),{"pessoas"})
        associados=Modulo.objects.get(codigo="associados")
        PlanoModulo.objects.create(plano=plano,modulo=associados)
        self.assertEqual(modulos_habilitados(self.ceal),{"pessoas","associados"})
        InstituicaoModulo.objects.create(instituicao=self.ceal,modulo=Modulo.objects.get(codigo="grupos"),habilitado=True)
        self.assertEqual(modulos_habilitados(self.ceal),{"pessoas","associados","grupos"})
        self.assertEqual(modulos_habilitados(self.luz),{"pessoas","associados","grupos","participacoes","financeiro"})
        AcessoInstitucional.objects.create(usuario=self.admin,instituicao=self.luz,perfil="ADMIN")
        self.client.force_login(self.admin)
        select=reverse("selecionar_instituicao")
        url=reverse("module_list",args=["participacoes"])
        self.client.post(select,{"instituicao":self.ceal.pk})
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.post(select,{"instituicao":self.luz.pk})
        self.assertEqual(self.client.get(url).status_code,200)
        self.assertNotContains(self.client.get(url),"Pessoa de teste")

    def test_matricula_sequencia_por_mes_e_instituicao(self):
        from .matriculas import sugerir_matricula
        ingresso = date(2026, 12, 18)
        self.assertEqual(sugerir_matricula(self.ceal.pk, ingresso), "202612-0001")
        a = Socio.objects.create(instituicao=self.ceal, pessoa=self.outra, ingresso=ingresso,
                                matricula="202612-0007", ativo=False)
        pessoa = Pessoa.objects.create(instituicao=self.ceal, nome="Nova pessoa")
        b = Socio.objects.create(instituicao=self.ceal, pessoa=pessoa, ingresso=ingresso)
        self.assertEqual(b.matricula, "202612-0008")
        self.assertEqual(sugerir_matricula(self.ceal.pk, date(2027, 1, 1)), "202701-0001")
        self.assertEqual(sugerir_matricula(self.luz.pk, ingresso), "202612-0001")
        self.assertFalse(a.ativo)

    def test_matricula_formulario_gera_e_rejeita_duplicidade(self):
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["socios"])
        dados = {"pessoa": self.outra.pk, "ingresso": "2026-12-18",
                 "matricula": "T1", "ativo": "on", "modalidade_contribuicao": "MENSAL"}
        r = self.client.post(url, dados)
        self.assertContains(r, "Esta matrícula já está cadastrada")
        self.assertFalse(Socio.objects.filter(pessoa=self.outra).exists())
        dados["matricula"] = ""
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        self.assertEqual(Socio.objects.get(pessoa=self.outra).matricula, "202612-0001")

    def test_matricula_edicao_forjada_e_reativacao(self):
        self.client.force_login(self.admin)
        a = Socio.objects.create(instituicao=self.ceal, pessoa=self.outra,
                                 ingresso=date(2026, 12, 18), matricula="MANUAL")
        url = reverse("module_edit", args=["socios", a.pk])
        r = self.client.get(url)
        self.assertTrue(r.context["form"].fields["matricula"].disabled)
        self.assertTrue(r.context["form"].fields["pessoa"].disabled)
        dados = {"ingresso": "2026-11-01", "modalidade_contribuicao": "MENSAL"}
        self.assertContains(self.client.post(url, {**dados, "matricula": "NOVA"}), "imutável")
        self.assertContains(self.client.post(url, {**dados, "pessoa": str(self.pessoa.pk)}), "imutável")
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        a.refresh_from_db()
        self.assertFalse(a.ativo)
        self.assertEqual(a.matricula, "MANUAL")
        self.assertEqual(a.ingresso, date(2026, 11, 1))
        self.assertEqual(self.client.post(url, {**dados, "ativo": "on"}).status_code, 302)
        a.refresh_from_db()
        self.assertTrue(a.ativo)
        self.assertEqual(a.matricula, "MANUAL")
        self.assertEqual(self.client.post(reverse("module_delete", args=["socios", a.pk])).status_code, 403)

    def test_matricula_protegida_no_orm_e_banco(self):
        a = Socio.objects.create(instituicao=self.ceal, pessoa=self.outra,
                                 ingresso=date(2026, 12, 18), matricula="FIXA")
        a.matricula = "ALTERADA"
        with self.assertRaises(ValidationError):
            a.save()
        with self.assertRaises(ValidationError):
            a.delete()
        for campo in ({"matricula": "ALTERADA"}, {"pessoa_id": self.pessoa.pk}, {"instituicao_id": self.luz.pk}):
            with self.assertRaises(IntegrityError), transaction.atomic():
                Socio.objects.filter(pk=a.pk).update(**campo)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Socio.objects.filter(pk=a.pk).delete()
        a.refresh_from_db()
        self.assertEqual(a.matricula, "FIXA")

    def test_sugestao_respeita_acesso_instituicao_e_modulo(self):
        url = reverse("matricula_sugerida")
        dados = {"instituicao": self.ceal.pk, "ingresso": "2026-12-18"}
        self.assertEqual(self.client.get(url, dados).status_code, 302)
        self.client.force_login(self.comum)
        self.assertEqual(self.client.get(url, dados).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url, dados).json()["matricula"], "202612-0001")
        self.assertEqual(self.client.get(url, {**dados, "instituicao": self.luz.pk}).status_code, 403)
        self.assertEqual(self.client.get(url, {**dados, "ingresso": "invalida"}).status_code, 400)
        InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=Modulo.objects.get(codigo="associados"), habilitado=False)
        self.assertEqual(self.client.get(url, dados).status_code, 403)

    def test_ajuda_autenticada_busca_e_contexto(self):
        url = reverse("help_index")
        topic = reverse("help_topic", args=["socios"])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.comum)
        self.assertContains(self.client.get(url, {"q": "matrícula"}), topic)
        self.assertContains(self.client.get(topic), "AAAAMM-NNNN")
        self.assertEqual(self.client.get(reverse("help_topic", args=["nao-existe"])).status_code, 404)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("module_add", args=["socios"])), topic)

    def test_markdown_nao_executa_html_bruto(self):
        from .help import render_markdown
        result = render_markdown("<script>alert(1)</script>\n\n[link](javascript:alert(1))")
        self.assertNotIn("<script>", result)
        self.assertNotIn('href="javascript:', result)
        self.assertIn("&lt;script&gt;", result)

    def test_desligamento_preserva_participacao_como_atendido(self):
        for g in (self.grupo, self.grupo2):
            g.ativo = False
            g.responsavel = None
            g.save()
        p = self.pessoa.participacoes.get(funcao="operador")
        p.saida = date(2026, 12, 18)
        p.save()
        self.trabalhador.ativo = False
        self.trabalhador.save()
        self.part.refresh_from_db()
        self.assertIsNone(self.part.saida)
        self.assertFalse(self.part.pendente_regularizacao)
        self.part.full_clean()
        self.assertTrue(self.pessoa.socio.ativo)

    def test_participacao_duplicada_mensagem_e_reingresso(self):
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["participacoes"])
        dados = {"pessoa":self.pessoa.pk, "grupo":self.grupo.pk,
                 "funcao":"atendido", "entrada":"2026-12-18"}
        self.assertContains(self.client.post(url, dados), "Esta pessoa já possui uma participação aberta")
        self.assertNotContains(self.client.post(url, dados), "participacao_aberta_unica")
        self.part.saida = date(2026, 12, 17)
        self.part.save()
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        self.assertEqual(self.pessoa.participacoes.filter(grupo=self.grupo, funcao="atendido").count(), 2)
        self.assertEqual(self.pessoa.participacoes.filter(grupo=self.grupo, funcao="atendido", saida__isnull=True).count(), 1)

    def test_participacao_sem_tipo_na_interface(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("module_list", args=["participacoes"]))
        self.assertNotContains(response, 'name="tipo"')
        self.assertNotContains(response, "<th scope=\"col\">Tipo</th>")
        self.assertNotContains(self.client.get(reverse("module_detail", args=["grupos", self.grupo.pk])), "<th>Tipo</th>")
        self.assertNotContains(self.client.get(reverse("module_detail", args=["participacoes", self.part.pk])), "<dt>Tipo</dt>")

    def test_autocomplete_paginacao_200_nomes_sem_acentos(self):
        Pessoa.objects.bulk_create([Pessoa(instituicao=self.ceal, nome=f"Áless Pessoa {i:03d}") for i in range(200)])
        Pessoa.objects.create(instituicao=self.luz, nome="Áless Pessoa Confidencial")
        self.client.force_login(self.admin)
        url = reverse("autocomplete_lookup", args=["participacoes", "pessoa"])
        params = {"instituicao": self.ceal.pk, "q": "ALE"}
        all_ids = []
        for page in range(1, 11):
            result = self.client.get(url, {**params, "page": page})
            self.assertEqual(result.status_code, 200)
            data = result.json()
            self.assertEqual(len(data["results"]), 20)
            self.assertEqual(data["more"], page < 10)
            self.assertNotIn("Confidencial", result.content.decode())
            all_ids.extend(row["id"] for row in data["results"])
            self.assertIn("no-store", result.headers["Cache-Control"])
        self.assertEqual(len(set(all_ids)), 200)
        self.assertEqual(self.client.get(url, {**params, "page": 11}).json()["results"], [])
        self.assertEqual(self.client.get(url, {**params, "q": "al"}).json()["results"], [])
        self.assertEqual(self.client.get(url, {**params, "page": -1}).status_code, 400)
        self.assertEqual(self.client.get(url, {**params, "q": "a" * 121}).status_code, 400)

    def test_autocomplete_autorizacao_e_contexto(self):
        url = reverse("autocomplete_lookup", args=["participacoes", "pessoa"])
        params = {"instituicao": self.ceal.pk, "q": "Pessoa"}
        self.assertEqual(self.client.get(url, params).status_code, 302)
        self.client.force_login(self.comum)
        self.assertEqual(self.client.get(url, params).status_code, 403)
        self.client.force_login(self.tesouraria)
        self.assertEqual(self.client.get(url, params).status_code, 403)
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(url, params).status_code, 200)
        self.assertEqual(self.client.get(url, {**params, "instituicao": self.luz.pk}).status_code, 403)
        self.assertEqual(self.client.get(url, {**params, "registro": 999999}).status_code, 404)
        self.assertEqual(self.client.get(url, {**params, "modo": "filtro"}).status_code, 403)
        bad = reverse("autocomplete_lookup", args=["participacoes", "instituicao"])
        self.assertEqual(self.client.get(bad, params).status_code, 404)
        self.assertEqual(self.client.post(url, params).status_code, 405)
        InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=Modulo.objects.get(codigo="participacoes"), habilitado=False)
        self.assertEqual(self.client.get(url, params).status_code, 403)

    def test_autocomplete_matricula_e_elegibilidade(self):
        pessoa = Pessoa.objects.create(instituicao=self.ceal, nome="Pessoa sem trabalho")
        Socio.objects.create(instituicao=self.ceal, pessoa=pessoa, matricula="MATRICULA-TESTE",
                            ingresso=date(2026, 1, 1), modalidade_contribuicao="ESPONTANEA")
        params = {"instituicao": self.ceal.pk}
        url = reverse("autocomplete_lookup", args=["participacoes", "pessoa"])
        self.client.force_login(self.admin)
        data = self.client.get(url, {**params, "q":"matricula-teste"}).json()
        self.assertEqual([p["id"] for p in data["results"]], [pessoa.pk])
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(url, {**params, "q":"matricula-teste"}).json()["results"], [])
        self.client.force_login(self.admin)
        socios = reverse("autocomplete_lookup", args=["trabalhadores", "socio"])
        self.assertEqual(self.client.get(socios, {**params, "q":"sem trabalho"}).json()["results"], [])
        resp = reverse("autocomplete_lookup", args=["grupos", "responsavel"])
        self.assertEqual(self.client.get(resp, {**params, "q":"Pessoa"}).json()["results"][0]["id"], self.trabalhador.pk)
        self.trabalhador.ativo = False
        Trabalhador.objects.filter(pk=self.trabalhador.pk).update(ativo=False)
        self.assertEqual(self.client.get(resp, {**params, "q":"Pessoa"}).json()["results"], [])

    def test_autocomplete_form_nao_carrega_todas_opcoes_e_preserva_selecao(self):
        Pessoa.objects.bulk_create([Pessoa(instituicao=self.ceal, nome=f"Pessoa volumosa {i:03d}") for i in range(200)])
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["participacoes"])
        response = self.client.get(url)
        self.assertContains(response, "data-lookup")
        self.assertNotContains(response, "Pessoa volumosa")
        self.assertNotContains(response, self.outra.nome)
        edit = self.client.get(reverse("module_edit", args=["participacoes", self.part.pk]))
        self.assertContains(edit, self.pessoa.nome)
        self.assertNotContains(edit, "Pessoa volumosa")
        invalid = self.client.post(url, {"pessoa":self.outra.pk, "grupo":self.grupo.pk, "funcao":"operador", "entrada":"2026-01-01"})
        self.assertContains(invalid, "Cadastre um trabalhador ativo")
        self.assertContains(invalid, self.outra.nome)
        self.assertNotContains(invalid, "Pessoa volumosa")
        self.assertEqual(self.client.post(url, {"pessoa":self.outra.pk, "grupo":self.grupo2.pk, "funcao":"atendido", "entrada":"2026-01-01"}).status_code, 302)

    def test_autocomplete_filtro_grupo_e_usuario_protegido(self):
        self.client.force_login(self.coord)
        url = reverse("autocomplete_lookup", args=["participacoes", "grupo"])
        params = {"instituicao":self.ceal.pk, "q":"Outro", "modo":"filtro"}
        self.assertEqual(self.client.get(url, params).json()["results"][0]["id"], self.grupo2.pk)
        r = self.client.get(reverse("module_list", args=["participacoes"]), {"grupo":self.grupo2.pk})
        self.assertContains(r, self.grupo2.nome)
        self.assertNotContains(r, self.grupo.nome)
        self.client.force_login(self.admin)
        users = reverse("autocomplete_lookup", args=["pessoas", "usuario"])
        self.assertEqual(self.client.get(users, {"instituicao": self.ceal.pk, "q":"comum"}).status_code, 403)

    def test_autocomplete_estilo_versionado_e_resultado_estruturado(self):
        from django.contrib.staticfiles import finders
        self.client.force_login(self.admin)
        page = self.client.get(reverse("module_add", args=["participacoes"]))
        self.assertContains(page, "autocomplete.css?v=044-2")
        self.assertContains(page, "autocomplete.js?v=044-2")
        self.assertTrue(finders.find("gestao/autocomplete.css"))
        url = reverse("autocomplete_lookup", args=["participacoes", "pessoa"])
        params = {"instituicao": self.ceal.pk, "q": "Pessoa"}
        row = next(r for r in self.client.get(url, params).json()["results"] if r["id"] == self.pessoa.pk)
        self.assertEqual(row["title"], self.pessoa.nome)
        self.assertIn("Matrícula: T1", row["detail"])
        self.client.force_login(self.coord)
        row = next(r for r in self.client.get(url, params).json()["results"] if r["id"] == self.pessoa.pk)
        self.assertNotIn("Matrícula", row["detail"])
        self.assertNotIn("T1", row["label"])

    def test_grupo_atividade_combo_tradicional_com_isolamento(self):
        atividade_luz = Atividade.objects.create(instituicao=self.luz, codigo="LZ", nome="Atividade exclusiva LUZ")
        self.client.force_login(self.admin)
        url = reverse("module_add", args=["grupos"])
        response = self.client.get(url)
        campo = response.context["form"].fields["atividade"]
        self.assertNotIn("data-lookup", campo.widget.attrs)
        self.assertContains(response, self.atividade.nome)
        self.assertNotContains(response, atividade_luz.nome)
        self.assertIn("data-lookup", response.context["form"].fields["responsavel"].widget.attrs)
        endpoint = reverse("autocomplete_lookup", args=["grupos", "atividade"])
        self.assertEqual(self.client.get(endpoint, {"instituicao":self.ceal.pk, "q":"PSE"}).status_code, 404)
        dados = {"atividade":atividade_luz.pk, "nome":"Grupo fictício", "dia_semana":1,
                 "modalidade":"presencial", "responsavel":self.trabalhador.pk, "ativo":"on"}
        self.assertIn("atividade", self.client.post(url, dados).context["form"].errors)
        self.assertFalse(Grupo.objects.filter(nome="Grupo fictício").exists())
        self.assertEqual(self.client.post(url, {**dados, "atividade":self.atividade.pk}).status_code, 302)
        self.assertEqual(Grupo.objects.get(nome="Grupo fictício").atividade_id, self.atividade.pk)


class IdentidadeIvenaTests(TestCase):
    def test_login_exibe_marca_e_formulario(self):
        from django.contrib.staticfiles import finders

        response = self.client.get(reverse("login"))
        self.assertContains(response, "Entrar | IVENA")
        self.assertContains(response, "Gestão de instituições e comunidades")
        self.assertContains(response, "gestao/ivena-logo.png")
        self.assertContains(response, "gestao/ivena-favicon.ico")
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertIsNotNone(finders.find("gestao/ivena-logo.png"))
        self.assertIsNotNone(finders.find("gestao/ivena-mark.png"))
        self.assertIsNotNone(finders.find("gestao/ivena-favicon.ico"))

    def test_marca_nao_substitui_instituicoes(self):
        user = get_user_model().objects.create_superuser("marca-teste")
        self.client.force_login(user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "IVENA")
        self.assertContains(response, "POC v0.5.0")
        self.assertContains(response, "<small>by Aless</small>", html=True)
        self.assertContains(response, "gestao/ivena-mark.png")
        for codigo in ("ceal", "luz"):
            instituicao = Instituicao.objects.get(codigo=codigo)
            self.assertContains(response, instituicao.nome)
        self.assertContains(self.client.get(reverse("admin:index")), "IVENA — Administração")
