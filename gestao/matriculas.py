"""Sugestões de matrícula; a unicidade definitiva é garantida no banco."""
import re


def sugerir_matricula(instituicao_id, ingresso):
    from .models import Socio
    prefixo = f"{ingresso.year:04d}{ingresso.month:02d}-"
    maior = 0
    for valor in Socio.objects.filter(instituicao_id=instituicao_id, matricula__startswith=prefixo).values_list("matricula", flat=True):
        sufixo = valor[len(prefixo):]
        if re.fullmatch(r"[0-9]+", sufixo):
            maior = max(maior, int(sufixo))
    candidato = f"{prefixo}{maior + 1:04d}"
    if len(candidato) > Socio._meta.get_field("matricula").max_length:
        from django.core.exceptions import ValidationError
        raise ValidationError("Não foi possível sugerir matrícula; informe um identificador manual.")
    return candidato
