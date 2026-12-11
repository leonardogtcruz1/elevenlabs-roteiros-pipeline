"""Etapa 4 — Síntese de voz no ElevenLabs.

Envia o texto_elevenlabs de cada roteiro para a API do ElevenLabs e salva o .mp3
com a nomenclatura padrão:
[cliente]_[produto]_roteiro[N]_[nome_do_roteiro]_[data].mp3
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import requests

from config import Config
from schemas import Roteiro

API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
OUTPUT_FORMAT = "mp3_44100_128"
VOICE_SETTINGS_PADRAO = {"stability": 0.5, "similarity_boost": 0.75}


def abrir_arquivo(caminho: Path) -> None:
    """Abre um arquivo (áudio ou texto) no app padrão do sistema, sem travar."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", str(caminho)], check=False)
        elif sys.platform.startswith("linux"):
            subprocess.run(["xdg-open", str(caminho)], check=False)
        elif sys.platform.startswith("win"):
            os.startfile(str(caminho))  # type: ignore[attr-defined]
    except Exception as e:  # noqa: BLE001 — abrir é best-effort
        print(f"  (não consegui abrir {caminho.name} automaticamente: {e})")


def slug(texto: str) -> str:
    """Normaliza para nome de arquivo: minúsculas, sem acento, com underscore."""
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "_", texto).strip("_").lower()
    return texto or "sem_nome"


def nome_arquivo(
    cliente: str, produto: str, numero: int, data: str, nome: str = ""
) -> str:
    partes = [slug(cliente), slug(produto), f"roteiro{numero}"]
    if nome.strip():
        partes.append(slug(nome))
    partes.append(slug(data))
    return "_".join(partes) + ".mp3"


def sintetizar(
    roteiro: Roteiro,
    briefing: dict,
    config: Config,
    pasta_saida: Path,
    voice_id: str | None = None,
    voice_settings: dict | None = None,
) -> Path:
    voice = voice_id or briefing.get("voice_id") or config.elevenlabs_voice_id
    if not voice:
        raise SystemExit(
            "Nenhum voice_id definido. Preencha ELEVENLABS_VOICE_ID no .env ou "
            "'voice_id' no briefing.json."
        )

    url = f"{API_BASE}/{voice}"
    headers = {
        "xi-api-key": config.elevenlabs_api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "text": roteiro.texto_elevenlabs,
        "model_id": config.elevenlabs_model_id,
        "voice_settings": voice_settings or dict(VOICE_SETTINGS_PADRAO),
    }

    # Em paralelo o ElevenLabs pode devolver 429 (limite de requisições
    # simultâneas do plano) — espera e tenta de novo em vez de falhar.
    for tentativa in range(1, 4):
        resp = requests.post(
            url,
            headers=headers,
            params={"output_format": OUTPUT_FORMAT},
            json=payload,
            timeout=120,
        )
        if resp.status_code == 200:
            break
        if resp.status_code == 429 and tentativa < 3:
            time.sleep(3 * tentativa)
            continue
        raise RuntimeError(
            f"Erro do ElevenLabs (HTTP {resp.status_code}) no roteiro "
            f"{roteiro.numero}: {resp.text[:500]}"
        )

    pasta_saida.mkdir(parents=True, exist_ok=True)
    destino = pasta_saida / nome_arquivo(
        briefing.get("cliente", "cliente"),
        briefing.get("produto", "produto"),
        roteiro.numero,
        briefing.get("data", "data"),
        roteiro.nome,
    )
    destino.write_bytes(resp.content)
    return destino
