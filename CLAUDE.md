# Automação Hyperformance — fluxo Claude + editor

Quem abre o Claude Code aqui normalmente é um **editor**, não um dev. O Claude
opera o pipeline; o editor só aprova e pede ajustes **em linguagem natural no
chat**. Nunca rode o pipeline no modo interativo (sem `--sem-pausa`): o menu
`input()` do script não funciona através do Claude Code.

O comando `/entrega` guia o fluxo completo. Resumo:

## Fluxo padrão (caminho B — roteiros escritos pelo Claude, sem API da Anthropic)

1. **Briefing** — materiais do cliente em `input/`; montar o `briefing.json`
   (modelo: `briefing.exemplo.json`). Se já existir, confirmar com o editor.
2. **Roteiros** — o Claude escreve os roteiros diretamente no `roteiros.json`
   da pasta de entrega (`entregas/<cliente>_<produto>_<data>/`), seguindo
   `schemas.py` e a metodologia em `docs/` (material interno, fora do Git). Mostrar um resumo no chat e
   aguardar aprovação do editor antes de gastar créditos do ElevenLabs.
3. **Áudios** — `python main.py --roteiros-json <J> --sem-pausa --sem-html`.
   Isso também gera a `revisao.html` na pasta da entrega.
4. **Revisão** — `open entregas/<pasta>/revisao.html`. O editor ouve cada áudio
   ao lado do texto e responde no chat:
   - "ok" / "aprovado" → seguir para o fechamento
   - "roteiro 2: palavra X errada" → corrigir o `texto_elevenlabs` no
     `roteiros.json` e refazer só esse: `--apenas-roteiros 2`
   - "voz mais estável / com mais emoção no 1" → refazer com `--stability` /
     `--similarity-boost` (padrões em `audio.py`; mais estável = stability maior)
   - "pula o 3" → apagar o .mp3 desse roteiro da pasta `audios/` (só os áudios
     presentes na pasta entram no HTML final)
5. **Ajustes** — após qualquer refação, rodar
   `python main.py --roteiros-json <J> --apenas-revisao` para atualizar e
   reabrir a página de revisão.
6. **Fechar** — com tudo aprovado:
   `python main.py --roteiros-json <J> --apenas-html` e abrir o HTML final
   para o editor conferir antes de entregar.

## Dublagem de vídeos (traduzir fala mantendo a voz original)

Quando o editor pedir para traduzir/dublar um vídeo, usar `dublagem.py`
(NÃO usar o Dubbing automático do ElevenLabs: ele clona a voz do próprio
áudio e sai com ruído e sotaque estranho; a edição do Dubbing Studio via
API está em beta fechado). A voz padrão vem do `.env`
(`ELEVENLABS_VOICE_ID_DUBLAGEM`).

Idiomas disponíveis: inglês (`en`, padrão), italiano (`it`) e espanhol (`es`).
Sempre perguntar ao editor **quais idiomas** ele quer antes de começar.

1. `python dublagem.py extrair <video.mp4> --idiomas en,it,es` — extrai o
   áudio, isola a voz do ruído e gera `dublagens/<nome>_<data>/frases.json`
   com as frases originais, timestamps e um campo de tradução por idioma.
2. O Claude preenche `traducoes` de cada frase (tom de conversa, natural)
   para os idiomas escolhidos e mostra as traduções no chat para o editor
   aprovar antes de sintetizar.
3. `python dublagem.py sintetizar dublagens/<pasta> [--idiomas it,es]` —
   sintetiza cada frase, remonta um áudio final por idioma e abre a
   `revisao.html` da pasta (player de cada frase e do áudio final, por
   idioma). Segmentos já sintetizados são reaproveitados, sem custo — só
   frases em `--apenas-frases` são refeitas.
4. **Verificação** — o editor ouve na `revisao.html` e responde no chat:
   - "aprovado" → entregar os `.mp3` finais da pasta
   - "frase 3 do italiano: palavra X errada" → corrigir a tradução no
     `frases.json` e refazer só ela: `--idiomas it --apenas-frases 3`
   - "espanhol: voz mais estável / com mais emoção" → refazer com
     `--stability` / `--similarity-boost` (os ajustes ficam salvos por idioma
     no `frases.json`)
   - Reabrir a página após ajustes: `python dublagem.py revisao dublagens/<pasta>`

## Regras

- Síntese custa créditos do ElevenLabs: nunca sintetizar sem os roteiros
  aprovados no chat, e refazer sempre com `--apenas-roteiros` (nunca tudo).
- A `revisao.html` é material interno; o que vai ao cliente é o HTML da Etapa 5.
- Chaves ficam no `.env` (ver `.env.example`). Não imprimir chaves no chat.
- Estado/pendências entre sessões: `PENDENCIAS.md` (local, fora do Git).
