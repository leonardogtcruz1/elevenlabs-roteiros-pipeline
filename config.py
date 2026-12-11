"""Configuração e carregamento de chaves (.env) para o pipeline Hyperformance."""

from __future__ import annotations

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv é opcional; as variáveis podem vir do ambiente
    pass


MODELO_CLAUDE = "claude-opus-4-8"


@dataclass
class Config:
    anthropic_api_key: str
    elevenlabs_api_key: str
    elevenlabs_voice_id: str
    elevenlabs_model_id: str

    @classmethod
    def carregar(
        cls, exigir_elevenlabs: bool = True, exigir_anthropic: bool = True
    ) -> "Config":
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        eleven_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
        voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
        model_id = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2").strip()

        faltando = []
        if exigir_anthropic and not anthropic_key:
            faltando.append("ANTHROPIC_API_KEY")
        if exigir_elevenlabs and not eleven_key:
            faltando.append("ELEVENLABS_API_KEY")

        if faltando:
            raise SystemExit(
                "Chaves ausentes: "
                + ", ".join(faltando)
                + ".\nCopie .env.example para .env e preencha as chaves "
                "(cp .env.example .env)."
            )

        return cls(
            anthropic_api_key=anthropic_key,
            elevenlabs_api_key=eleven_key,
            elevenlabs_voice_id=voice_id,
            elevenlabs_model_id=model_id,
        )
