"""Etapa 2 — Geração dos roteiros no Claude (API da Anthropic).

Monta o prompt a partir do briefing e devolve roteiros estruturados no padrão
Hyperformance (seção 3.1 da documentação).
"""

from __future__ import annotations

import json
from pathlib import Path

import anthropic

from config import MODELO_CLAUDE, Config
from schemas import PacoteRoteiros

SYSTEM = """Você é roteirista sênior da Hyperformance, especialista em vídeos curtos \
e virais para redes sociais. Você domina os arquétipos de ganchos virais do Kallaway \
(Mágico, Contrário, Rivalidade, Reveal, etc.) e escreve narração que flui bem em voz alta.

Regras inegociáveis de produção Hyperformance:
- Imagens APENAS de aplicação do produto (rolo, trincha, lata, parede sendo pintada, \
acabamento). Nunca descreva intempérie, texto na tela ou POV.
- Conteúdo para o CONSUMIDOR FINAL, em linguagem de conversa — nunca técnico/voltado ao \
profissional da pintura.
- Diversifique as mecânicas: cada roteiro usa um arquétipo/estrutura diferente. Não repita \
o mesmo formato.
- O gancho dos 0-3s precisa criar curiosidade ou urgência real para segurar o scroll.
- O campo texto_elevenlabs deve conter SOMENTE a narração corrida, sem colchetes, sem \
indicações de imagem, sem direções de cena. É o texto que vai direto para a síntese de voz.

Identidade do pacote (campos do PacoteRoteiros):
- conceito: UM conceito criativo que costura todos os roteiros, começando com 1 emoji \
(ex.: '⚽ O paredão da proteção'). Todos os roteiros devem ser variações desse universo.
- titulo_destaque: a segunda linha do título, destacada (padrão 'Roteiros Virais').
- subtitulo: uma frase curta de apresentação dirigida ao cliente final.
- headlines (do pacote): 3 a 5 das MELHORES manchetes do conjunto, em CAIXA ALTA, \
numeradas no material.

Por roteiro:
- nome: título curto e marcante (2 a 4 palavras) no espírito do conceito \
(ex.: 'A Grande Defesa', 'A Convocação').
- formato_descricao: a mecânica em uma linha, estilo \
'Narração ao vivo · suspense de jogo decisivo'."""


def montar_instrucao(briefing: dict) -> str:
    qtd = briefing.get("quantidade", 5)
    partes = [
        f"Produza {qtd} roteiros virais sobre o produto "
        f"\"{briefing.get('produto', '')}\", para o cliente final.",
        "Defina o conceito criativo do pacote (campo conceito, com emoji), o titulo_destaque, "
        "o subtitulo e de 3 a 5 headlines globais (campo headlines do pacote, em CAIXA ALTA).",
        "Para cada roteiro, preencha nome (título curto) e formato_descricao (mecânica em "
        "uma linha), além das 2 a 3 headlines do próprio roteiro.",
        "",
        "Contexto do briefing:",
        f"- Campanha em vigor: {briefing.get('campanha') or 'nenhuma'}",
        f"- Público-alvo: {briefing.get('publico_alvo', 'consumidor final')}",
        f"- Tom da narração: {briefing.get('tom', 'curiosidade')}",
        f"- Regras de imagem: {briefing.get('regras_imagem', 'somente aplicação do produto')}",
        f"- O que evitar: {briefing.get('evitar', 'conteúdo de teste/comparação e POV')}",
        "",
        "Ficha técnica do produto:",
        briefing.get("ficha_tecnica", "(não informada)"),
        "",
        "Garanta que as mecânicas sejam diversificadas — use um arquétipo Kallaway "
        "diferente em cada roteiro.",
    ]
    return "\n".join(partes)


def gerar_roteiros(briefing: dict, config: Config) -> PacoteRoteiros:
    client = anthropic.Anthropic(api_key=config.anthropic_api_key)

    response = client.messages.parse(
        model=MODELO_CLAUDE,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        system=SYSTEM,
        messages=[{"role": "user", "content": montar_instrucao(briefing)}],
        output_format=PacoteRoteiros,
    )

    pacote = response.parsed_output
    if pacote is None:
        raise RuntimeError(
            "O Claude não retornou roteiros no formato esperado "
            f"(stop_reason={response.stop_reason})."
        )

    # Renumera para garantir 1..N consistente
    for i, roteiro in enumerate(pacote.roteiros, start=1):
        roteiro.numero = i

    return pacote


def carregar_briefing(caminho: str | Path) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))
