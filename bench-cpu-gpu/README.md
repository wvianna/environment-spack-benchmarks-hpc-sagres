# Benchmark GEMM FP32 — CPU vs GPU (Escola de Sagres)

Ambiente Spack reprodutível e benchmark de multiplicação de matrizes densas
(`C = A*B`, FP32) comparando **CPU com OpenBLAS** e **GPU com cuBLAS** no cluster
Escola de Sagres. Um único binário executa as três configurações: CPU, 1 GPU e
2 GPUs no mesmo nó.

## Resultado (2026-12-12, três nós, todos compartilhados)

| Nó | Configuração | N | Tempo (ms) | GFLOP/s | Speedup vs CPU do nó |
|---|---|---:|---:|---:|---:|
| `bartolomeu-dias` | CPU OpenBLAS, 8 threads | 2048 | 39,12 | 439,17 | 1,00× |
| `bartolomeu-dias` | CPU OpenBLAS, 8 threads | 4096 | 312,12 | 440,34 | 1,00× |
| `vasco-da-gama` | CPU OpenBLAS, 8 threads | 2048 | 40,64 | 422,78 | 1,00× |
| `vasco-da-gama` | CPU OpenBLAS, 8 threads | 4096 | 318,50 | 431,51 | 1,00× |
| `pedro-alvares-cabral` | CPU OpenBLAS, 8 threads | 2048 | 40,39 | 425,30 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2, kernel | 2048 | 5,99 | 2.868,04 | **6,74×** |
| `pedro-alvares-cabral` | 1 × A2, end-to-end | 2048 | 9,95 | — | 4,06× |
| `pedro-alvares-cabral` | 2 × A2, kernel | 2048 | 3,01 | 5.699,80 | **13,40×** |
| `pedro-alvares-cabral` | CPU OpenBLAS, 8 threads | 4096 | 314,27 | 437,33 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2, kernel | 4096 | 47,66 | 2.883,79 | **6,59×** |
| `pedro-alvares-cabral` | 1 × A2, end-to-end | 4096 | 63,23 | — | 4,97× |
| `pedro-alvares-cabral` | 2 × A2, kernel | 4096 | 24,04 | 5.718,10 | **13,08×** |

Diferença entre nós no caminho CPU: **3,7%** (N=2048) e **2,0%** (N=4096).

- Mediana de 7 repetições após 1 warm-up; 8 threads OpenMP/OpenBLAS.
- Erro absoluto máximo GPU × CPU: `9,16e-05` (N=2048) e `2,14e-04` (N=4096).
- **Nós compartilhados:** números indicativos, não janela controlada. End-to-end
  inclui H2D + kernel + D2H; não confundir com o tempo de kernel.
- 2 GPUs no mesmo nó: eficiência de **1,99×** sobre 1 GPU (divisão por linhas),
  não é speedup multi-nó.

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
N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh
```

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

- `reports/<modo>-<no>-<jobid>.csv` — uma linha por N;
- `reports/metadata-<modo>-<jobid>.txt` — nó, job, partição, threads, versões,
  driver, UUIDs das GPUs.

Consolidar:

```bash
python3 scripts/summarize.py reports
```

Gera `reports/results.csv` e `reports/summary.md` com uma linha por **nó** e N, e uma
seção de comparação CPU entre nós. O nó é lido do `metadata-*.txt`, então resultados de
nós diferentes não se misturam; em caso de repetição, vale o job mais recente.

## Estrutura

```text
spack.yaml            intenção (specs, externo CUDA, target zen)
spack.lock            concretização (reprodutibilidade)
CMakeLists.txt        C++17 + CUDA, sm_86
src/gemm_bench.cpp    benchmark CPU/1 GPU/2 GPUs
scripts/              env-common, build, slurm-common, submit-all, summarize
jobs/                 sbatch do comparativo
docs/                 inventário, status, instalação, validação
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

Relatório completo: [`docs/VALIDATION-REPORT.md`](docs/VALIDATION-REPORT.md).
