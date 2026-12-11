"""Dublagem de vídeos para outros idiomas, mantendo voz e ritmo.

Fluxo validado (jul/2026): o Dubbing automático do ElevenLabs clona a voz do
próprio áudio enviado e o resultado sai com ruído e sotaque estranho. O que
funciona é sintetizar frase a frase com a voz profissional clonada em estúdio
e remontar o áudio com as pausas do vídeo original.

Idiomas disponíveis: en (Inglês), it (Italiano), es (Espanhol). Escolha quais
rodar com --idiomas (ex.: --idiomas en,it) tanto no extrair quanto no
sintetizar.

Uso (sempre operado pelo Claude, em três etapas):

1. python dublagem.py extrair <video.mp4> [--idiomas en,it,es]
   Extrai o áudio, isola a voz do ruído, transcreve com timestamps e gera
   dublagens/<nome>_<data>/frases.json com as frases originais e um campo de
   tradução vazio por idioma — o Claude preenche e mostra ao editor.

2. python dublagem.py sintetizar dublagens/<pasta> [--idiomas it,es]
   Sintetiza as frases traduzidas em paralelo com a voz padrão
   (ELEVENLABS_VOICE_ID_DUBLAGEM), remonta um áudio final por idioma e abre a página de revisão
   (revisao.html) para o editor ouvir e responder no chat. Segmentos já
   sintetizados são reaproveitados (sem custo); use --apenas-frases 2,5 para
   refazer frases corrigidas, com --stability / --similarity-boost para
   ajustar a voz (os ajustes ficam salvos por idioma).

3. python dublagem.py revisao dublagens/<pasta>
   Só regenera e reabre a página de revisão (após qualquer ajuste).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from html import escape
from pathlib import Path

import requests

from audio import VOICE_SETTINGS_PADRAO, abrir_arquivo, slug
from config import Config
from html_export import CSS, _logo_data_uri
from revisao import CSS_REVISAO

API_BASE = "https://api.elevenlabs.io/v1"

# Voz padrão da dublagem: vem do .env (ELEVENLABS_VOICE_ID_DUBLAGEM, com
# ELEVENLABS_VOICE_ID como reserva). Um clone profissional feito de áudio limpo
# fala outros idiomas sem sotaque carregado. Pode ser sobrescrita por "voice_id"
# no frases.json.
VOICE_ID_PADRAO = (
    os.environ.get("ELEVENLABS_VOICE_ID_DUBLAGEM")
    or os.environ.get("ELEVENLABS_VOICE_ID", "")
).strip()
MODEL_ID = "eleven_multilingual_v2"

IDIOMAS_SUPORTADOS = {"en": "Inglês", "it": "Italiano", "es": "Espanhol"}
IDIOMA_PADRAO = "en"

PASTA_DUBLAGENS = Path(__file__).parent / "dublagens"


def _headers(config: Config) -> dict:
    return {"xi-api-key": config.elevenlabs_api_key}


def _parse_idiomas(texto: str) -> list[str]:
    idiomas = [i.strip().lower() for i in texto.split(",") if i.strip()]
    invalidos = [i for i in idiomas if i not in IDIOMAS_SUPORTADOS]
    if invalidos:
        raise SystemExit(
            f"Idioma(s) não suportado(s): {', '.join(invalidos)}. "
            f"Disponíveis: {', '.join(IDIOMAS_SUPORTADOS)}"
        )
    if not idiomas:
        raise SystemExit("Nenhum idioma informado em --idiomas.")
    return idiomas


def _salvar_frases_json(pasta: Path, dados: dict) -> None:
    (pasta / "frases.json").write_text(
        json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def carregar_dados(pasta: Path) -> dict:
    """Lê o frases.json, migrando o formato antigo de idioma único se preciso."""
    frases_json = pasta / "frases.json"
    if not frases_json.exists():
        raise SystemExit(f"Não achei {frases_json}. Rode 'extrair' primeiro.")
    dados = json.loads(frases_json.read_text(encoding="utf-8"))

    mudou = False
    if "idiomas" not in dados:
        dados["idiomas"] = [dados.pop("idioma_destino", IDIOMA_PADRAO)]
        mudou = True
    for f in dados["frases"]:
        if "traducoes" not in f:
            f["traducoes"] = {dados["idiomas"][0]: f.pop("traducao", "")}
            mudou = True

    # O formato antigo guardava os segmentos direto em segmentos/; move para a
    # subpasta do idioma para reaproveitar os áudios já pagos.
    segs = pasta / "segmentos"
    antigos = sorted(segs.glob("frase_*.mp3")) if segs.exists() else []
    if antigos:
        destino = segs / dados["idiomas"][0]
        destino.mkdir(exist_ok=True)
        for a in antigos:
            a.rename(destino / a.name)
        for extra in list(segs.glob("pausa_*.mp3")) + [segs / "concat.txt"]:
            extra.unlink(missing_ok=True)

    if mudou:
        _salvar_frases_json(pasta, dados)
    return dados


def extrair_audio(video: Path, destino: Path) -> Path:
    """Extrai o áudio do vídeo em FLAC (sem perdas; upload bem menor que WAV)."""
    flac = destino / "audio_original.flac"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn",
         "-acodec", "flac", "-ar", "44100", str(flac)],
        check=True,
    )
    return flac


def isolar_voz(audio: Path, destino: Path, config: Config) -> Path:
    """Remove ruído/ambiente com o Voice Isolator — essencial antes de tudo."""
    print("Isolando a voz do ruído de fundo...")
    with audio.open("rb") as f:
        resp = requests.post(
            f"{API_BASE}/audio-isolation",
            headers=_headers(config),
            files={"audio": (audio.name, f, "audio/flac")},
            timeout=300,
        )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Erro no Voice Isolator (HTTP {resp.status_code}): {resp.text[:500]}"
        )
    saida = destino / "voz_isolada.mp3"
    saida.write_bytes(resp.content)
    return saida


def transcrever_frases(audio: Path, config: Config, idiomas: list[str]) -> list[dict]:
    """Transcreve com timestamps de palavras e divide em frases pela pontuação."""
    print("Transcrevendo com timestamps...")
    with audio.open("rb") as f:
        resp = requests.post(
            f"{API_BASE}/speech-to-text",
            headers=_headers(config),
            files={"file": (audio.name, f, "audio/mpeg")},
            data={"model_id": "scribe_v1"},
            timeout=300,
        )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Erro na transcrição (HTTP {resp.status_code}): {resp.text[:500]}"
        )
    stt = resp.json()

    frases: list[dict] = []
    atual = {"texto": "", "inicio": None, "fim": None}
    for w in stt["words"]:
        if w["type"] == "word" and atual["inicio"] is None:
            atual["inicio"] = w["start"]
        atual["texto"] += w["text"]
        if w["type"] == "word":
            atual["fim"] = w["end"]
            if w["text"].rstrip().endswith((".", "!", "?")):
                frases.append(dict(atual))
                atual = {"texto": "", "inicio": None, "fim": None}
    if atual["texto"].strip():
        frases.append(dict(atual))

    return [
        {
            "numero": i + 1,
            "inicio": round(f["inicio"], 3),
            "fim": round(f["fim"], 3),
            "texto_original": f["texto"].strip(),
            "traducoes": {idioma: "" for idioma in idiomas},
        }
        for i, f in enumerate(frases)
    ]


def comando_extrair(args: argparse.Namespace, config: Config) -> None:
    video = Path(args.video).expanduser()
    if not video.exists():
        raise SystemExit(f"Vídeo não encontrado: {video}")

    idiomas = _parse_idiomas(args.idiomas)

    data = dt.date.today().strftime("%Y-%m-%d")
    pasta = Path(args.pasta) if args.pasta else PASTA_DUBLAGENS / f"{slug(video.stem)}_{data}"
    pasta.mkdir(parents=True, exist_ok=True)

    audio = extrair_audio(video, pasta)
    voz = isolar_voz(audio, pasta, config)
    frases = transcrever_frases(voz, config, idiomas)

    _salvar_frases_json(
        pasta,
        {
            "video": str(video),
            "voice_id": VOICE_ID_PADRAO,
            "idiomas": idiomas,
            "voice_settings": dict(VOICE_SETTINGS_PADRAO),
            "frases": frases,
        },
    )

    nomes = ", ".join(IDIOMAS_SUPORTADOS[i] for i in idiomas)
    print(f"\n{len(frases)} frases detectadas (idiomas: {nomes}):")
    for f in frases:
        print(f"  {f['numero']}. [{f['inicio']:.2f}-{f['fim']:.2f}] {f['texto_original']}")
    print(f"\nGerado: {pasta / 'frases.json'}")
    print("Próximo passo: preencher 'traducoes' de cada frase (um texto por "
          f"idioma) e rodar 'python dublagem.py sintetizar {pasta}'.")


def sintetizar_frase(
    texto: str, anterior: str, seguinte: str, voice_id: str,
    voice_settings: dict, config: Config,
) -> bytes:
    """TTS de uma frase, com contexto vizinho para prosódia contínua."""
    payload: dict = {
        "text": texto,
        "model_id": MODEL_ID,
        "voice_settings": voice_settings,
    }
    if anterior:
        payload["previous_text"] = anterior
    if seguinte:
        payload["next_text"] = seguinte

    for tentativa in range(1, 4):
        resp = requests.post(
            f"{API_BASE}/text-to-speech/{voice_id}",
            headers={**_headers(config), "Content-Type": "application/json"},
            json=payload,
            timeout=120,
        )
        if resp.status_code == 200:
            return resp.content
        if resp.status_code == 429 and tentativa < 3:
            time.sleep(3 * tentativa)
            continue
        raise RuntimeError(
            f"Erro do ElevenLabs (HTTP {resp.status_code}): {resp.text[:500]}"
        )
    raise RuntimeError("Não deveria chegar aqui")


def _voice_settings_idioma(dados: dict, idioma: str, args: argparse.Namespace) -> dict:
    settings = dict(dados.get("voice_settings") or VOICE_SETTINGS_PADRAO)
    settings.update(dados.get("voice_settings_por_idioma", {}).get(idioma, {}))
    if args.stability is not None:
        settings["stability"] = args.stability
    if args.similarity_boost is not None:
        settings["similarity_boost"] = args.similarity_boost
    return settings


def remontar_audio(pasta: Path, dados: dict, idioma: str) -> Path:
    """Concatena os segmentos do idioma com as pausas do vídeo original."""
    frases = dados["frases"]
    pasta_segs = pasta / "segmentos" / idioma

    # Um único arquivo de silêncio no tamanho da maior pausa; cada pausa vira
    # uma entrada com 'outpoint' no concat — evita um ffmpeg por pausa.
    gaps = [
        max(0.05, frases[i + 1]["inicio"] - f["fim"])
        for i, f in enumerate(frases[:-1])
    ]
    for antiga in pasta_segs.glob("pausa_*.mp3"):
        antiga.unlink()
    sil = pasta_segs / "silencio.mp3"
    if gaps:
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
             "-i", "anullsrc=r=44100:cl=mono", "-t", f"{max(gaps):.3f}",
             "-acodec", "libmp3lame", "-b:a", "192k", str(sil)],
            check=True,
        )

    linhas: list[str] = []
    for i, f in enumerate(frases):
        seg = pasta_segs / f"frase_{f['numero']}.mp3"
        linhas.append(f"file '{seg.resolve()}'")
        if i < len(frases) - 1:
            linhas.append(f"file '{sil.resolve()}'")
            linhas.append(f"outpoint {gaps[i]:.3f}")

    lista = pasta_segs / "concat.txt"
    lista.write_text("\n".join(linhas) + "\n")
    final = pasta / f"{slug(Path(dados['video']).stem)}_{idioma}.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-i", str(lista), "-acodec", "libmp3lame", "-b:a", "192k", str(final)],
        check=True,
    )

    dur = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(final)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    original = frases[-1]["fim"] - frases[0]["inicio"]
    print(f"Gerado: {final} ({float(dur):.1f}s; fala original ~{original:.1f}s)")
    return final


def comando_sintetizar(args: argparse.Namespace, config: Config) -> None:
    pasta = Path(args.pasta).expanduser()
    dados = carregar_dados(pasta)
    frases = dados["frases"]

    idiomas = _parse_idiomas(args.idiomas) if args.idiomas else list(dados["idiomas"])
    for idioma in idiomas:
        if idioma not in dados["idiomas"]:
            dados["idiomas"].append(idioma)

    faltando = [
        f"frase {f['numero']} ({IDIOMAS_SUPORTADOS[idioma]})"
        for f in frases
        for idioma in idiomas
        if not f["traducoes"].setdefault(idioma, "").strip()
    ]
    _salvar_frases_json(pasta, dados)  # persiste chaves novas p/ preencher
    if faltando:
        raise SystemExit(
            "Traduções faltando no frases.json: " + ", ".join(faltando)
        )

    apenas = (
        {int(n) for n in args.apenas_frases.split(",")}
        if args.apenas_frases
        else None
    )
    voice_id = dados.get("voice_id") or VOICE_ID_PADRAO
    if not voice_id:
        raise SystemExit(
            "Nenhuma voz definida: preencha ELEVENLABS_VOICE_ID_DUBLAGEM (ou "
            "ELEVENLABS_VOICE_ID) no .env, ou \"voice_id\" no frases.json."
        )

    # Monta a lista do que precisa ser sintetizado (todos os idiomas de uma
    # vez) e dispara em paralelo — mesmo padrão do main.py. O limite de
    # requisições simultâneas depende do plano do ElevenLabs; ajuste com
    # ELEVENLABS_CONCORRENCIA no .env se aparecerem erros 429.
    tarefas: list[tuple[str, int, dict, Path, dict]] = []
    for idioma in idiomas:
        voice_settings = _voice_settings_idioma(dados, idioma, args)
        if args.stability is not None or args.similarity_boost is not None:
            dados.setdefault("voice_settings_por_idioma", {})[idioma] = voice_settings

        pasta_segs = pasta / "segmentos" / idioma
        pasta_segs.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(frases):
            seg = pasta_segs / f"frase_{f['numero']}.mp3"
            refazer = apenas is not None and f["numero"] in apenas
            if seg.exists() and not refazer:
                continue
            tarefas.append((idioma, i, f, seg, voice_settings))

    if tarefas:
        workers = max(1, int(os.environ.get("ELEVENLABS_CONCORRENCIA", "4")))
        print(f"Sintetizando {len(tarefas)} frase(s) em paralelo "
              f"({min(workers, len(tarefas))} por vez)...")
        falhas: list[str] = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futuros = {}
            for idioma, i, f, seg, voice_settings in tarefas:
                anterior = frases[i - 1]["traducoes"][idioma] if i > 0 else ""
                seguinte = (
                    frases[i + 1]["traducoes"][idioma] if i < len(frases) - 1 else ""
                )
                futuro = pool.submit(
                    sintetizar_frase, f["traducoes"][idioma], anterior, seguinte,
                    voice_id, voice_settings, config,
                )
                futuros[futuro] = (idioma, f, seg)
            for futuro in as_completed(futuros):
                idioma, f, seg = futuros[futuro]
                try:
                    seg.write_bytes(futuro.result())
                    print(f"  ✅ {IDIOMAS_SUPORTADOS[idioma]} — frase {f['numero']}")
                except Exception as e:  # noqa: BLE001 — seguimos com as demais
                    falhas.append(f"frase {f['numero']} ({IDIOMAS_SUPORTADOS[idioma]})")
                    print(f"  ⚠️  {IDIOMAS_SUPORTADOS[idioma]} — "
                          f"frase {f['numero']}: {e}")
        if falhas:
            raise SystemExit(
                "Falhas na síntese: " + ", ".join(falhas)
                + ". Rode o mesmo comando de novo — só as frases que faltam "
                "serão sintetizadas."
            )
    else:
        print("Nenhuma frase nova para sintetizar (segmentos reaproveitados).")

    for idioma in idiomas:
        print(f"\n== {IDIOMAS_SUPORTADOS[idioma]} ==")
        remontar_audio(pasta, dados, idioma)

    _salvar_frases_json(pasta, dados)
    html = gerar_revisao(pasta, dados)
    print(f"\nPágina de revisão: {html}")
    abrir_arquivo(html)


CSS_DUBLAGEM = """
    .idioma-titulo {
      font-family: 'Sora', sans-serif; font-size: 1.25rem; font-weight: 700;
      color: var(--text-primary); margin: 40px 0 14px;
      padding-bottom: 8px; border-bottom: 1px solid var(--border);
    }
    .rev-original { color: var(--text-muted); font-size: 0.92rem; margin-bottom: 14px; }
    .audio-final { border-left: 3px solid var(--teal); }
"""

INSTRUCOES_DUBLAGEM = """    <div class="como-card">
      <h3>Como revisar (responda no chat do Claude)</h3>
      <ul>
        <li>▶︎ Ouça o áudio final de cada idioma e depois as frases uma a uma, conferindo com a tradução.</li>
        <li><code>aprovado</code> ou <code>ok</code> — tudo certo, os mp3 finais estão prontos.</li>
        <li><code>frase 3 do italiano: a palavra "X" saiu errada</code> — corrigimos a tradução e refazemos só ela.</li>
        <li><code>espanhol: voz mais estável</code> / <code>com mais emoção</code> — ajustamos a voz e refazemos.</li>
        <li><code>frase 2 do inglês ficou sem energia</code> — refazemos essa frase com outro ajuste de voz.</li>
      </ul>
    </div>
"""


def _cartao_frase(f: dict, idioma: str, audio_rel: str | None) -> str:
    if audio_rel:
        player = f'      <audio controls preload="metadata" src="{escape(audio_rel)}"></audio>\n'
        status = ""
    else:
        player = ""
        status = '        <span class="rev-sem-audio">sem áudio ainda</span>\n'

    traducao = f["traducoes"].get(idioma, "") or "(sem tradução ainda)"
    return f"""    <section class="rev-card">
      <div class="rev-head">
        <span class="r-num">{f['numero']}</span>
        <span class="r-sum-text">
          <span class="r-name">Frase {f['numero']}</span>
          <span class="r-format">{f['inicio']:.2f}s – {f['fim']:.2f}s do vídeo original</span>
        </span>
{status}      </div>
{player}      <div class="part-label">Original (pt-BR)</div>
      <p class="rev-texto rev-original">{escape(f['texto_original'])}</p>
      <div class="part-label">Tradução sintetizada — {escape(IDIOMAS_SUPORTADOS[idioma])}</div>
      <p class="rev-texto">{escape(traducao)}</p>
    </section>"""


def gerar_revisao(pasta: Path, dados: dict) -> Path:
    """Gera a revisao.html da dublagem: players por frase e por idioma."""
    nome_video = Path(dados["video"]).stem

    secoes: list[str] = []
    for idioma in dados["idiomas"]:
        nome_idioma = IDIOMAS_SUPORTADOS.get(idioma, idioma)
        blocos = [f'    <h2 class="idioma-titulo">{escape(nome_idioma)}</h2>']

        final_rel = f"{slug(nome_video)}_{idioma}.mp3"
        if (pasta / final_rel).exists():
            blocos.append(f"""    <section class="rev-card audio-final">
      <div class="part-label">Áudio final remontado — {escape(nome_idioma)}</div>
      <audio controls preload="metadata" src="{escape(final_rel)}"></audio>
    </section>""")

        for f in dados["frases"]:
            seg_rel = f"segmentos/{idioma}/frase_{f['numero']}.mp3"
            audio_rel = seg_rel if (pasta / seg_rel).exists() else None
            blocos.append(_cartao_frase(f, idioma, audio_rel))
        secoes.append("\n\n".join(blocos))

    logo_uri = _logo_data_uri()
    logo_html = (
        f'      <img class="logo" src="{logo_uri}" alt="HypeCut">\n' if logo_uri else ""
    )
    corpo = "\n\n".join(secoes)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(nome_video)} — Revisão de dublagem</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet" media="print" onload="this.media='all'">
  <noscript><link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=Inter:wght@400;500;600&family=Fraunces:ital,wght@1,400;1,600&display=swap" rel="stylesheet"></noscript>
  <style>{CSS}{CSS_REVISAO}{CSS_DUBLAGEM}  </style>
</head>
<body>
  <div class="wrap">

    <header class="header">
{logo_html}      <div class="kicker">Revisão de dublagem</div>
      <h1 class="title">{escape(nome_video)}<br><span>Conferência dos áudios</span></h1>
      <p class="subtitle">Material interno — ouça cada frase acompanhando a tradução ao lado.</p>
    </header>

{INSTRUCOES_DUBLAGEM}
{corpo}

    <footer class="footer">
      <p>Página de revisão interna — não enviar ao cliente.</p>
      <p>Produzido por HypeCut</p>
    </footer>

  </div>
</body>
</html>"""

    destino = pasta / "revisao.html"
    destino.write_text(html, encoding="utf-8")
    return destino


def comando_revisao(args: argparse.Namespace, config: Config) -> None:
    pasta = Path(args.pasta).expanduser()
    dados = carregar_dados(pasta)
    html = gerar_revisao(pasta, dados)
    print(f"Página de revisão: {html}")
    abrir_arquivo(html)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="comando", required=True)

    p_ext = sub.add_parser("extrair", help="vídeo → voz isolada + frases.json")
    p_ext.add_argument("video", help="caminho do vídeo (.mp4 etc.)")
    p_ext.add_argument("--pasta", help="pasta de saída (padrão: dublagens/<nome>_<data>)")
    p_ext.add_argument(
        "--idiomas", default=IDIOMA_PADRAO,
        help="idiomas de destino separados por vírgula: en, it, es "
             f"(padrão: {IDIOMA_PADRAO})",
    )

    p_sin = sub.add_parser("sintetizar", help="frases.json traduzido → áudios finais + revisão")
    p_sin.add_argument("pasta", help="pasta da dublagem (com frases.json)")
    p_sin.add_argument(
        "--idiomas",
        help="sintetizar só estes idiomas, ex.: it,es (padrão: todos do frases.json)",
    )
    p_sin.add_argument(
        "--apenas-frases",
        help="refazer só estas frases, ex.: 2,5 (as demais são reaproveitadas)",
    )
    p_sin.add_argument(
        "--stability", type=float,
        help="estabilidade da voz de 0 a 1 (maior = mais estável); fica salvo por idioma",
    )
    p_sin.add_argument(
        "--similarity-boost", type=float,
        help="fidelidade à voz original de 0 a 1; fica salvo por idioma",
    )

    p_rev = sub.add_parser("revisao", help="regenera e abre a página de revisão")
    p_rev.add_argument("pasta", help="pasta da dublagem (com frases.json)")

    args = parser.parse_args()
    config = Config.carregar(exigir_anthropic=False)

    comandos = {
        "extrair": comando_extrair,
        "sintetizar": comando_sintetizar,
        "revisao": comando_revisao,
    }
    comandos[args.comando](args, config)


if __name__ == "__main__":
    main()
