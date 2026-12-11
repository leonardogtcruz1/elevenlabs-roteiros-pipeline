"""Página de revisão de áudio — o editor ouve e confere o texto palavra por palavra.

Gera `revisao.html` na pasta da entrega: um cartão por roteiro com o player do
.mp3 ao lado do `texto_elevenlabs`, mais instruções de como responder no chat
("ok", "roteiro 2: palavra X errada", "voz mais estável", "pula o 3").

É material INTERNO de revisão — o HTML que vai para o cliente continua sendo o
da Etapa 5 (`html_export.py`).
"""

from __future__ import annotations

from html import escape

from html_export import CSS, _logo_data_uri
from schemas import PacoteRoteiros, Roteiro

CSS_REVISAO = """
    /* CARTÕES DE REVISÃO */
    .rev-card {
      background: var(--bg-surface); border: 1px solid var(--border);
      border-radius: var(--radius); padding: 20px; margin-bottom: 18px;
    }
    .rev-head { display: flex; align-items: center; gap: 14px; margin-bottom: 14px; }
    .rev-sem-audio {
      font-size: 0.78rem; color: var(--text-muted); font-style: italic;
      border: 1px dashed var(--border-hover); border-radius: 999px; padding: 4px 12px;
    }
    .rev-card audio {
      width: 100%; border-radius: var(--radius-sm);
      margin-bottom: 16px;
    }
    .rev-texto {
      font-size: 1.05rem; line-height: 1.9; color: var(--text-primary);
      background: var(--bg-surface-2); border: 1px solid var(--border);
      border-radius: var(--radius-sm); padding: 16px 18px;
    }

    /* CARD DE INSTRUÇÕES */
    .como-card {
      background: var(--bg-surface); border: 1px solid var(--border);
      border-left: 3px solid var(--teal); border-radius: var(--radius);
      padding: 18px 20px; margin-bottom: 24px;
    }
    .como-card h3 {
      font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.1em;
      color: var(--teal); margin-bottom: 12px;
    }
    .como-card ul { list-style: none; display: grid; gap: 8px; }
    .como-card li { font-size: 0.9rem; color: var(--text-secondary); }
    .como-card code {
      font-family: inherit; font-style: normal; color: var(--text-primary);
      background: var(--bg-surface-2); border: 1px solid var(--border);
      border-radius: 6px; padding: 2px 8px;
    }
"""

INSTRUCOES = """    <div class="como-card">
      <h3>Como revisar (responda no chat do Claude)</h3>
      <ul>
        <li>▶︎ Dê o play em cada roteiro e acompanhe o texto palavra por palavra.</li>
        <li><code>ok</code> ou <code>aprovado</code> — tudo certo, pode fechar o material.</li>
        <li><code>roteiro 2: a palavra "X" saiu errada</code> — refazemos só esse áudio.</li>
        <li><code>voz mais estável no 1</code> / <code>voz com mais emoção</code> — ajustamos a voz e refazemos.</li>
        <li><code>pula o 3</code> — o roteiro fica de fora do material final.</li>
      </ul>
    </div>
"""


def _cartao(r: Roteiro, audio_rel: str | None) -> str:
    nome = r.nome or (r.headlines[0] if r.headlines else f"Roteiro {r.numero}")
    meta = f"aproximadamente {r.duracao_estimada_seg}s · {r.formato}"

    if audio_rel:
        player = f'      <audio controls preload="metadata" src="{escape(audio_rel)}"></audio>\n'
        status = ""
    else:
        player = ""
        status = '        <span class="rev-sem-audio">sem áudio ainda</span>\n'

    return f"""    <section class="rev-card">
      <div class="rev-head">
        <span class="r-num">{r.numero}</span>
        <span class="r-sum-text">
          <span class="r-name">{escape(nome)}</span>
          <span class="r-format">{escape(meta)}</span>
        </span>
{status}      </div>
{player}      <div class="part-label">Texto enviado ao ElevenLabs — confira palavra por palavra</div>
      <p class="rev-texto">{escape(r.texto_elevenlabs)}</p>
    </section>"""


def gerar_revisao(
    pacote: PacoteRoteiros,
    briefing: dict,
    audios: dict[int, str] | None = None,
) -> str:
    audios = audios or {}
    produto = briefing.get("produto", "")
    campanha = briefing.get("campanha", "")

    logo_uri = _logo_data_uri()
    logo_html = (
        f'      <img class="logo" src="{logo_uri}" alt="HypeCut">\n' if logo_uri else ""
    )
    kicker = f"Revisão de áudio{f' · {campanha}' if campanha else ''}"

    cartoes = "\n\n".join(_cartao(r, audios.get(r.numero)) for r in pacote.roteiros)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(produto)} — Revisão de áudio</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet" media="print" onload="this.media='all'">
  <noscript><link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet"></noscript>
  <style>{CSS}{CSS_REVISAO}  </style>
</head>
<body>
  <div class="wrap">

    <header class="header">
{logo_html}      <div class="kicker">{escape(kicker)}</div>
      <h1 class="title">{escape(produto)}<br><span>Conferência dos áudios</span></h1>
      <p class="subtitle">Material interno — ouça cada narração acompanhando o texto ao lado.</p>
    </header>

{INSTRUCOES}
{cartoes}

    <footer class="footer">
      <p>Página de revisão interna — não enviar ao cliente.</p>
      <p>Produzido por HypeCut</p>
    </footer>

  </div>
</body>
</html>"""
