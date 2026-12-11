# input/ — Materiais de entrada da automação

Coloque aqui os materiais que servem de base para gerar os roteiros. **O conteúdo
desta pasta não vai para o Git** (são materiais do cliente) — só a estrutura e este
README são versionados.

```
input/
├── briefings/         # briefing da campanha (PDF, DOCX, etc.)
├── fichas-tecnicas/   # ficha técnica de cada produto (PDF)
└── referencias/       # apoio: ganchos virais, padrões de copy, etc.
```

## Como usar

1. Solte o **briefing** em `briefings/` e a **ficha técnica** do produto em
   `fichas-tecnicas/`. Apoio criativo (ganchos, exemplos) vai em `referencias/`.
2. A partir desses materiais, monte o `briefing.json` na raiz do projeto
   (use `briefing.exemplo.json` como modelo) com os dados reais do produto.
3. Escreva/gere os roteiros em um `roteiros.json` e rode o pipeline
   (ver `README.md` na raiz).

> Aceita PDF, DOCX, TXT, imagens. Use nomes claros por produto/campanha.
