"""Entitlements: separate institution access, commercial modules, and user roles."""
from .models import Modulo, PlanoModulo, InstituicaoModulo

# Dependencies are enforced regardless of plan/override; disabling a parent
# conceals the dependent modules without mutating configuration or records.
DEPENDENCIAS = {
    "associados": ("pessoas",),
    "grupos": ("associados",),
    "participacoes": ("grupos",),
    "financeiro": ("associados",),
    "biblioteca": ("pessoas",),
    "presenca": ("participacoes",),
    "relatorios": ("financeiro",),
}

MODEL_FEATURES = {
    "pessoa": "pessoas",
    "socio": "associados",
    "trabalhador": "associados",
    "atividade": "grupos",
    "grupo": "grupos",
    "participacao": "participacoes",
}


def modulos_habilitados(instituicao):
    if not instituicao or not instituicao.ativo:
        return frozenset()
    catalogo = {m.codigo: m for m in Modulo.objects.all()}
    plano = set(PlanoModulo.objects.filter(plano_id=instituicao.plano_id).values_list("modulo__codigo", flat=True))
    overrides = dict(InstituicaoModulo.objects.filter(instituicao_id=instituicao.pk)
                     .values_list("modulo__codigo", "habilitado"))
    liberados = {codigo for codigo, m in catalogo.items()
                 if m.disponivel and (m.essencial or overrides.get(codigo, codigo in plano))}
    # Fixed-point removes dependent features until all remaining prerequisites
    # are met, including transitive dependencies.
    while True:
        validos = {codigo for codigo in liberados if set(DEPENDENCIAS.get(codigo, ())) <= liberados}
        if validos == liberados:
            return frozenset(validos)
        liberados = validos
