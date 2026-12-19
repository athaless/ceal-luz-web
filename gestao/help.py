"""Manual estático, versionado e visível somente para usuários autenticados."""
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.utils.safestring import mark_safe
from markdown_it import MarkdownIt

TOPICOS = {
    "introducao": ("Primeiros passos", "Acesso, escolha da instituição e navegação."),
    "pessoas": ("Pessoas", "Cadastro, identidade e inativação."),
    "socios": ("Sócios", "Matrícula, contribuições e histórico."),
    "trabalhadores": ("Trabalhadores", "Vínculo operacional e desligamento."),
    "atividades": ("Tipos de atividade", "Diferença entre atividade e grupo."),
    "grupos": ("Grupos de trabalho", "Horário, modalidade e dirigente."),
    "participacoes": ("Participações", "Trabalhadores, IDEs e estudantes."),
    "financeiro": ("Financeiro", "Contribuições, mensalidades, recebimentos, isenções e doações."),
    "permissoes": ("Acessos, módulos e planos", "Perfis e disponibilidade por instituição."),
    "faq": ("Perguntas frequentes", "Soluções para dúvidas comuns."),
    "novidades": ("Novidades da versão", "Histórico de funcionalidades entregues."),
}


def texto(slug):
    if slug not in TOPICOS:
        raise Http404
    path = settings.BASE_DIR / "docs" / "manual" / f"{slug}.md"
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise Http404 from None


def render_markdown(source):
    # Não aceita HTML bruto, nem protocolos perigosos (validação padrão do parser).
    return mark_safe(MarkdownIt("commonmark", {"html": False}).enable("table").render(source))


@login_required
def help_index(request):
    q = request.GET.get("q", "").strip()[:120]
    topics = [{"slug": slug, "title": title, "description": desc}
              for slug, (title, desc) in TOPICOS.items()
              if not q or q.casefold() in (title + " " + desc + " " + texto(slug)).casefold()]
    return render(request, "ajuda/index.html", {"topics": topics, "q": q})


@login_required
def help_topic(request, slug):
    source = texto(slug)
    return render(request, "ajuda/topic.html", {"topic_title": TOPICOS[slug][0],
                  "article": render_markdown(source)})
