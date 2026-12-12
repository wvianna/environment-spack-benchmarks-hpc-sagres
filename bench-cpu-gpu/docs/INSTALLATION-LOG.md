# INSTALLATION-LOG — benchmark GEMM CPU vs GPU

Registro cronológico de comandos, aprovações e resultados de ambiente.

## Aprovação A1/A2 — 2026-12-12 14:26 -03

- **Solicitado:** criar arquivos do projeto e concretizar o ambiente com `--reuse`,
  sem instalar pacotes.
- **Escopo:** `bench-cpu-gpu/` (`spack.yaml`, fontes, scripts, jobs, docs).
- **Externo:** `cuda@12.4.1` (prefixo institucional verificado).
- **Pacotes:** `cmake@3.27.9`, `ninja@1.11.1`, `openblas@0.3.26 threads=openmp`.
- **Decisão do usuário:** **APROVADO** (escopo GEMM FP32, N=2048/4096, CPU + 1 GPU +
  2 GPUs; execução somente em `pedro-alvares-cabral`).
- **Executor:** agente GitHub Copilot, sessão atual.

## Concretização — 2026-12-12 14:30 -03

```bash
cd /home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu
spack -e . concretize -f
```

Resultado: 4 specs raiz concretizadas — **3 reutilizadas (`[+]`)** e **1 externo (`[e]`)** — `architecture=linux-rocky8-zen`.

| Spec | Situação |
|---|---|
| `cmake@3.27.9%gcc@8.5.0` | reutilizado (`[+]`) |
| `ninja@1.11.1%gcc@8.5.0` | reutilizado (`[+]`) |
| `openblas@0.3.26%gcc@8.5.0 threads=openmp` | reutilizado (`[+]`) |
| `cuda@12.4.1%gcc@8.5.0` | externo (`[e]`) |

- `spack.lock` gerado: 48.937 bytes.
- View atualizada em `.spack-env/view`.
- **Nenhum `spack install` foi executado.**
- Nenhuma escrita em `/opt/software/spack`.

## Aprovação A3 — 2026-12-12 14:31 -03

- **Solicitado:** compilar apenas o binário local `build/gemm_bench` no nó de login.
- **Escopo:** sem instalação de pacotes; escrita restrita ao projeto.
- **Ferramentas:** `gcc@8.5.0`, `nvcc 12.4.131`, `-O3`, `-arch=sm_86`, 8 jobs.
- **Decisão do usuário:** **APROVADO**.

### Resultado do build

```bash
cd /home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu
./scripts/build.sh
```

- CMake encontrou `BLAS` em `.spack-env/view/lib/libopenblas.so`.
- CMake encontrou `CUDAToolkit 12.4.131` no prefixo externo.
- Binário gerado: `build/gemm_bench` (56 KB), exit 0.
- `ldd` confirma `libopenblas.so.0`, `libcudart.so.12`, `libcublas.so.12` e
  `libcublasLt.so.12` nos prefixos corretos.

## Aprovação A4 — 2026-12-12 14:32 -03

- **Solicitado:** submeter 3 jobs no nó `pedro-alvares-cabral`:
  `gemm-gpu-cpu` (sem GRES), `gemm-gpu1` (`gpu:1`) e `gemm-gpu2` (`gpu:2`).
- **Recursos:** 1 nó, 8 CPUs, 16 GB, 10 min por job; N=2048 e 4096; 7 repetições.
- **Condição:** nó compartilhado (12/64 CPUs alocadas por outros jobs).
- **Decisão do usuário:** **APROVADO**.

### Execução

```bash
cd /home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu
N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh
```

| Job | Nome | Estado | Elapsed | Exit |
|---|---|---|---|---|
| 27345 | `gemm-gpu-cpu` | COMPLETED | 00:00:12 | 0:0 |
| 27346 | `gemm-gpu1` | COMPLETED | 00:00:09 | 0:0 |
| 27347 | `gemm-gpu2` | COMPLETED | 00:00:06 | 0:0 |

- CSVs: `reports/gpu-node-cpu-27345.csv`, `reports/gpu1-27346.csv`,
  `reports/gpu2-27347.csv`.
- Metadados: `reports/metadata-*.txt`.
- Consolidação: `python3 scripts/summarize.py reports`.
- Erro absoluto máximo: `9.16e-05` (N=2048) e `2.14e-04` (N=4096), abaixo da
  tolerância `0.05`.

## Aprovação A5 — 2026-12-12 14:35 -03 (mudança de escopo)

- **Solicitado pelo usuário:** alterar o escopo para permitir o uso de outros nós do HPC.
- **Antes:** todos os jobs fixos em `pedro-alvares-cabral` via `--nodelist`.
- **Depois:** jobs sem `--nodelist`; CPU executado em **todos** os nós da partição
  `cpu` (`bartolomeu-dias`, `vasco-da-gama`) e no nó GPU; jobs de GPU na partição `gpu`.
- **Impacto:** nomes de CSV incluem o nó; `summarize.py` lê o nó do `metadata-*.txt`;
  `spack.yaml` e `spack.lock` **inalterados**; nenhuma instalação.
- **Risco:** nós `cpu` compartilhados aumentam a variância; registrado como limitação.
- **Custo:** 5 jobs curtos adicionais.
- **Decisão do usuário:** **APROVADO** (opção A: GEMM single-node em todos os nós).

## Aprovação A4 (2ª campanha) — 2026-12-12 14:37 -03

- **Solicitado:** submeter jobs de CPU nos três nós + 1 e 2 GPUs.
- **Recursos:** 8 CPUs, 16 GB, 10 min por job; N=2048 e 4096; 7 repetições.
- **Decisão do usuário:** **APROVADO**.

### Execução

```bash
cd /home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu
N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh
```

| Job | Nome | Nó | GRES real (`scontrol`) | Estado | Elapsed | Exit |
|---|---|---|---|---|---|---|
| 27348 | `gemm-cpu` | `bartolomeu-dias` | nenhum | COMPLETED | 00:00:12 | 0:0 |
| 27349 | `gemm-cpu` | `vasco-da-gama` | nenhum | COMPLETED | 00:00:15 | 0:0 |
| 27350 | `gemm-gpu-cpu` | `pedro-alvares-cabral` | nenhum | COMPLETED | 00:00:10 | 0:0 |
| 27351 | `gemm-gpu1` | `pedro-alvares-cabral` | `gres/gpu:1` | COMPLETED | 00:00:08 | 0:0 |
| 27352 | `gemm-gpu2` | `pedro-alvares-cabral` | `gres/gpu:2` | COMPLETED | 00:00:07 | 0:0 |

- Consolidação: `python3 scripts/summarize.py reports` → `reports/results.csv`,
  `reports/summary.md` com 3 nós.
- Carga dos nós na janela: `bartolomeu-dias` 32/64, `vasco-da-gama` 54/64,
  `pedro-alvares-cabral` 12/64 (alocados/total).
- Erro absoluto máximo: `9,16e-05` (N=2048) e `2,14e-04` (N=4096).

## Aprovação A5 (2) — 2026-12-12 15:05 -03 (cálculo de desvio padrão)

- **Solicitado pelo usuário:** obter desvio padrão, ajustando o que for necessário, e
  refazer planejamento e testes.
- **Motivo:** o binário reportava apenas a mediana; sem as amostras individuais não é
  possível calcular dispersão nem incerteza dos speedups.
- **Mudanças aprovadas:**
  - `src/gemm_bench.cpp`: passa a emitir todas as amostras e estatísticas descritivas
    (média, desvio padrão amostral n-1, mínimo, máximo, CV, GFLOP/s média ± dp).
  - `scripts/summarize.py`: agrega amostras de vários jobs por (nó, N, modo) e propaga
    incerteza nos speedups.
  - `scripts/submit-all.sh`: novo `REPEATS` (jobs independentes por configuração) e
    `REPS` padrão 15.
  - `jobs/*.sbatch`: `REPS` padrão 15.
- **Impacto:** requer recompilar (A3) e reexecutar (A4). `spack.yaml`/`spack.lock`
  **inalterados**; nenhuma instalação de pacote.
- **Custo:** 15 jobs curtos (5 configurações × 3 repetições), ≤ 30 s cada.
- **Decisão do usuário:** **APROVADO** por solicitação explícita.

### Arquivamento das evidências antigas

As campanhas 1 e 2 não possuem amostras individuais (somente mediana). Para não
contaminar a nova estatística, os arquivos foram movidos para
`reports/archive-campaign-1-2/`, preservando o histórico.

## Figuras do relatório — 2026-12-12 15:00 -03

```bash
python3 scripts/make_figures.py reports docs/images
```

- Gera 5 PNG (200 dpi) em `docs/images/`, com barras de erro, legenda e paleta de
  contraste ≥ 7:1 sobre branco.
- Só lê `results.csv`/`comparisons.csv`; não recalcula nem reexecuta benchmark.
- Verificado: nenhum pixel de tinta na borda das imagens (sem rótulo cortado).

## Artigo científico — 2026-12-12 15:18 -03

```bash
cd artigo && latexmk -pdf -interaction=nonstopmode main.tex
```

- 17 páginas, 953 KB; 7 figuras de dados (reaproveitadas de `docs/images` via
  `\graphicspath`) e 2 diagramas TikZ.
- Compilação sem erros; único aviso é `fontmap entry for 'cob' already exists`
  (duplicidade no mapa de fontes local, inofensiva).
- Limitação do ambiente TeX local (TeX Live 2018): sem TFM de Latin Modern e sem
  hifenização pt-BR. Preâmbulo usa Computer Modern em OT1, sem `babel`, e compensa
  com `\emergencystretch`. Instruções para reintroduzir T1 + babel estão comentadas
  no `main.tex` e no `artigo/README.md`.
- `artigo/main.pdf` é entregável e permanece versionado; auxiliares são ignorados.

## Pendências

- Repetir em janela exclusiva para publicar desempenho como medição controlada
  (`PEND-001` em `VALIDATION-REPORT.md`).
- Multi-nó MPI não executado: `openmpi@5.0.3` está instalado, mas exige novo alvo de
  compilação (Gate A5).
