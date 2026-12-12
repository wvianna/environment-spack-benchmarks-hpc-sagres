# Benchmark GEMM FP32 — CPU vs GPU (Escola de Sagres)

Ambiente Spack reprodutível e benchmark de multiplicação de matrizes densas
(`C = A*B`, FP32) comparando **CPU com OpenBLAS** e **GPU com cuBLAS** no cluster
Escola de Sagres. Um único binário executa as três configurações: CPU, 1 GPU e
2 GPUs no mesmo nó.

## Resultado (2026-12-12, três nós, todos compartilhados)

Campanha 3: 15 jobs (5 configurações × 3 repetições), 15 medições por job,
45 amostras por caso. Média ± desvio padrão amostral (n−1).

| Nó | Configuração | N | Tempo médio (ms) | GFLOP/s | Speedup vs CPU do nó |
|---|---|---:|---:|---:|---:|
| `bartolomeu-dias` | CPU OpenBLAS, 8 threads | 2048 | 39,353 ± 0,262 | 436,6 ± 2,9 | — |
| `vasco-da-gama` | CPU OpenBLAS, 8 threads | 2048 | 40,484 ± 0,228 | 424,4 ± 2,4 | — |
| `pedro-alvares-cabral` | CPU OpenBLAS, 8 threads | 2048 | 40,775 ± 1,430 | 421,8 ± 14,7 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2, kernel | 2048 | 6,026 ± 0,039 | 2.851,3 ± 18,5 | **6,77 ± 0,24×** |
| `pedro-alvares-cabral` | 1 × A2, end-to-end | 2048 | 9,994 ± 0,042 | — | 4,08 ± 0,14× |
| `pedro-alvares-cabral` | 2 × A2, kernel | 2048 | 3,013 ± 0,004 | 5.702,8 ± 7,1 | **13,54 ± 0,47×** |
| `bartolomeu-dias` | CPU OpenBLAS, 8 threads | 4096 | 327,849 ± 1,318 | 419,2 ± 1,7 | — |
| `vasco-da-gama` | CPU OpenBLAS, 8 threads | 4096 | 315,491 ± 2,452 | 435,7 ± 3,4 | — |
| `pedro-alvares-cabral` | CPU OpenBLAS, 8 threads | 4096 | 317,612 ± 5,726 | 432,9 ± 7,7 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2, kernel | 4096 | 47,807 ± 0,161 | 2.874,9 ± 9,7 | **6,64 ± 0,12×** |
| `pedro-alvares-cabral` | 1 × A2, end-to-end | 4096 | 63,345 ± 0,158 | — | 5,01 ± 0,09× |
| `pedro-alvares-cabral` | 2 × A2, kernel | 4096 | 23,977 ± 0,158 | 5.732,4 ± 38,3 | **13,25 ± 0,25×** |

- Coeficiente de variação: 0,40–0,78% nos nós CPU menos carregados, **3,51%** no
  caminho CPU do nó GPU (o mais disputado), e apenas 0,12–0,66% na GPU.
- Erro absoluto máximo GPU × CPU: `9,16e-05` (N=2048) e `2,14e-04` (N=4096).
- **Nós compartilhados:** números indicativos, não janela controlada. End-to-end
  inclui H2D + kernel + D2H; não confundir com o tempo de kernel.
- 2 GPUs no mesmo nó: **2,00 ± 0,01×** e **1,99 ± 0,01×** sobre 1 GPU, não é
  speedup multi-nó.
- Relatório completo com diagramas: [`docs/BENCHMARK-REPORT.md`](docs/BENCHMARK-REPORT.md).

## Requisitos

- Spack 0.23.1 em `/opt/software/spack` (institucional, somente leitura).
- `gcc@8.5.0`; `cmake@3.27.9`, `ninja@1.11.1`, `openblas@0.3.26 threads=openmp`
  já instalados na árvore `~/spack`.
- CUDA `12.4.1` como externo institucional; driver 550.54.14; NVIDIA A2 `sm_86`.
- Slurm com partição `cpu` (`bartolomeu-dias`, `vasco-da-gama`) e partição `gpu`
  (`pedro-alvares-cabral`, `gpu:2`). Hardware idêntico nos três nós.
- `openmpi@5.0.3` já instalado (opcional, para multi-nó futuro; não usado aqui).

Detalhes em [`docs/CLUSTER-INVENTORY.md`](docs/CLUSTER-INVENTORY.md).

## Ativar o ambiente

```bash
source "$(spack location -r)/share/spack/setup-env.sh"
spack env activate .
spack env status
```

O CUDA externo **não entra na view**. `scripts/env-common.sh` resolve o prefixo
lendo `spack.lock` — não use `spack spec` no nó de cálculo.

## Compilar

```bash
./scripts/build.sh
```

O script ativa o ambiente, localiza `cblas.h`, aponta `CMAKE_CUDA_COMPILER` para o
`nvcc` do externo e gera `build/gemm_bench` com `-O3` e `-arch=sm_86`.

## Executar

Benchmark não roda no nó de login. Submeta a partir da raiz do projeto:

```bash
N_LIST="2048 4096" REPS=15 REPEATS=3 ./scripts/submit-all.sh
```

`REPS` é o número de repetições medidas **dentro** de cada job (amostras para o
desvio padrão); `REPEATS` é o número de jobs **independentes** por configuração
(variabilidade entre execuções). O padrão é 15 e 3, respectivamente.

O script descobre os nós da partição `cpu` via `sinfo` e submete um job de CPU em
**cada** nó, mais três jobs na partição `gpu` (CPU, 1 GPU e 2 GPUs). Para restringir
os nós:

```bash
NODES="bartolomeu-dias vasco-da-gama" ./scripts/submit-all.sh
SKIP_GPU=1 ./scripts/submit-all.sh          # apenas CPU
```

| Job | Arquivo | Função |
|---|---|---|
| `gemm-cpu` | `jobs/cpu-node.sbatch` | CPU em um nó da partição `cpu` (`sbatch -w <no>`) |
| `gemm-gpu-cpu` | `jobs/gpu-cpu.sbatch` | CPU no nó GPU, sem alocar GPU |
| `gemm-gpu1` | `jobs/gpu-one.sbatch` | 1 GPU (`--gres=gpu:1`) |
| `gemm-gpu2` | `jobs/gpu-two.sbatch` | 2 GPUs no mesmo nó (`--gres=gpu:2`) |

Jobs `*gpu*` não fixam nó: o Slurm escolhe dentro da partição `gpu`. Cada job grava:

- `reports/<modo>-<no>-<jobid>.csv` — uma linha por N, com mediana, média, desvio
  padrão, CV, mínimo, máximo e as amostras individuais;
- `reports/metadata-<modo>-<jobid>.txt` — nó, job, partição, threads, versões,
  driver, UUIDs das GPUs.

Consolidar:

```bash
python3 scripts/summarize.py reports
```

Gera três arquivos:

| Arquivo | Conteúdo |
|---|---|
| `reports/results.csv` | uma linha por (nó, N, modo): jobs, n, mediana, média, dp, CV, mín, máx, GFLOP/s, dp entre jobs, amostras |
| `reports/comparisons.csv` | speedups com desvio padrão propagado e speedup end-to-end |
| `reports/summary.md` | as tabelas em Markdown |

O nó é lido do `metadata-*.txt`; amostras de jobs diferentes do mesmo caso são
agrupadas (*pooled*), e a dispersão entre jobs é reportada separadamente.

Gerar as figuras do relatório (PNG, 200 dpi, legenda e barras de erro):

```bash
python3 scripts/make_figures.py reports docs/images
```

| Arquivo | Conteúdo |
|---|---|
| `docs/images/fig1-gflops-n2048.png` | GFLOP/s por configuração, N=2048 |
| `docs/images/fig2-gflops-n4096.png` | GFLOP/s por configuração, N=4096 |
| `docs/images/fig3-speedup.png` | speedup kernel por N, com incerteza |
| `docs/images/fig4-tempo-por-fase.png` | H2D / kernel / D2H nos dois tamanhos |
| `docs/images/fig5-cpu-por-no.png` | CPU por nó, eixo em zero |

O script só lê `results.csv` e `comparisons.csv` — não recalcula nem reexecuta nada.
As figuras são versionadas, então `docs/BENCHMARK-REPORT.md` abre completo sem
matplotlib instalado.

## Estrutura

```text
spack.yaml            intenção (specs, externo CUDA, target zen)
spack.lock            concretização (reprodutibilidade)
CMakeLists.txt        C++17 + CUDA, sm_86
src/gemm_bench.cpp    benchmark CPU/1 GPU/2 GPUs
scripts/              env-common, build, slurm-common, submit-all, summarize, make_figures
jobs/                 sbatch do comparativo
docs/                 inventário, status, instalação, validação e relatório ilustrado
docs/images/          figuras PNG do relatório (versionadas)
artigo/               artigo científico em LaTeX + main.pdf compilado (versionado)
reports/              resultados e metadados (não versionado)
```

## Reprodutibilidade

```bash
spack env create -d ./reconstrucao
cp spack.yaml ./reconstrucao/spack.yaml
spack -e ./reconstrucao install
```

O `spack.lock` fixa a decisão, mas **não** garante o mesmo driver, os mesmos
externos nem a mesma GPU. Para outro cluster, remapeie o externo `cuda` e reconfirme
o `target`.

## Limitações

- Todos os nós estavam compartilhados durante a medição; repetir com `--exclusive`
  antes de publicar como resultado controlado.
- Transferências H2D/D2H paginadas, sem pinned memory ou streams.
- Apenas FP32 e GEMM quadrado; 2 GPUs no mesmo nó, sem MPI.
- Multi-nó MPI não executado (exige novo alvo de compilação).
- O metadado registra `gres=none` (limitação do Slurm local); o GRES real está em
  `scontrol show job`.
- As 45 amostras por caso vêm de uma única janela de medição; não capturam variação
  entre dias nem mudança de vizinhança no nó.

Relatório ilustrado com diagramas Mermaid:
[`docs/BENCHMARK-REPORT.md`](docs/BENCHMARK-REPORT.md). Evidências e classificação de
testes: [`docs/VALIDATION-REPORT.md`](docs/VALIDATION-REPORT.md).

Artigo científico com os dados consolidados, em LaTeX, com o PDF compilado
versionado: [`artigo/main.pdf`](artigo/main.pdf).
