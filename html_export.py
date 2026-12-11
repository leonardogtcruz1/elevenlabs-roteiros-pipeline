"""Etapa 5 — Geração do HTML no padrão visual oficial Hyperformance / HypeCut.

Paleta clara (creme + tinta + dourado, serifa Fraunces nos
acentos), fontes Sora + Inter, logo HypeCut, header com conceito da campanha,
card de headlines globais e accordions (`<details>`) por roteiro com
Hook / Desenvolvimento / Final / CTA.

Quando existe o .mp3 do roteiro, um player de áudio discreto (no mesmo tema)
é anexado ao fim do roteiro — caso contrário o HTML sai idêntico à referência.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

from schemas import PacoteRoteiros, Roteiro

_ASSETS = Path(__file__).resolve().parent / "assets"


def _logo_data_uri() -> str:
    """Data URI do logo HypeCut (PNG base64). Vazio se o asset não existir."""
    caminho = _ASSETS / "logo_hypecut.b64"
    if caminho.exists():
        return caminho.read_text(encoding="utf-8").strip()
    return ""


CSS = """
    :root {
      --bg-primary: #fafaf7;
      --bg-surface: #ffffff;
      --bg-surface-2: #f4f0e8;
      --border: #e6dfd0;
      --border-hover: #d6cdb8;
      --text-primary: #1a1612;
      --text-secondary: #5a5045;
      --text-muted: #8a7d6e;
      --gold: #a07830;
      --gold-dim: #8a6526;
      --gold-glow: rgba(160, 120, 48, 0.08);
      --teal: #8a6526;
      --teal-glow: rgba(160, 120, 48, 0.08);
      --radius: 8px;
      --radius-sm: 4px;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
      background: var(--bg-primary);
      color: var(--text-primary);
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
      font-feature-settings: "ss01", "cv11";
    }
    .wrap { max-width: 720px; margin: 0 auto; padding: 24px 18px 56px; }
    h1, h2, h3 { font-family: 'Sora', system-ui, sans-serif; letter-spacing: -0.02em; }

    /* HEADER */
    .header { text-align: center; padding: 12px 0 28px; }
    .logo { display: block; height: 26px; width: auto; margin: 0 auto 24px; }
    .kicker {
      display: inline-block; font-size: 11px; font-weight: 600; letter-spacing: 0.2em;
      text-transform: uppercase; color: var(--gold); margin-bottom: 14px;
    }
    .title { font-size: 1.9rem; font-weight: 700; line-height: 1.15; margin-bottom: 10px; }
    .title span { color: var(--gold); }
    .subtitle {
      font-family: 'Fraunces', Georgia, serif; font-style: italic;
      font-size: 1.02rem; color: var(--text-secondary); max-width: 470px; margin: 0 auto;
    }
    .pill-concept {
      display: inline-block; margin-top: 14px; font-family: 'Fraunces', Georgia, serif;
      font-style: italic; font-size: 0.92rem; color: var(--gold-dim);
      background: var(--gold-glow); border: 1px solid rgba(160, 120, 48, 0.18);
      padding: 6px 16px; border-radius: 999px;
    }

    /* HEADLINES CARD */
    .hl-card {
      background: var(--bg-surface); border: 1px solid var(--border); border-left: 3px solid var(--gold);
      border-radius: var(--radius); padding: 18px 20px; margin-bottom: 24px;
    }
    .hl-card h3 { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--gold); margin-bottom: 14px; }
    .hl-list { display: grid; gap: 9px; }
    .hl {
      padding: 12px 14px; background: var(--bg-surface-2); border: 1px solid var(--border);
      border-radius: var(--radius-sm); font-size: 0.92rem; color: var(--text-primary);
      font-family: 'Sora', system-ui, sans-serif; font-weight: 600;
    }
    .hl span { color: var(--gold); margin-right: 6px; }

    /* ROTEIRO ACCORDION */
    .roteiro {
      background: var(--bg-surface); border: 1px solid var(--border);
      border-radius: var(--radius); margin-bottom: 16px; overflow: hidden;
    }
    .roteiro[open] { border-color: var(--gold-dim); }
    .r-sum {
      cursor: pointer; padding: 18px 20px; display: flex; align-items: center; gap: 14px;
      min-height: 44px; list-style: none; -webkit-tap-highlight-color: transparent; user-select: none;
    }
    .r-sum::-webkit-details-marker { display: none; }
    .r-num {
      flex-shrink: 0; width: 38px; height: 38px; border-radius: 50%;
      background: var(--gold-glow); border: 1px solid var(--gold-dim); color: var(--gold);
      font-family: 'Sora', system-ui, sans-serif; font-weight: 700; font-size: 1.1rem;
      display: flex; align-items: center; justify-content: center;
    }
    .r-sum-text { flex: 1; }
    .r-name { font-family: 'Sora', system-ui, sans-serif; font-weight: 600; font-size: 1.08rem; color: var(--text-primary); line-height: 1.25; }
    .r-format {
      font-family: 'Fraunces', Georgia, serif; font-style: italic;
      font-size: 0.84rem; color: var(--text-muted); margin-top: 3px;
    }
    .r-chevron { flex-shrink: 0; color: var(--gold); font-size: 1.2rem; transition: transform 0.3s ease; }
    .roteiro[open] .r-chevron { transform: rotate(180deg); }
    .r-body { padding: 4px 20px 24px; border-top: 1px solid var(--border); }

    .gancho {
      background: var(--bg-surface-2); border: 1px solid var(--border); border-radius: var(--radius-sm);
      padding: 12px 14px; margin: 18px 0 6px; font-size: 0.85rem; color: var(--text-secondary);
    }
    .gancho strong { color: var(--gold); font-weight: 600; }
    .duracao { font-size: 0.8rem; color: var(--text-muted); margin: 14px 0 4px; font-style: italic; }

    /* PARTES DO ROTEIRO (texto corrido) */
    .part { margin-top: 18px; }
    .part-label {
      font-family: 'Sora', system-ui, sans-serif; font-size: 0.74rem; font-weight: 700;
      text-transform: uppercase; letter-spacing: 0.1em; color: var(--gold); margin-bottom: 7px;
    }
    .part-label .seg { color: var(--teal); font-weight: 600; margin-left: 4px; }
    .part-text {
      font-size: 0.96rem; color: var(--text-primary); line-height: 1.65;
      border-left: 2px solid var(--border-hover); padding-left: 14px;
    }
    .part.cta .part-label { color: var(--gold-dim); }
    .part.cta .part-text { color: var(--gold-dim); border-left-color: rgba(160, 120, 48, 0.35); font-weight: 500; }

    /* PLAYER DE ÁUDIO (ElevenLabs) — anexado quando o .mp3 existe */
    .audio-block { margin-top: 20px; }
    .audio-block .part-label { color: var(--teal); }
    .audio-block audio {
      width: 100%; margin-top: 8px; border-radius: var(--radius-sm);
    }
    .audio-block .sem-audio { font-size: 0.8rem; color: var(--text-muted); font-style: italic; margin-top: 6px; }

    /* FOOTER */
    .footer { text-align: center; margin-top: 44px; padding-top: 24px; border-top: 1px solid var(--border); }
    .footer p { font-size: 0.78rem; color: var(--text-muted); margin-bottom: 4px; }
    .footer .cta-line { font-family: 'Sora', system-ui, sans-serif; color: var(--gold); font-size: 0.92rem; font-weight: 600; margin-bottom: 10px; }

    @media (max-width: 768px) {
      .wrap { padding: 20px 16px 48px; }
      .title { font-size: 1.6rem; }
    }
    @media (max-width: 480px) {
      .title { font-size: 1.42rem; }
      .r-sum { padding: 16px 14px; gap: 11px; }
      .r-body { padding: 4px 14px 20px; }
      .r-name { font-size: 1rem; }
    }
    @media print {
      body { background: white; color: #222; }
      .roteiro { border-color: #ccc !important; }
      .r-body { display: block !important; }
      .r-chevron { display: none; }
      .hl, .gancho, .part-text { background: #f7f7f7 !important; }
    }
"""


def _segmentos(dur: int) -> tuple[str, str, str]:
    """Rótulos de tempo (0–3s) / (3–Xs) / (X–Ys) a partir da duração estimada."""
    dur = max(dur, 8)
    fim_dev = max(dur - 3, 4)
    return ("0–3s", f"3–{fim_dev}s", f"{fim_dev}–{dur}s")


def _part(label: str, seg: str | None, texto: str, *, cta: bool = False) -> str:
    seg_html = f' <span class="seg">({escape(seg)})</span>' if seg else ""
    cls = "part cta" if cta else "part"
    return (
        f'        <div class="{cls}">\n'
        f'          <div class="part-label">{escape(label)}{seg_html}</div>\n'
        f'          <div class="part-text">{escape(texto)}</div>\n'
        f"        </div>"
    )


def _bloco_audio(audio_rel: str | None) -> str:
    if not audio_rel:
        return ""
    return (
        '        <div class="audio-block">\n'
        '          <div class="part-label">Áudio (ElevenLabs)</div>\n'
        f'          <audio controls preload="none" src="{escape(audio_rel)}"></audio>\n'
        "        </div>"
    )


def _bloco_roteiro(r: Roteiro, audio_rel: str | None, *, aberto: bool) -> str:
    seg_hook, seg_dev, seg_final = _segmentos(r.duracao_estimada_seg)

    nome = r.nome or (r.headlines[0] if r.headlines else f"Roteiro {r.numero}")
    formato_desc = r.formato_descricao or f"{r.gancho_arquetipo} · {r.formato}"

    # Desenvolvimento: junta a narração de todas as cenas num texto corrido.
    dev_texto = " ".join(c.narracao.strip() for c in r.desenvolvimento if c.narracao.strip())

    partes = []
    audio_html = _bloco_audio(audio_rel)
    if audio_html:
        partes.append(audio_html)
    partes += [
        _part("Hook viral", seg_hook, f'Narração: "{r.hook_narracao}"'),
        _part("Desenvolvimento", seg_dev, f'Narração: "{dev_texto}"'),
        _part("Final", seg_final, f'Narração: "{r.final}"'),
        _part("CTA", None, f'"{r.cta}"', cta=True),
    ]

    open_attr = " open" if aberto else ""
    return f"""    <details class="roteiro"{open_attr}>
      <summary class="r-sum">
        <span class="r-num">{r.numero}</span>
        <span class="r-sum-text">
          <span class="r-name">{escape(nome)}</span>
          <span class="r-format">{escape(formato_desc)}</span>
        </span>
        <span class="r-chevron">⌄</span>
      </summary>
      <div class="r-body">
        <div class="gancho"><strong>Gancho viral:</strong> {escape(r.gancho_justificativa)}</div>
        <div class="duracao">Duração: aproximadamente {r.duracao_estimada_seg} segundos · {escape(r.formato)}</div>

{chr(10).join(partes)}
      </div>
    </details>"""


def _headlines_globais(pacote: PacoteRoteiros) -> list[str]:
    """Headlines do pacote; se vazias, usa a 1ª headline de cada roteiro."""
    if pacote.headlines:
        return pacote.headlines
    coletadas: list[str] = []
    for r in pacote.roteiros:
        if r.headlines:
            coletadas.append(r.headlines[0])
    return coletadas


def gerar_html(
    pacote: PacoteRoteiros,
    briefing: dict,
    audios: dict[int, str] | None = None,
) -> str:
    audios = audios or {}
    produto = briefing.get("produto", "")
    campanha = briefing.get("campanha", "")
    data = briefing.get("data", "")
    n = len(pacote.roteiros)

    # --- HEADER ---
    logo_uri = _logo_data_uri()
    logo_html = (
        f'      <img class="logo" src="{logo_uri}" alt="HypeCut">\n' if logo_uri else ""
    )
    kicker = f"Campanha {campanha}" if campanha else "Roteiros de produção"
    titulo_destaque = pacote.titulo_destaque or "Roteiros Virais"
    subtitulo = pacote.subtitulo or (
        f"{produto}: {n} ângulos virais para o cliente final."
    )
    pill = (
        f'      <div class="pill-concept">{escape(pacote.conceito)}</div>\n'
        if pacote.conceito
        else ""
    )

    # --- HEADLINES ---
    headlines = _headlines_globais(pacote)
    hl_itens = "\n".join(
        f'        <div class="hl"><span>{i}.</span>{escape(h)}</div>'
        for i, h in enumerate(headlines, start=1)
    )
    hl_card = (
        f"""    <div class="hl-card">
      <h3>🏆 Headlines sugeridas</h3>
      <div class="hl-list">
{hl_itens}
      </div>
    </div>
"""
        if headlines
        else ""
    )

    # --- ROTEIROS (primeiro aberto, como na referência) ---
    corpo = "\n\n".join(
        _bloco_roteiro(r, audios.get(r.numero), aberto=(idx == 0))
        for idx, r in enumerate(pacote.roteiros)
    )

    # --- FOOTER ---
    rodape_conceito = (
        f"{escape(pacote.conceito)} · {escape(campanha)}"
        if pacote.conceito and campanha
        else escape(pacote.conceito or campanha or "")
    )
    data_fmt = _data_br(data)
    footer_conceito = (
        f'      <p class="cta-line">{rodape_conceito}</p>\n' if rodape_conceito else ""
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(produto)} — Roteiros Virais{f" | {escape(campanha)}" if campanha else ""}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet" media="print" onload="this.media='all'">
  <noscript><link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet"></noscript>
  <style>{CSS}  </style>
</head>
<body>
  <div class="wrap">

    <header class="header">
{logo_html}      <div class="kicker">{escape(kicker)}</div>
      <h1 class="title">{escape(produto)}<br><span>{escape(titulo_destaque)}</span></h1>
      <p class="subtitle">{escape(subtitulo)}</p>
{pill}    </header>

{hl_card}
{corpo}

    <footer class="footer">
{footer_conceito}      <p>{escape(produto)} — {n} roteiros virais para o cliente final</p>
      <p>Produzido por HypeCut{f" · {data_fmt}" if data_fmt else ""}</p>
    </footer>

  </div>
</body>
</html>"""


def _data_br(data: str) -> str:
    """Converte 'AAAA-MM-DD' em 'DD/MM/AAAA'; devolve como veio se não casar."""
    partes = data.split("-")
    if len(partes) == 3 and all(partes):
        ano, mes, dia = partes
        return f"{dia}/{mes}/{ano}"
    return data


def salvar_html(html: str, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    return destino
