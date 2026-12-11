---
description: Conduz uma entrega completa (briefing → roteiros → áudios → revisão → HTML) com o editor aprovando no chat
---

Conduza uma entrega Hyperformance do início ao fim, conversando com o editor em
português simples (ele não é dev — nada de jargão ou caminho de arquivo sem
contexto). Siga o fluxo do CLAUDE.md, etapa por etapa, sempre dizendo em uma
frase o que vai acontecer antes de rodar cada comando.

Argumento opcional do editor (cliente/produto ou instrução): $ARGUMENTS

1. Descubra o estado atual: existe `briefing.json` atualizado? Já existe pasta
   em `entregas/` para essa campanha, com `roteiros.json` ou áudios? Se sim,
   retome de onde parou (consulte `PENDENCIAS.md`, arquivo local fora do Git) em vez de recomeçar.
2. Se não houver briefing, peça ao editor os materiais (ou aponte `input/`) e
   monte o `briefing.json` confirmando cliente, produto, campanha e data.
3. Escreva os roteiros no `roteiros.json` da pasta de entrega (caminho B,
   conforme `schemas.py` e a metodologia em `docs/`). Mostre um resumo de cada
   roteiro no chat (número, nome, gancho, duração) e pergunte se pode gerar os
   áudios — síntese custa créditos do ElevenLabs.
4. Aprovado, rode `python main.py --roteiros-json <J> --sem-pausa --sem-html`
   e abra a `revisao.html` da pasta da entrega com `open`. Explique ao editor:
   "ouça cada áudio acompanhando o texto e me diga: ok / roteiro N palavra X
   errada / voz mais estável / pula o N".
5. Para cada pedido de ajuste, corrija e refaça SÓ o roteiro afetado
   (`--apenas-roteiros N`, com `--stability`/`--similarity-boost` se for voz)
   e atualize a página com `--apenas-revisao`.
6. Quando o editor aprovar tudo, feche com
   `python main.py --roteiros-json <J> --apenas-html`, abra o HTML final para
   conferência e diga onde a pasta da entrega está.
7. Antes de encerrar, atualize o `PENDENCIAS.md` com o estado da entrega.
