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

from .models import Atividade, Grupo, Participacao, Pessoa, Socio


class POCTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.admin = User.objects.create_user("admin-poc", is_staff=True)
        cls.admin.groups.add(Group.objects.get(name="ADMIN"))
        cls.secretaria = User.objects.create_user("secretaria", is_staff=True)
        cls.secretaria.groups.add(Group.objects.get(name="SECRETARIA"))
        cls.coord = User.objects.create_user("coord", is_staff=True)
        cls.coord.groups.add(Group.objects.get(name="COORDENADOR"))
        cls.tesouraria = User.objects.create_user("tesouraria", is_staff=True)
        cls.tesouraria.groups.add(Group.objects.get(name="TESOURARIA"))
        cls.comum = User.objects.create_user("comum")
        cls.comum.groups.add(Group.objects.get(name="USUARIO"))
        cls.pessoa = Pessoa.objects.create(nome="Pessoa de teste", usuario=cls.comum)
        cls.outra = Pessoa.objects.create(nome="Pessoa reservada")
        cls.atividade = Atividade.objects.create(codigo="PSE", nome="PSE")
        cls.grupo = Grupo.objects.create(atividade=cls.atividade, nome="PSE-Teste", dia_semana=0)
        cls.grupo2 = Grupo.objects.create(atividade=cls.atividade, nome="Outro Grupo", dia_semana=2)
        cls.socio = Socio.objects.create(pessoa=cls.pessoa, matricula="T1", ingresso=date(2026, 1, 1))
        cls.part = Participacao.objects.create(pessoa=cls.pessoa, grupo=cls.grupo, tipo="ide",
                                                funcao="atendido", entrada=date(2026, 1, 1))
        Participacao.objects.create(pessoa=cls.pessoa, grupo=cls.grupo2, tipo="trabalhador",
                                     funcao="operador", entrada=date(2026, 1, 1))
        Participacao.objects.create(pessoa=cls.outra, grupo=cls.grupo, tipo="ide",
                                     funcao="atendido", entrada=date(2026, 1, 1))

    def test_multiplos_papeis(self):
        self.assertEqual(self.pessoa.participacoes.count(), 2)
        self.assertEqual(self.pessoa.socio.matricula, "T1")

    def test_validacao_tipo_funcao(self):
        with self.assertRaises(ValidationError):
            Participacao(pessoa=self.pessoa, grupo=self.grupo, tipo="ide", funcao="operador",
                          entrada=date(2026, 1, 1)).full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Participacao.objects.create(pessoa=self.pessoa, grupo=self.grupo, tipo="ide",
                                         funcao="operador", entrada=date(2026, 1, 1))

    def test_duplicidade_aberta(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Participacao.objects.create(pessoa=self.pessoa, grupo=self.grupo, tipo="ide",
                                         funcao="atendido", entrada=date(2026, 2, 1))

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
        self.assertEqual(self.client.get(reverse("admin:gestao_pessoa_changelist")).status_code, 302)

    def test_admin_cadastra_e_nao_gerencia_contas(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admin:gestao_pessoa_add"), {
            "nome": "Nova Demo", "email": "demo@example.invalid", "ativo": "on", "usuario": self.comum.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(Pessoa.objects.get(nome="Nova Demo").usuario)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:auth_group_changelist")).status_code, 403)
        self.assertContains(self.client.get(reverse("home")), "Participações abertas")

    def test_secretaria_nao_exclui(self):
        self.client.force_login(self.secretaria)
        url = reverse("admin:gestao_grupo_delete", args=[self.grupo.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)

    def test_coordenador_nao_edita_pessoas_nem_grupos(self):
        self.client.force_login(self.coord)
        self.assertEqual(self.client.get(reverse("admin:gestao_participacao_add")).status_code, 200)
        self.assertEqual(self.client.post(reverse("admin:gestao_pessoa_change", args=[self.pessoa.pk]),
                                         {"nome": "Alteração"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin:gestao_grupo_add"), {"nome": "Novo"}).status_code, 403)

    def test_tesouraria_nao_acessa_participacoes(self):
        self.client.force_login(self.tesouraria)
        self.assertEqual(self.client.get(reverse("admin:gestao_socio_changelist")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:gestao_participacao_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:gestao_participacao_change", args=[self.part.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:gestao_pessoa_add")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("home")), "Participações abertas")

    @override_settings(DEBUG=True)
    def test_seed_idempotente(self):
        call_command("seed_demo", stdout=StringIO())
        counts = [m.objects.count() for m in (Pessoa, Socio, Atividade, Grupo, Participacao)]
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(counts, [m.objects.count() for m in (Pessoa, Socio, Atividade, Grupo, Participacao)])

    def test_crud_integrado_no_admin(self):
        self.client.force_login(self.admin)
        def add(model, data):
            result = self.client.post(reverse(f"admin:gestao_{model}_add"), data)
            if result.status_code != 302:
                self.fail(f"Cadastro de {model}: {result.status_code} — {result.context['adminform'].form.errors}")
        add("pessoa", {"nome": "Cadastro Completo", "ativo": "on"})
        p = Pessoa.objects.get(nome="Cadastro Completo")
        add("socio", {"pessoa": p.pk, "matricula": "C1", "ingresso": "16/12/2026", "ativo": "on"})
        add("atividade", {"codigo": "AUTOCON", "nome": "Autoconhecimento", "ativo": "on"})
        a = Atividade.objects.get(codigo="AUTOCON")
        add("grupo", {"atividade": a.pk, "nome": "AUTOCON-SABADO-9h30",
                      "dia_semana": 5, "horario": "09:30", "modalidade": "presencial", "ativo": "on"})
        g = Grupo.objects.get(nome="AUTOCON-SABADO-9h30")
        add("participacao", {"pessoa": p.pk, "grupo": g.pk, "tipo": "trabalhador",
                              "funcao": "operador", "entrada": "16/12/2026"})
        part = Participacao.objects.get(pessoa=p, grupo=g)
        url = reverse("admin:gestao_participacao_change", args=[part.pk])
        r = self.client.post(url, {"pessoa": p.pk, "grupo": g.pk, "tipo": "trabalhador",
                                   "funcao": "operador", "entrada": "16/12/2026", "saida": "17/12/2026"})
        self.assertEqual(r.status_code, 302)
        part.refresh_from_db()
        self.assertEqual(part.saida, date(2026, 12, 17))
        r = self.client.post(reverse("admin:gestao_participacao_delete", args=[part.pk]), {"post": "yes"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Participacao.objects.filter(pk=part.pk).exists())

    def test_data_saida_invalida(self):
        p = Participacao(pessoa=self.pessoa, grupo=self.grupo2, tipo="ide", funcao="atendido",
                         entrada=date(2026, 2, 1), saida=date(2026, 1, 1))
        with self.assertRaises(ValidationError):
            p.full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            p.save()

    def test_trabalhador_pode_ser_atendido_em_outro_grupo(self):
        reiki = Atividade.objects.create(codigo="REIKI", nome="Reiki")
        grupo = Grupo.objects.create(atividade=reiki, nome="REIKI-TESTE", dia_semana=3)
        self.client.force_login(self.admin)
        resposta = self.client.post(reverse("admin:gestao_participacao_add"), {
            "pessoa": self.pessoa.pk, "grupo": grupo.pk, "tipo": "trabalhador",
            "funcao": "atendido", "entrada": "16/12/2026",
        })
        self.assertEqual(resposta.status_code, 302)
        p = Participacao.objects.get(pessoa=self.pessoa, grupo=grupo, tipo="trabalhador")
        p.full_clean()
        self.assertEqual(p.funcao, "atendido")
        self.assertTrue(self.pessoa.participacoes.filter(tipo="trabalhador", funcao="operador").exists())

    def test_todas_funcoes_trabalhador_e_somente_atendido_ide(self):
        for funcao in Participacao.Funcao.values:
            with self.subTest(funcao=funcao):
                p = Participacao(pessoa=self.outra, grupo=self.grupo2, tipo="trabalhador",
                                 funcao=funcao, entrada=date(2026, 1, 1))
                p.full_clean()
                p.save()
                ide = Participacao(pessoa=self.outra, grupo=self.grupo2, tipo="ide",
                                    funcao=funcao, entrada=date(2026, 1, 1))
                if funcao == "atendido":
                    ide.full_clean()
                    ide.save()
                else:
                    with self.assertRaises(ValidationError):
                        ide.full_clean()
                    with self.assertRaises(IntegrityError), transaction.atomic():
                        ide.save()

    def test_admin_rejeita_ide_com_funcao_de_trabalho(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admin:gestao_participacao_add"), {
            "pessoa": self.pessoa.pk, "grupo": self.grupo2.pk, "tipo": "ide",
            "funcao": "dirigente", "entrada": "16/12/2026",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "IDE deve ter a função Atendido.")
        self.assertFalse(Participacao.objects.filter(pessoa=self.pessoa, grupo=self.grupo2, tipo="ide").exists())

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
                          "ativo": "on"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("module_add", args=["atividades"]),
                         {"codigo": "REIKI", "nome": "Reiki", "ativo": "on"}).status_code, 302)
        a = Atividade.objects.get(codigo="REIKI")
        self.assertEqual(self.client.post(reverse("module_add", args=["grupos"]),
                         {"atividade": a.pk, "nome": "REIKI-TESTE", "dia_semana": 1,
                          "horario": "21:00", "modalidade": "presencial", "ativo": "on"}).status_code, 302)
        g = Grupo.objects.get(nome="REIKI-TESTE")
        url = reverse("module_add", args=["participacoes"])
        data = {"pessoa": p.pk, "grupo": g.pk, "tipo": "trabalhador", "funcao": "atendido",
                "entrada": "2026-01-01"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        response = self.client.get(reverse("module_detail", args=["grupos", g.pk]))
        self.assertContains(response, "Visitante Fictício")
        self.assertContains(response, "Atendido")
        invalid = {**data, "tipo": "ide", "funcao": "dirigente"}
        self.assertContains(self.client.post(url, invalid), "IDE deve ter a função Atendido.")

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
        response = self.client.get(reverse("module_list", args=["participacoes"]), {"q": "Outro Grupo", "tipo": "trabalhador"})
        self.assertEqual(response.context["page_obj"].paginator.count, 1)
        self.assertContains(response, "Operador de TI")
        self.assertNotContains(response, "Pessoa reservada")
        Pessoa.objects.bulk_create([Pessoa(nome=f"Fictícia {i:02}") for i in range(25)])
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
