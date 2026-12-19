from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from . import financeiro as fin
from .models import (AcessoInstitucional, Instituicao, InstituicaoModulo, Modulo, Pessoa, Socio,
    Trabalhador, CompromissoContribuicao, Mensalidade, Pagamento, AlocacaoPagamento, Doacao)


class FinanceiroTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ceal = Instituicao.objects.get(codigo="ceal")
        cls.luz = Instituicao.objects.get(codigo="luz")
        cls.tes = get_user_model().objects.create_user("tesouraria-ficticia")
        cls.admin = get_user_model().objects.create_user("admin-ficticio")
        cls.secretaria = get_user_model().objects.create_user("secretaria-ficticia")
        cls.comum = get_user_model().objects.create_user("usuario-ficticio")
        cls.coord = get_user_model().objects.create_user("coordenador-ficticio")
        for user, perfil in ((cls.tes, "TESOURARIA"), (cls.admin, "ADMIN"), (cls.secretaria, "SECRETARIA"),
                             (cls.comum, "USUARIO"), (cls.coord, "COORDENADOR")):
            AcessoInstitucional.objects.create(usuario=user, instituicao=cls.ceal, perfil=perfil)
        cls.mensal = cls.criar_socio(cls.ceal, "Sócio mensal fictício", "001", "MENSAL")
        cls.isento = cls.criar_socio(cls.ceal, "Sócio isento fictício", "002", "ISENTO")
        cls.espontaneo = cls.criar_socio(cls.ceal, "Sócio eventual fictício", "003", "ESPONTANEA")
        cls.pendente = cls.criar_socio(cls.ceal, "Sócio sem valor fictício", "004", "MENSAL")
        cls.externo = cls.criar_socio(cls.luz, "Pessoa reservada da outra casa", "001", "MENSAL")
        Trabalhador.objects.create(instituicao=cls.ceal, socio=cls.isento, ingresso=date(2026, 1, 1))
        cls.jan = date(2026, 1, 1)
        cls.fev = date(2026, 2, 1)
        cls.mar = date(2026, 3, 1)
        cls.c1 = fin.registrar_compromisso(cls.ceal, cls.mensal.pk, cls.tes, cls.jan, Decimal("100"), 10)
        cls.c2 = fin.registrar_compromisso(cls.ceal, cls.isento.pk, cls.tes, cls.jan, Decimal("0"), 10)
        cls.c3 = fin.registrar_compromisso(cls.luz, cls.externo.pk, cls.tes, cls.jan, Decimal("75"), 15)

    @staticmethod
    def criar_socio(inst, nome, matricula, modalidade):
        p = Pessoa.objects.create(instituicao=inst, nome=nome)
        return Socio.objects.create(instituicao=inst, pessoa=p, matricula=matricula,
            ingresso=date(2026, 1, 1), modalidade_contribuicao=modalidade)

    def setUp(self):
        self.client.force_login(self.tes)

    def postar(self, nome, dados, *args):
        return self.client.post(reverse(nome, args=args), {"instituicao_contexto": self.ceal.pk, **dados})

    def gerar(self, mes=None):
        return fin.gerar_mensalidades(self.ceal, mes or self.jan, self.tes)

    def test_geracao_idempotente_isento_espontaneo_pendente(self):
        self.assertEqual(self.gerar(), {"criadas": 2, "existentes": 0, "pendentes": 1, "espontaneos": 1})
        self.assertEqual(self.gerar()["existentes"], 2)
        self.assertEqual(Mensalidade.objects.count(), 2)
        m = Mensalidade.objects.get(socio=self.mensal)
        i = Mensalidade.objects.get(socio=self.isento)
        self.assertEqual((m.valor, m.situacao, m.vencimento), (Decimal("100"), "ABERTO", date(2026,1,10)))
        self.assertEqual((i.valor, i.situacao), (Decimal("0"), "ISENTO"))

    def test_vigencia_preserva_competencia_gerada(self):
        self.gerar()
        nova = fin.registrar_compromisso(self.ceal, self.mensal.pk, self.tes, self.fev, Decimal("120"), 15)
        self.gerar(self.fev)
        self.assertEqual(Mensalidade.objects.get(socio=self.mensal, competencia=self.jan).valor, Decimal("100"))
        m = Mensalidade.objects.get(socio=self.mensal, competencia=self.fev)
        self.assertEqual((m.valor, m.vencimento, m.compromisso), (Decimal("120"), date(2026,2,15), nova))
        with self.assertRaises(ValidationError):
            fin.registrar_compromisso(self.ceal, self.mensal.pk, self.tes, self.fev, Decimal("125"), 10)

    def test_compromisso_invalido_valor_ou_instituicao(self):
        with self.assertRaises(ValidationError):
            fin.registrar_compromisso(self.ceal, self.mensal.pk, self.tes, self.fev, Decimal("0"), 10)
        with self.assertRaises(ValidationError):
            CompromissoContribuicao.objects.create(instituicao=self.ceal, socio=self.externo,
                modalidade="MENSAL", vigencia=self.fev, valor=10, dia_vencimento=10)
        with self.assertRaises(ValidationError):
            fin.registrar_compromisso(self.ceal, self.isento.pk, self.tes, self.fev, Decimal("100"), 10)

    def test_modalidade_alterada_exige_nova_vigencia(self):
        self.gerar()
        self.mensal.modalidade_contribuicao = "ISENTO"
        self.mensal.save()
        self.gerar(self.fev)
        self.assertFalse(Mensalidade.objects.filter(socio=self.mensal, competencia=self.fev).exists())
        fin.registrar_compromisso(self.ceal, self.mensal.pk, self.tes, self.fev, Decimal("0"), 10)
        self.gerar(self.fev)
        self.assertEqual(Mensalidade.objects.get(socio=self.mensal, competencia=self.fev).situacao, "ISENTO")
        self.assertEqual(Mensalidade.objects.get(socio=self.mensal, competencia=self.jan).situacao, "ABERTO")

    def test_inativo_nao_gera_mas_pode_quitar_pendencia(self):
        self.gerar()
        self.mensal.ativo = False
        self.mensal.save()
        self.gerar(self.fev)
        self.assertFalse(Mensalidade.objects.filter(socio=self.mensal, competencia=self.fev).exists())
        m = Mensalidade.objects.get(socio=self.mensal, competencia=self.jan)
        p = fin.receber(self.ceal, self.mensal.pk, [m.pk], self.jan, "PIX", "", self.tes)
        self.assertEqual(p.valor, Decimal("100"))

    def test_quita_varias_e_nao_duplica(self):
        self.gerar()
        self.gerar(self.fev)
        ids = list(Mensalidade.objects.filter(socio=self.mensal).values_list("pk", flat=True))
        p = fin.receber(self.ceal, self.mensal.pk, ids, self.fev, "PIX", "Fictício", self.tes)
        self.assertEqual(p.valor, Decimal("200"))
        self.assertEqual(p.alocacoes.count(), 2)
        self.assertEqual(Mensalidade.objects.filter(socio=self.mensal, situacao="PAGO").count(), 2)
        with self.assertRaises(ValidationError):
            fin.receber(self.ceal, self.mensal.pk, ids, self.fev, "PIX", "", self.tes)
        self.assertEqual(Pagamento.objects.count(), 1)

    def test_falha_em_uma_alocacao_reverte_recebimento(self):
        self.gerar()
        self.gerar(self.fev)
        from unittest.mock import patch
        ids = list(Mensalidade.objects.filter(socio=self.mensal).values_list("pk", flat=True))
        original = AlocacaoPagamento.objects.create
        def falhar_na_segunda(*args, **kwargs):
            if AlocacaoPagamento.objects.exists():
                raise ValidationError("Falha simulada.")
            return original(*args, **kwargs)
        with patch("gestao.financeiro.AlocacaoPagamento.objects.create", side_effect=falhar_na_segunda):
            with self.assertRaises(ValidationError):
                fin.receber(self.ceal, self.mensal.pk, ids, self.fev, "PIX", "", self.tes)
        self.assertEqual(Pagamento.objects.count(), 0)
        self.assertEqual(AlocacaoPagamento.objects.count(), 0)
        self.assertEqual(Mensalidade.objects.filter(socio=self.mensal, situacao="ABERTO").count(), 2)

    def test_abono_e_isencao_distintos_de_pagamento(self):
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        with self.assertRaises(ValidationError):
            fin.abonar(self.ceal, m.pk, " ", self.tes)
        fin.abonar(self.ceal, m.pk, "Abono aprovado (fictício)", self.tes)
        m.refresh_from_db()
        self.assertEqual((m.situacao, m.valor, m.abono_motivo), ("ABONADO", Decimal("100"), "Abono aprovado (fictício)"))
        self.assertEqual(Pagamento.objects.count(), 0)
        with self.assertRaises(ValidationError):
            fin.receber(self.ceal, self.mensal.pk, [m.pk], self.jan, "PIX", "", self.tes)
        with self.assertRaises(ValidationError):
            fin.abonar(self.ceal, Mensalidade.objects.get(socio=self.isento).pk, "não", self.tes)

    def test_todas_rotas_privadas_para_perfis_sem_financeiro(self):
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        rotas = [("financeiro_dashboard", []), ("financeiro_socios", []), ("financeiro_socio", [self.mensal.pk]),
            ("financeiro_compromisso", [self.mensal.pk]), ("financeiro_pagamento", [self.mensal.pk]),
            ("financeiro_mensalidades", []), ("financeiro_gerar", []), ("financeiro_abono", [m.pk]),
            ("financeiro_recebimentos", []), ("financeiro_doacoes", []), ("financeiro_doacao", [])]
        for usuario in (self.secretaria, self.comum, self.coord):
            self.client.force_login(usuario)
            self.assertNotContains(self.client.get(reverse("home")), reverse("financeiro_dashboard"))
            for rota, args in rotas:
                with self.subTest(usuario=usuario.username, rota=rota):
                    self.assertEqual(self.client.get(reverse(rota, args=args)).status_code, 403)
                    self.assertEqual(self.postar(rota, {}, *args).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 302)

    def test_modulo_desabilitado_e_dependencia(self):
        self.gerar()
        flag = InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=Modulo.objects.get(codigo="financeiro"), habilitado=False)
        for user in (self.tes, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 403)
            self.assertEqual(self.postar("financeiro_gerar", {"competencia":"2026-02"}).status_code, 403)
        flag.delete()
        self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 200)
        InstituicaoModulo.objects.create(instituicao=self.ceal, modulo=Modulo.objects.get(codigo="associados"), habilitado=False)
        self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 403)
        self.assertEqual(Mensalidade.objects.count(), 2)

    def test_isolamento_em_listas_url_direta_e_post(self):
        self.gerar()
        fin.gerar_mensalidades(self.luz, self.jan, self.tes)
        externo = Mensalidade.objects.get(socio=self.externo)
        self.assertNotContains(self.client.get(reverse("financeiro_socios")), self.externo.pessoa.nome)
        self.assertNotContains(self.client.get(reverse("financeiro_mensalidades"), {"mes":"2026-01"}), self.externo.pessoa.nome)
        for rota in ["financeiro_socio", "financeiro_compromisso", "financeiro_pagamento"]:
            self.assertEqual(self.client.get(reverse(rota, args=[self.externo.pk])).status_code, 404)
            self.assertEqual(self.postar(rota, {}, self.externo.pk).status_code, 405 if rota == "financeiro_socio" else 404)
        self.assertEqual(self.postar("financeiro_abono", {"motivo":"Forjado"}, externo.pk).status_code, 404)
        r = self.postar("financeiro_pagamento", {"data":"2026-01-10","forma":"PIX",
            "mensalidades":[externo.pk]}, self.mensal.pk)
        self.assertEqual(r.status_code, 200)
        self.assertIn("mensalidades", r.context["form"].errors)
        self.assertEqual(Pagamento.objects.count(), 0)

    def test_instituicao_contexto_e_csrf_obrigatorios(self):
        self.assertEqual(self.client.post(reverse("financeiro_gerar"), {"competencia":"2026-01",
            "instituicao_contexto":self.luz.pk}).status_code, 403)
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.tes)
        self.assertEqual(c.post(reverse("financeiro_gerar"), {"instituicao_contexto":self.ceal.pk,
            "competencia":"2026-01"}).status_code, 403)
        self.assertEqual(Mensalidade.objects.count(), 0)

    def test_fluxo_portal_compromisso_pagamento_doacao(self):
        r = self.postar("financeiro_compromisso", {"vigencia":"2026-02","valor":"150,00",
            "dia_vencimento":10,"observacao":"Fictício"}, self.mensal.pk)
        self.assertEqual(r.status_code, 302, getattr(r,"context",None))
        r = self.postar("financeiro_gerar", {"competencia":"2026-02"})
        self.assertEqual(r.status_code, 302)
        m = Mensalidade.objects.get(socio=self.mensal)
        self.assertEqual(m.valor, Decimal("150"))
        self.assertContains(self.client.get(reverse("financeiro_pagamento", args=[self.mensal.pk])), "02/2026")
        r = self.postar("financeiro_pagamento", {"data":"2026-02-10","forma":"PIX","mensalidades":[m.pk],
            "valor":"1,00"}, self.mensal.pk)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Pagamento.objects.get().valor, Decimal("150"))
        r = self.postar("financeiro_doacao", {"data":"2026-02-10","forma":"PIX","valor":"30,00","doador":""})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Doacao.objects.get().valor, Decimal("30"))
        self.assertContains(self.client.get(reverse("financeiro_recebimentos"), {"mes":"2026-02"}), "02/2026")
        self.assertContains(self.client.get(reverse("financeiro_doacoes"), {"mes":"2026-02"}), "Não identificado")
        d = self.client.get(reverse("financeiro_dashboard"), {"mes":"2026-02"})
        self.assertEqual(d.context["recebido"], Decimal("150"))
        self.assertEqual(d.context["doado"], Decimal("30"))
        self.assertEqual(d.context["quitado"], Decimal("150"))

    def test_formulario_isento_sem_valor_e_abono_portal(self):
        r = self.postar("financeiro_compromisso", {"vigencia":"2026-02","dia_vencimento":10}, self.isento.pk)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.isento.compromissos.first().valor, Decimal("0"))
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        r = self.postar("financeiro_abono", {"motivo":"Abono de demonstração"}, m.pk)
        self.assertEqual(r.status_code, 302)
        m.refresh_from_db()
        self.assertEqual(m.situacao, "ABONADO")

    def test_pagina_financeiro_e_vigencias(self):
        self.gerar()
        for name, args in (("financeiro_dashboard", []), ("financeiro_socios", []), ("financeiro_socio", [self.mensal.pk]),
                ("financeiro_compromisso", [self.mensal.pk]), ("financeiro_gerar", []), ("financeiro_mensalidades", []),
                ("financeiro_recebimentos", []), ("financeiro_doacoes", []), ("financeiro_doacao", [])):
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)
        self.assertContains(self.client.get(reverse("financeiro_socio", args=[self.mensal.pk])), "Saldo em aberto")
        self.assertContains(self.client.get(reverse("financeiro_socios"), {"status":"pending","mes":"2026-01"}), self.pendente.pessoa.nome)
        self.assertNotContains(self.client.get(reverse("financeiro_socios"), {"status":"pending","mes":"2026-01"}), self.isento.pessoa.nome)

    def test_dados_historicos_nao_editaveis_ou_excluiveis(self):
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        m.valor = Decimal("1")
        with self.assertRaises(ValidationError):
            m.save()
        with self.assertRaises(ValidationError):
            m.delete()
        self.c1.valor = Decimal("1")
        with self.assertRaises(ValidationError):
            self.c1.save()
        with self.assertRaises(ValidationError):
            self.c1.delete()

    def test_data_futura_bloqueada_e_doacao_nao_quita(self):
        from datetime import timedelta
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        amanha = timezone.localdate() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            fin.receber(self.ceal, self.mensal.pk, [m.pk], amanha, "PIX", "", self.tes)
        r = self.postar("financeiro_doacao", {"data":amanha.isoformat(),"forma":"PIX","valor":"100,00"})
        self.assertIn("data", r.context["form"].errors)
        self.assertEqual(Doacao.objects.count(), 0)
        self.postar("financeiro_doacao", {"data":"2026-01-15","forma":"PIX","valor":"100,00","doador":self.mensal.pessoa.nome})
        m.refresh_from_db()
        self.assertEqual(m.situacao, "ABERTO")
        self.assertEqual(Pagamento.objects.count(), 0)

    def test_dashboard_distingue_competencia_de_data_recebimento(self):
        self.gerar()
        m = Mensalidade.objects.get(socio=self.mensal)
        fin.receber(self.ceal, self.mensal.pk, [m.pk], self.fev, "PIX", "", self.tes)
        jan = self.client.get(reverse("financeiro_dashboard"), {"mes":"2026-01"})
        fev = self.client.get(reverse("financeiro_dashboard"), {"mes":"2026-02"})
        self.assertEqual(jan.context["quitado"], Decimal("100"))
        self.assertEqual(jan.context["recebido"], Decimal("0"))
        self.assertEqual(fev.context["quitado"], Decimal("0"))
        self.assertEqual(fev.context["recebido"], Decimal("100"))

    def test_isolamento_entre_tesourarias_e_perfis_por_casa(self):
        self.gerar()
        fin.gerar_mensalidades(self.luz, self.jan, self.tes)
        m = Mensalidade.objects.get(socio=self.externo)
        fin.receber(self.luz, self.externo.pk, [m.pk], self.jan, "PIX", "RESERVADO", self.tes)
        Doacao.objects.create(instituicao=self.luz, doador="DOADOR RESERVADO", valor=Decimal("40"), data=self.jan, forma="PIX")
        self.assertNotContains(self.client.get(reverse("financeiro_recebimentos"), {"mes":"2026-01"}), "RESERVADO")
        self.assertNotContains(self.client.get(reverse("financeiro_doacoes"), {"mes":"2026-01"}), "DOADOR RESERVADO")
        AcessoInstitucional.objects.create(usuario=self.tes, instituicao=self.luz, perfil="USUARIO")
        self.client.post(reverse("selecionar_instituicao"), {"instituicao":self.luz.pk})
        self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 403)
        self.client.post(reverse("selecionar_instituicao"), {"instituicao":self.ceal.pk})
        self.assertEqual(self.client.get(reverse("financeiro_dashboard")).status_code, 200)

    def test_antecipacao_de_competencias_e_abono_de_pago_bloqueado(self):
        hoje = timezone.localdate()
        futuro = date(hoje.year + 1, 1, 1)
        self.gerar(futuro)
        m = Mensalidade.objects.get(socio=self.mensal, competencia=futuro)
        fin.receber(self.ceal, self.mensal.pk, [m.pk], hoje, "PIX", "", self.tes)
        self.assertEqual(self.postar("financeiro_abono", {"motivo":"Não permitido"}, m.pk).status_code, 403)
        with self.assertRaises(ValidationError):
            fin.abonar(self.ceal, m.pk, "não", self.tes)
