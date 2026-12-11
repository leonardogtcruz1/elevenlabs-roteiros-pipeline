"""Pipeline Hyperformance — Claude Code -> ElevenLabs -> HTML de extensão.

Costura as 5 etapas da documentação:
  Etapa 2  Geração dos roteiros (Claude)
  Etapa 3  Revisão e aprovação  (MANUAL — pausa)
  Etapa 4  Síntese de voz       (ElevenLabs) + verificação interativa (MANUAL):
           o editor ouve o áudio e pode aprovar, reouvir, editar o texto e
           refazer, ajustar a voz e refazer, ou pular o roteiro.
  Etapa 5  HTML de extensão

Uso:
  python main.py --briefing briefing.json
  python main.py --briefing briefing.json --sem-pausa        # automação total
  python main.py --roteiros-json entregas/.../roteiros.json  # pula a geração
  python main.py --briefing briefing.json --sem-audio        # sem ElevenLabs
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from audio import VOICE_SETTINGS_PADRAO, abrir_arquivo, sintetizar
from config import Config
from html_export import gerar_html, salvar_html
from revisao import gerar_revisao
from roteiros import carregar_briefing, gerar_roteiros
from schemas import PacoteRoteiros


def _slug(texto: str) -> str:
    from audio import slug

    return slug(texto)


def pasta_entrega(raiz: Path, briefing: dict) -> Path:
    nome = f"{_slug(briefing.get('cliente', 'cliente'))}_{_slug(briefing.get('produto', 'produto'))}_{_slug(briefing.get('data', 'data'))}"
    return raiz / nome


def confirmar(mensagem: str, sem_pausa: bool) -> bool:
    if sem_pausa:
        print(f"  [--sem-pausa] {mensagem} -> assumindo SIM")
        return True
    resposta = input(f"  {mensagem} [s/N] ").strip().lower()
    return resposta in ("s", "sim", "y", "yes")


def imprimir_resumo(pacote: PacoteRoteiros) -> None:
    print("\n  Roteiros gerados:")
    for r in pacote.roteiros:
        titulo = r.headlines[0] if r.headlines else f"Roteiro {r.numero}"
        print(f"   {r.numero}. [{r.gancho_arquetipo}] {titulo} "
              f"({r.duracao_estimada_seg}s, {r.formato})")


def etapa_geracao(args, config: Config, briefing: dict, pasta: Path) -> PacoteRoteiros:
    if args.roteiros_json:
        print(f"[Etapa 2] Carregando roteiros existentes: {args.roteiros_json}")
        dados = json.loads(Path(args.roteiros_json).read_text(encoding="utf-8"))
        return PacoteRoteiros.model_validate(dados)

    print("[Etapa 2] Gerando roteiros no Claude...")
    pacote = gerar_roteiros(briefing, config)

    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / "roteiros.json"
    destino.write_text(
        json.dumps(pacote.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"  Salvo em: {destino}")
    return pacote


def etapa_revisao(args, pacote: PacoteRoteiros, pasta: Path) -> PacoteRoteiros:
    print("\n[Etapa 3] Revisão e aprovação (manual)")
    imprimir_resumo(pacote)
    print(f"\n  Revise/edite o arquivo se necessário: {pasta / 'roteiros.json'}")

    if confirmar("Aprovar e seguir para o ElevenLabs?", args.sem_pausa):
        return pacote

    if args.sem_pausa:
        return pacote

    # Permite recarregar após edição manual do JSON
    if confirmar("Você editou o roteiros.json e quer recarregar?", args.sem_pausa):
        dados = json.loads((pasta / "roteiros.json").read_text(encoding="utf-8"))
        pacote = PacoteRoteiros.model_validate(dados)
        print("  Roteiros recarregados.")
        return pacote

    print("  Revisão não aprovada. Encerrando antes da síntese de voz.")
    sys.exit(0)


def recarregar_roteiro(caminho_json: str | Path, numero: int):
    """Relê o roteiros.json e devolve o roteiro de número informado (ou None)."""
    try:
        dados = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
        pacote = PacoteRoteiros.model_validate(dados)
    except Exception as e:  # noqa: BLE001 — JSON pode estar com erro de edição
        print(f"  ⚠️  Não consegui ler {caminho_json}: {e}")
        return None
    for r in pacote.roteiros:
        if r.numero == numero:
            return r
    print(f"  ⚠️  Roteiro {numero} não encontrado em {caminho_json}.")
    return None


def perguntar_voice_settings(atual: dict) -> dict:
    """Pergunta novos valores de stability/similarity_boost (ENTER mantém)."""
    novo = dict(atual)
    for campo in ("stability", "similarity_boost"):
        bruto = input(
            f"  {campo} (atual {atual[campo]}, 0.0–1.0, ENTER mantém): "
        ).strip().replace(",", ".")
        if not bruto:
            continue
        try:
            valor = float(bruto)
        except ValueError:
            print("  valor inválido — mantendo o atual.")
            continue
        novo[campo] = min(max(valor, 0.0), 1.0)
    print(f"  ↻ Voz ajustada: {novo}")
    return novo


def parse_filtro_roteiros(bruto: str | None) -> set[int] | None:
    """Converte '1,4,5' em {1, 4, 5}. None ou vazio => sem filtro (todos)."""
    if not bruto:
        return None
    numeros = set()
    for parte in bruto.split(","):
        parte = parte.strip()
        if parte.isdigit():
            numeros.add(int(parte))
    return numeros or None


def montar_voice_override(stability, similarity_boost) -> dict | None:
    """Monta um voice_settings só com os campos passados via CLI (ou None)."""
    if stability is None and similarity_boost is None:
        return None
    base = dict(VOICE_SETTINGS_PADRAO)
    if stability is not None:
        base["stability"] = min(max(stability, 0.0), 1.0)
    if similarity_boost is not None:
        base["similarity_boost"] = min(max(similarity_boost, 0.0), 1.0)
    return base


def escanear_audios(pacote: PacoteRoteiros, pasta: Path) -> dict[int, str]:
    """Mapeia número do roteiro -> caminho relativo do .mp3 já existente na pasta."""
    audios: dict[int, str] = {}
    pasta_audios = pasta / "audios"
    for r in pacote.roteiros:
        matches = sorted(pasta_audios.glob(f"*roteiro{r.numero}_*.mp3"))
        if matches:
            audios[r.numero] = matches[0].relative_to(pasta).as_posix()
    return audios


def sintetizar_em_paralelo(config: Config, roteiros, briefing: dict, pasta: Path,
                           pasta_audios: Path,
                           voice_override: dict | None) -> dict[int, str]:
    """Sintetiza vários roteiros ao mesmo tempo (caminho --sem-pausa).

    O limite de requisições simultâneas depende do plano do ElevenLabs;
    ajuste com ELEVENLABS_CONCORRENCIA no .env se aparecerem erros 429.
    """
    audios: dict[int, str] = {}
    workers = max(1, int(os.environ.get("ELEVENLABS_CONCORRENCIA", "4")))
    voice_settings = dict(voice_override or VOICE_SETTINGS_PADRAO)

    print(f"  Sintetizando {len(roteiros)} roteiro(s) em paralelo "
          f"({min(workers, len(roteiros))} por vez)...")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futuros = {
            pool.submit(
                sintetizar, r, briefing, config, pasta_audios,
                voice_settings=dict(voice_settings),
            ): r
            for r in roteiros
        }
        for futuro in as_completed(futuros):
            r = futuros[futuro]
            try:
                caminho = futuro.result()
            except Exception as e:  # noqa: BLE001 — seguimos com os demais
                print(f"  ⚠️  Falha no roteiro {r.numero}: {e}")
                continue
            audios[r.numero] = caminho.relative_to(pasta).as_posix()
            print(f"  ✅ Roteiro {r.numero}: {caminho.name}")

    return audios


def etapa_audio(args, config: Config, pacote: PacoteRoteiros, briefing: dict,
                pasta: Path, caminho_json: str | Path,
                filtro: set[int] | None = None,
                voice_override: dict | None = None) -> dict[int, str]:
    audios: dict[int, str] = {}
    if args.sem_audio:
        print("\n[Etapa 4] Pulada (--sem-audio).")
        return audios

    print("\n[Etapa 4] Síntese de voz no ElevenLabs + verificação")
    if filtro is not None:
        print(f"  (apenas roteiros {sorted(filtro)})")
    pasta_audios = pasta / "audios"

    # Automação total: sem verificação interativa, dá para sintetizar tudo
    # de uma vez em paralelo — bem mais rápido que um áudio por vez.
    if args.sem_pausa:
        alvos = [r for r in pacote.roteiros
                 if filtro is None or r.numero in filtro]
        return sintetizar_em_paralelo(
            config, alvos, briefing, pasta, pasta_audios, voice_override
        )

    for r in pacote.roteiros:
        if filtro is not None and r.numero not in filtro:
            continue
        voice_settings = dict(voice_override or VOICE_SETTINGS_PADRAO)
        aprovado = False
        pular = False

        while not aprovado and not pular:
            rotulo = r.nome or f"Roteiro {r.numero}"
            print(f"\n  Roteiro {r.numero} — {rotulo}: sintetizando...")
            try:
                caminho = sintetizar(
                    r, briefing, config, pasta_audios, voice_settings=voice_settings
                )
            except Exception as e:  # noqa: BLE001 — seguimos com os demais
                print(f"  ⚠️  Falha no roteiro {r.numero}: {e}")
                break

            rel = caminho.relative_to(pasta).as_posix()
            print(f"  ✅ {caminho.name}")

            # Verificação word-by-word (manual) — regra de ouro do ElevenLabs.
            abrir_arquivo(caminho)
            print("  ▶︎  Abri o áudio. Ouça palavra por palavra comparando com o texto.")

            refazer = False
            while not refazer:
                print(
                    "     [a] aprovar   [o] ouvir de novo   "
                    "[e] editar texto e refazer\n"
                    "     [v] ajustar voz e refazer   [p] pular (não incluir)"
                )
                acao = input("  Ação? ").strip().lower()

                if acao in ("a", "aprovar", "s", "sim"):
                    audios[r.numero] = rel
                    aprovado = True
                    break
                elif acao in ("o", "ouvir"):
                    abrir_arquivo(caminho)
                elif acao in ("e", "editar"):
                    print(f"  Abrindo {caminho_json} para edição...")
                    abrir_arquivo(Path(caminho_json))
                    input(
                        f"  Edite o 'texto_elevenlabs' do roteiro {r.numero}, "
                        "salve o arquivo e pressione ENTER para refazer o áudio... "
                    )
                    novo = recarregar_roteiro(caminho_json, r.numero)
                    if novo is not None:
                        r.texto_elevenlabs = novo.texto_elevenlabs
                        r.nome = novo.nome
                        print("  ↻ Texto recarregado do JSON.")
                    refazer = True
                elif acao in ("v", "voz"):
                    voice_settings = perguntar_voice_settings(voice_settings)
                    refazer = True
                elif acao in ("p", "pular"):
                    print("  ↪︎ Roteiro pulado — não entra no material.")
                    pular = True
                    break
                else:
                    print("  Opção inválida. Use a / o / e / v / p.")

    return audios


def gerar_pagina_revisao(pacote: PacoteRoteiros, briefing: dict,
                         pasta: Path) -> Path:
    """Gera/atualiza a revisao.html com TODOS os áudios já presentes na pasta."""
    audios = escanear_audios(pacote, pasta)
    destino = salvar_html(gerar_revisao(pacote, briefing, audios), pasta / "revisao.html")
    print(f"  📋 Página de revisão: {destino}")
    return destino


def etapa_html(pacote: PacoteRoteiros, briefing: dict, audios: dict[int, str],
               pasta: Path) -> Path:
    print("\n[Etapa 5] Gerando HTML de extensão...")
    nome = pasta.name + ".html"
    html = gerar_html(pacote, briefing, audios)
    destino = salvar_html(html, pasta / nome)
    print(f"  Salvo em: {destino}")
    return destino


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline de roteiros Hyperformance")
    parser.add_argument("--briefing", default="briefing.json",
                        help="Caminho do briefing JSON (padrão: briefing.json)")
    parser.add_argument("--saida", default="entregas",
                        help="Pasta raiz de saída (padrão: entregas/)")
    parser.add_argument("--roteiros-json", default=None,
                        help="Carrega roteiros já gerados/aprovados e pula a Etapa 2")
    parser.add_argument("--sem-audio", action="store_true",
                        help="Pula a síntese de voz (Etapa 4)")
    parser.add_argument("--sem-pausa", action="store_true",
                        help="Não faz perguntas — assume aprovação (automação total)")
    parser.add_argument("--sem-html", action="store_true",
                        help="Pula a geração do HTML (Etapa 5) — útil para sintetizar "
                        "os áudios e verificar antes de fechar o material")
    parser.add_argument("--apenas-html", action="store_true",
                        help="Só gera o HTML (Etapa 5) a partir dos áudios já existentes "
                        "na pasta de entrega; pula geração, revisão e síntese")
    parser.add_argument("--apenas-revisao", action="store_true",
                        help="Só (re)gera a revisao.html a partir dos áudios já existentes "
                        "e abre no navegador — para o editor conferir os áudios")
    parser.add_argument("--apenas-roteiros", default=None,
                        help="Sintetiza/verifica só os roteiros indicados (ex.: '3' ou "
                        "'1,4,5'). Útil para refazer um áudio corrigido")
    parser.add_argument("--stability", type=float, default=None,
                        help="Sobrescreve a estabilidade da voz (0.0–1.0) na síntese")
    parser.add_argument("--similarity-boost", type=float, default=None,
                        help="Sobrescreve o similarity_boost da voz (0.0–1.0) na síntese")
    args = parser.parse_args()

    caminho_briefing = args.briefing
    if not Path(caminho_briefing).exists() and Path("briefing.exemplo.json").exists():
        print(f"  '{caminho_briefing}' não encontrado — usando briefing.exemplo.json")
        caminho_briefing = "briefing.exemplo.json"

    briefing = carregar_briefing(caminho_briefing)
    config = Config.carregar(
        exigir_elevenlabs=(not args.sem_audio and not args.apenas_html
                           and not args.apenas_revisao),
        exigir_anthropic=(not args.roteiros_json and not args.apenas_html
                          and not args.apenas_revisao),
    )
    pasta = pasta_entrega(Path(args.saida), briefing)

    # Arquivo-fonte dos roteiros — usado na verificação para reeditar e refazer.
    caminho_json = args.roteiros_json or str(pasta / "roteiros.json")

    # Atalho: só (re)gerar a página de revisão e abrir para o editor.
    if args.apenas_revisao:
        dados = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
        pacote = PacoteRoteiros.model_validate(dados)
        destino = gerar_pagina_revisao(pacote, briefing, pasta)
        abrir_arquivo(destino)
        return

    # Atalho: só remontar o HTML a partir dos áudios já existentes na pasta.
    if args.apenas_html:
        dados = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
        pacote = PacoteRoteiros.model_validate(dados)
        audios = escanear_audios(pacote, pasta)
        print(f"  Áudios encontrados na pasta: {sorted(audios)}")
        etapa_html(pacote, briefing, audios, pasta)
        print(f"\n✅ HTML gerado. Material em: {pasta}")
        return

    filtro = parse_filtro_roteiros(args.apenas_roteiros)
    voice_override = montar_voice_override(args.stability, args.similarity_boost)

    pacote = etapa_geracao(args, config, briefing, pasta)
    pacote = etapa_revisao(args, pacote, pasta)
    audios = etapa_audio(
        args, config, pacote, briefing, pasta, caminho_json, filtro, voice_override
    )

    # Sempre que houver síntese, atualiza a página de revisão para o editor.
    if not args.sem_audio:
        gerar_pagina_revisao(pacote, briefing, pasta)

    if args.sem_html:
        print("\n[Etapa 5] Pulada (--sem-html).")
    else:
        etapa_html(pacote, briefing, audios, pasta)

    print(f"\n✅ Pronto. Material em: {pasta}")
    print("   Confira o checklist final (seção 7 da documentação) antes de entregar.")


if __name__ == "__main__":
    main()
