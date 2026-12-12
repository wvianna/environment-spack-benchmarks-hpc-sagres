# Artigo — Desempenho GEMM FP32 em CPU e GPU

Artigo científico derivado do benchmark `bench-cpu-gpu/`. Os números do texto
vêm de `../reports/results.csv` e `../reports/comparisons.csv`, produzidos por
`../scripts/summarize.py` a partir das execuções no cluster.

## Compilar

```bash
cd bench-cpu-gpu/artigo
latexmk -pdf -interaction=nonstopmode main.tex
```

Saída: `main.pdf` (versionado neste repositório).

Limpeza dos auxiliares, preservando o PDF:

```bash
latexmk -c
```

## Estrutura

```text
main.tex              preâmbulo, título, resumo, \input das seções, bibliografia
sections/             introdução, literatura, metodologia, resultados,
                      discussão, conclusão
references.bib        referências (estilo unsrt / BibTeX clássico)
figures/              diagramas TikZ (pipeline.tex, arquitetura.tex)
main.pdf              PDF compilado, versionado
```

As figuras de **dados** (histogramas e barras de erro) não são duplicadas aqui:
`\graphicspath` aponta para `../docs/images/`, onde `scripts/make_figures.py` as
gera a partir dos CSVs consolidados. Fonte única, sem duas cópias divergentes.

## Reprodutibilidade das figuras

```bash
cd bench-cpu-gpu
python3 scripts/summarize.py reports        # results.csv, comparisons.csv
python3 scripts/make_figures.py reports docs/images
cd artigo && latexmk -pdf main.tex
```

## Nota sobre o ambiente TeX local

A distribuição instalada neste cluster (TeX Live 2018) **não** possui:

- arquivos TFM das fontes Latin Modern (`lmodern`), o que impede
  `\usepackage[T1]{fontenc}` com `lmodern`;
- o dicionário de hifenização de português (`brazil.ldf` /
  `hyphen-portuguese`), o que impede `\usepackage[brazil]{babel}`.

Por isso o preâmbulo usa `inputenc` UTF-8 com fontes Computer Modern em OT1, sem
`babel`, e compensa a ausência de hifenização com `\emergencystretch`. O texto
sai correto em português; apenas não há quebra automática de palavras.

Em uma instalação completa (`texlive-lang-portuguese` e `lmodern`), basta
descomentar as duas linhas indicadas no preâmbulo de `main.tex` para obter T1 e
hifenização pt-BR.

## Integridade dos dados

Todos os valores numéricos do texto foram extraídos dos CSVs consolidados. Nenhum
resultado foi estimado ou interpolado. Pontos que dependem de informação externa
ao experimento estão marcados no próprio texto com `[A INSERIR]` / `[A CONFIRMAR]`
(afiliação, e-mail, financiamento) e as entradas bibliográficas com campos
duvidosos trazem `VERIFICAR` em `references.bib`.
