from datetime import date, time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from gestao.models import Atividade, Grupo, Participacao, Pessoa, Socio


class Command(BaseCommand):
    help = "Cria dados fictícios para a POC; não cria contas nem senhas."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Use seed_demo somente em um ambiente local de demonstração.")
        inicio = date(2026, 1, 1)
        pessoa, _ = Pessoa.objects.get_or_create(
            email="pessoa.demo@example.invalid", defaults={"nome": "Pessoa Demonstração"},
        )
        outra, _ = Pessoa.objects.get_or_create(
            email="participante.demo@example.invalid", defaults={"nome": "Participante Demonstração"},
        )
        Socio.objects.get_or_create(pessoa=pessoa, defaults={"matricula": "DEMO-001", "ingresso": inicio})
        grupos = []
        for codigo, nome, grupo, dia, hora in [
            ("PSE", "PSE", "PSE-SEGUNDA-19h30", 0, time(19, 30)),
            ("SAUDE", "Saúde", "SAUDE-QUARTA-21h", 2, time(21)),
            ("AUTOCON", "Autoconhecimento", "AUTOCON-SABADO-9h30", 5, time(9, 30)),
        ]:
            atividade, _ = Atividade.objects.get_or_create(codigo=codigo, defaults={"nome": nome})
            g, _ = Grupo.objects.get_or_create(nome=grupo, defaults={
                "atividade": atividade, "dia_semana": dia, "horario": hora,
            })
            grupos.append(g)
        for p, g, tipo, funcao in [
            (pessoa, grupos[0], "ide", "atendido"),
            (pessoa, grupos[1], "ide", "atendido"),
            (pessoa, grupos[2], "trabalhador", "operador"),
            (outra, grupos[2], "ide", "atendido"),
        ]:
            Participacao.objects.get_or_create(
                pessoa=p, grupo=g, tipo=tipo, funcao=funcao, saida=None,
                defaults={"entrada": inicio},
            )
        self.stdout.write(self.style.SUCCESS("Dados fictícios disponíveis. Nenhuma conta ou senha criada."))
