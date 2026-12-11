# Automação ElevenLabs — roteiros → narração → HTML de entrega

Pipeline em Python que transforma o briefing de um produto em **roteiros de vídeo
curto**, **narração em áudio** (ElevenLabs) e uma **página HTML de entrega** pronta
para o editor de vídeo. Inclui também um fluxo de **dublagem de vídeos** para
outros idiomas mantendo a mesma voz.

Foi feito para o dia a dia de uma produtora de vídeo: quem opera é um editor, não
um dev. Por isso o projeto roda tanto pelo terminal quanto conduzido pelo
[Claude Code](https://claude.com/claude-code), com o editor aprovando cada etapa
em linguagem natural no chat.

## O que ele faz

| Etapa | O que acontece | Automação |
|---|---|---|
| 1. Briefing | Dados do produto, campanha, público e tom em um `briefing.json` | Manual |
| 2. Roteiros | Gera N roteiros estruturados (gancho, desenvolvimento, final, CTA, headlines) | Automática |
| 3. Revisão | Aprovação dos roteiros antes de gastar créditos de voz | Pausa humana |
| 4. Áudio | Sintetiza a narração de cada roteiro em `.mp3` no ElevenLabs | Automática, com conferência humana |
| 5. HTML | Monta a página de entrega com roteiros e players de áudio | Automática |

As pausas das etapas 3 e 4 são propositais: texto e áudio passam por uma pessoa
antes de seguir. Com `--sem-pausa` o pipeline roda de ponta a ponta sem perguntar.

Além do pipeline principal:

- **Página de revisão** (`revisao.html`): player de cada áudio ao lado do texto
  narrado, para conferir palavra por palavra.
- **Dublagem** (`dublagem.py`): extrai a fala de um vídeo, isola a voz do ruído,
  transcreve com timestamps, e ressintetiza frase a frase em inglês, italiano ou
  espanhol, remontando o áudio com as pausas do vídeo original.

## Requisitos

- Python 3.10 ou mais recente
- Conta no [ElevenLabs](https://elevenlabs.io/) com uma chave de API e uma voz
- `ffmpeg` instalado (só para a dublagem)
- Chave da API da Anthropic (opcional, só para gerar roteiros pela API)

## Instalação

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Preencha o `.env`:

| Variável | Para que serve |
|---|---|
| `ELEVENLABS_API_KEY` | Obrigatória para gerar áudio |
| `ELEVENLABS_VOICE_ID` | Voz padrão da narração (pode ser sobrescrita no `briefing.json`) |
| `ELEVENLABS_VOICE_ID_DUBLAGEM` | Voz da dublagem; se vazia, usa `ELEVENLABS_VOICE_ID` |
| `ELEVENLABS_MODEL_ID` | Modelo de voz; o padrão `eleven_multilingual_v2` cobre PT-BR |
| `ELEVENLABS_CONCORRENCIA` | Quantos áudios sintetizar em paralelo; reduza se aparecer erro 429 |
| `ANTHROPIC_API_KEY` | Só no caminho A (roteiros gerados pela API) |

## Dois caminhos para os roteiros

- **Caminho A, via API da Anthropic:** o próprio script gera os roteiros a partir
  do briefing. Precisa de `ANTHROPIC_API_KEY`.
- **Caminho B, roteiros em JSON:** os roteiros são escritos fora do script (por
  exemplo, pelo Claude Code) em um `roteiros.json` no formato de `schemas.py`, e o
  pipeline só consome o arquivo. Não usa a API da Anthropic.

## Uso pelo terminal

Monte o `briefing.json` na raiz a partir do `briefing.exemplo.json`. Os materiais
de apoio (briefing do cliente, fichas técnicas, referências) ficam em `input/` e
não são versionados.

```bash
# Caminho A: gera roteiros, áudios e HTML
python main.py --briefing briefing.json

# Caminho B: usa roteiros já escritos
python main.py --briefing briefing.json --roteiros-json entregas/<pasta>/roteiros.json
```

No modo interativo, a etapa 4 abre cada `.mp3` e oferece um menu por roteiro:
aprovar, ouvir de novo, editar o texto e refazer, ajustar a voz e refazer, ou
pular. Só os áudios aprovados entram no HTML.

### Opções

| Flag | Efeito |
|---|---|
| `--sem-pausa` | Automação total, sem perguntas; sintetiza em paralelo |
| `--sem-audio` | Só roteiros e HTML, sem ElevenLabs |
| `--sem-html` | Gera os áudios e a página de revisão, sem fechar o HTML |
| `--apenas-html` | Monta o HTML a partir dos `.mp3` que já existem |
| `--apenas-revisao` | Regenera e abre a `revisao.html` |
| `--apenas-roteiros "1,3"` | Sintetiza só os roteiros indicados |
| `--stability 0.6` | Sobrescreve a estabilidade da voz (0.0 a 1.0) |
| `--similarity-boost 0.8` | Sobrescreve o similarity boost da voz (0.0 a 1.0) |
| `--saida <pasta>` | Pasta raiz das entregas (padrão: `entregas`) |

Fluxo em três passos, útil para revisar antes de fechar:

```bash
python main.py --roteiros-json <J> --sem-pausa --sem-html                      # 1) só áudios
python main.py --roteiros-json <J> --sem-pausa --sem-html --apenas-roteiros 3  # refaz um roteiro
python main.py --roteiros-json <J> --apenas-html                               # 2) fecha o HTML
```

## Uso com o Claude Code

Abra o projeto no Claude Code e digite `/entrega`. O Claude conduz o fluxo
(briefing, roteiros, áudios, revisão, HTML) e o editor responde no chat com coisas
como "ok", "roteiro 2: palavra X errada" ou "voz mais estável no 1". As regras
desse fluxo estão em `CLAUDE.md` e o comando em `.claude/commands/entrega.md`.

## Dublagem de vídeos

```bash
# 1) Extrai o áudio, isola a voz, transcreve e cria o frases.json
python dublagem.py extrair video.mp4 --idiomas en,it,es

# 2) Depois de preencher as traduções no frases.json, sintetiza e abre a revisão
python dublagem.py sintetizar dublagens/<pasta> --idiomas it,es

# Refaz só as frases corrigidas de um idioma
python dublagem.py sintetizar dublagens/<pasta> --idiomas it --apenas-frases 2,5

# Só regenera e reabre a página de revisão
python dublagem.py revisao dublagens/<pasta>
```

O script sintetiza frase a frase com uma voz fixa em vez de usar o Dubbing
automático do ElevenLabs, porque nos testes o Dubbing clonava a voz a partir do
áudio enviado e o resultado saía com ruído e sotaque. Segmentos já sintetizados
são reaproveitados, então refazer uma frase não custa o vídeo inteiro.

A voz da dublagem vem de `ELEVENLABS_VOICE_ID_DUBLAGEM` no `.env` (se estiver
vazia, usa `ELEVENLABS_VOICE_ID`) e pode ser sobrescrita por `voice_id` no
`frases.json`.

## Estrutura de uma entrega

```
entregas/<cliente>_<produto>_<data>/
├── roteiros.json    # roteiros estruturados, editáveis antes de aprovar
├── audios/
│   └── <cliente>_<produto>_roteiro1_<nome_do_roteiro>_<data>.mp3
├── revisao.html     # página interna de revisão (áudio e texto lado a lado)
└── <cliente>_<produto>_<data>.html   # entrega final
```

As pastas `entregas/` e `dublagens/` ficam fora do Git, assim como o `.env`, o
`briefing.json` e os materiais em `input/`.

## Arquivos do projeto

| Arquivo | Papel |
|---|---|
| `main.py` | Orquestra as etapas e trata as flags |
| `config.py` | Carrega as chaves do `.env` |
| `schemas.py` | Estrutura dos roteiros (`PacoteRoteiros`, `Roteiro`) em Pydantic |
| `roteiros.py` | Geração de roteiros pela API da Anthropic (caminho A) |
| `audio.py` | Síntese no ElevenLabs e nomenclatura dos arquivos |
| `revisao.py` | Página de revisão dos áudios |
| `html_export.py` | HTML de entrega |
| `dublagem.py` | Dublagem de vídeos para en, it e es |
| `briefing.exemplo.json` | Modelo de briefing |
| `input/` | Materiais de entrada (só a estrutura é versionada) |

## Observações

- Síntese consome créditos do ElevenLabs. Aprove os roteiros antes e refaça só o
  que mudou, com `--apenas-roteiros`.
- O único tráfego de rede do projeto é para as APIs do ElevenLabs e, no caminho A,
  da Anthropic.
- O modelo usado no caminho A é configurável em `config.py`.
