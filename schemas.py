"""Estrutura de saída dos roteiros — espelha a Etapa 2 (seção 3.1) da documentação.

Os campos foram alinhados ao padrão visual oficial Hyperformance/HypeCut
(a referência visual fica em `docs/`, fora do Git): conceito de campanha, headlines
globais, e por roteiro um nome curto + descrição de formato, além da narração
segmentada em hook / desenvolvimento / final / CTA.
"""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class Cena(BaseModel):
    """Uma cena do desenvolvimento: indicação de imagem + narração correspondente."""

    imagem: str = Field(description="Descrição da imagem — SOMENTE aplicação do produto.")
    narracao: str = Field(description="Texto narrado nesta cena.")


class Roteiro(BaseModel):
    numero: int = Field(description="Número sequencial do roteiro, começando em 1.")
    nome: str = Field(
        default="",
        description="Título curto e marcante do roteiro (2 a 4 palavras), no espírito do "
        "conceito da campanha. Ex.: 'A Grande Defesa', 'A Convocação'.",
    )
    formato_descricao: str = Field(
        default="",
        description="Descrição curta do formato/mecânica em uma linha, estilo "
        "'Narração ao vivo · suspense de jogo decisivo'.",
    )
    headlines: List[str] = Field(
        default_factory=list,
        description="2 a 3 opções de headline associadas a este roteiro.",
    )
    gancho_arquetipo: str = Field(
        description="Arquétipo de gancho viral (Kallaway) usado: Mágico, Contrário, "
        "Rivalidade, Reveal, etc."
    )
    gancho_justificativa: str = Field(
        description="Por que esse arquétipo foi escolhido para este roteiro."
    )
    hook_imagem: str = Field(description="Imagem de abertura (0-3s) — só aplicação do produto.")
    hook_narracao: str = Field(description="Narração de abertura (0-3s).")
    desenvolvimento: List[Cena] = Field(
        description="Corpo do roteiro: lista de cenas com imagem + narração."
    )
    final: str = Field(description="Fechamento da narrativa antes do CTA.")
    cta: str = Field(description="Chamada para ação clara e objetiva.")
    duracao_estimada_seg: int = Field(description="Duração estimada em segundos.")
    formato: str = Field(description="Formato do vídeo: vertical ou horizontal.")
    texto_elevenlabs: str = Field(
        description="APENAS a narração corrida (hook + desenvolvimento + final + CTA), "
        "sem indicações de imagem, sem colchetes, sem direções. É o texto que vai "
        "direto para a síntese de voz."
    )


class PacoteRoteiros(BaseModel):
    conceito: str = Field(
        default="",
        description="Conceito criativo único que costura o pacote, com 1 emoji no início. "
        "Ex.: '⚽ O paredão da proteção'. Aparece no header e no rodapé.",
    )
    titulo_destaque: str = Field(
        default="Roteiros Virais",
        description="Segunda linha do título, destacada em dourado no header. "
        "Padrão: 'Roteiros Virais'.",
    )
    subtitulo: str = Field(
        default="",
        description="Uma frase de apresentação do pacote, dirigida ao cliente final. "
        "Ex.: 'O universo da campanha aplicado em 3 ângulos virais...'.",
    )
    headlines: List[str] = Field(
        default_factory=list,
        description="Headlines globais sugeridas para o pacote (3 a 5), numeradas no card "
        "do topo. São as melhores manchetes, podendo vir dos roteiros.",
    )
    roteiros: List[Roteiro]
