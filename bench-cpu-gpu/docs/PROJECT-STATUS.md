# PROJECT-STATUS — benchmark GEMM CPU vs GPU

> Atualizado em **2026-12-12 14:30 -03**. Nó: `mgt1`.

## 1. Desired State (confirmado com o usuário)

| Item | Decisão |
|---|---|
| Objetivo | comparar desempenho CPU vs GPU no cluster Escola de Sagres |
| Carga | GEMM denso FP32, `C = A*B`, `N = 2048` e `4096` |
| CPU | OpenBLAS `cblas_sgemm`, 8 threads OpenMP |
| GPU | cuBLAS `cublasSgemm`, 1 × NVIDIA A2; opcional 2 × A2 |
| Repetições | 7 medidas + 1 warm-up; mediana |
| Nós | todos os nós: `bartolomeu-dias` e `vasco-da-gama` (partição `cpu`) + `pedro-alvares-cabral` (partição `gpu`) |
| Reprodutibilidade | `spack.yaml` + `spack.lock` versionados; um único binário |
| Fora de escopo | alterar Slurm/driver/CUDA/Spack institucional; multi-nó; benchmark longo |

## 2. Observed State

Ver `docs/CLUSTER-INVENTORY.md`. Resumo:

- Spack 0.23.1; `gcc@8.5.0`; árvore do usuário em `~/spack`.
- `cmake@3.27.9`, `ninja@1.11.1`, `openblas@0.3.26 threads=openmp` já instalados
  para `target=zen`.
- CUDA `12.4.1` disponível como externo institucional; driver 550.54.14; A2 `sm_86`.
- Slurm: partição `cpu` (`bartolomeu-dias`, `vasco-da-gama`) e partição `gpu`
  (`pedro-alvares-cabral`, `gpu:2`). Hardware idêntico nos três nós (EPYC 7302,
  64 CPUs, 257 GB), então o `target=zen` do lock vale para todos.
- `openmpi@5.0.3` instalado na árvore do usuário e funcional (não usado nesta
  campanha; disponível para multi-nó futuro, sem instalar nada).

## 3. Reconciliation Plan

Ordem aplicada:

1. **Reutilizar instalação Spack existente** — `cmake`, `ninja`, `openblas` com
   `--reuse` e `target=zen`. Nenhum pacote novo.
2. **Declarar externo** — `cuda@12.4.1` com `buildable: false` e prefixo verificado.
3. **Build cache** — não havia cache configurado; não foi necessário.
4. **Compilar** — apenas o binário da aplicação (`gemm_bench`), um único binário
   para CPU, 1 GPU e 2 GPUs.

## 4. Decisões e justificativas

| Decisão | Justificativa |
|---|---|
| `target=zen` no manifesto | os binários existentes foram concretizados para `zen`; sem isso o login (`zen2`) tentaria reinstalar |
| `openblas threads=openmp` | permite controlar o paralelismo por `OMP_NUM_THREADS` e comparar com a GPU |
| `cuda@12.4.1` externo | compatível com o driver; 12.9 excede o driver e 12.3.2 não é o toolkit homologado |
| mesmo nó para CPU e GPU | reduz viés de hardware entre as duas medições |
| jobs sem `--nodelist` fixo | permite usar qualquer nó saudável; o nó de CPU é escolhido na submissão (`sbatch -w`) |
| nó lido do `metadata-*.txt` | evita misturar resultados de nós diferentes na consolidação |
| kernel e end-to-end separados | transferências H2D/D2H dominam N pequeno e não podem ser omitidas |
| um único binário | elimina diferença de compilação entre configurações |

## 5. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| nó GPU compartilhado | registrar condição; repetir em janela controlada antes de publicar |
| GPU não visível no login | confirmar no job com `nvidia-smi` e UUIDs nos metadados |
| `Cannot satisfy cuda@12.4.1` | spec e prefixo do externo conferidos no inventário |
| `nvcc` fora da view | `env-common.sh` resolve o prefixo lendo `spack.lock` |
| variação térmica/carga | warm-up + mediana + 7 repetições |
| nó `cpu` mais carregado (`vasco-da-gama`) | registrar `CPUS(A/I/O/T)` na janela; tratar como indicativo |
| nó `gpu` sem GRES livre no instante da submissão | job fica em `PENDING (Resources)` e inicia quando libera |

## 6. Estado das fases

| Fase | Estado |
|---|---|
| F0–F2 contexto e inventário | CONCLUÍDO |
| F3 descoberta de pacotes | CONCLUÍDO (reuso) |
| F4 plano / A1–A2 | APROVADO pelo usuário |
| F5 ambiente e build | CONCLUÍDO (binário `build/gemm_bench`, A3 aprovado) |
| F6 validação | CONCLUÍDO (23 jobs, exit 0, 3 nós, estatística com DP; janela controlada pendente) |
| F7 handoff | CONCLUÍDO (`HANDOFF.md` com 22 itens + `docs/BENCHMARK-REPORT.md`) |

## 7. Estatística (campanha 3)

- `REPS=15` (amostras dentro de cada job) × `REPEATS=3` (jobs independentes) = **45
  amostras por caso**.
- `src/gemm_bench.cpp` emite mediana, média, desvio padrão amostral (n−1), mínimo,
  máximo, CV, GFLOP/s média ± dp e as amostras brutas.
- `scripts/summarize.py` agrega amostras (*pooled*), calcula dp entre jobs, gera
  `results.csv`, `comparisons.csv` e `summary.md`, e propaga incerteza nos speedups.
- As campanhas 1 e 2 (sem amostras) foram arquivadas em
  `reports/archive-campaign-1-2/` para não contaminar a estatística.

## 7. Mudança de escopo (Gate A5) — 2026-12-12 14:35

- **Solicitado pelo usuário:** permitir o uso de outros nós do HPC.
- **Antes:** jobs fixos em `pedro-alvares-cabral`.
- **Depois:** jobs sem `--nodelist`; CPU em todos os nós da partição `cpu` + nó GPU;
  GPU na partição `gpu`.
- **Impacto:** CSVs passam a incluir o nó no nome; consolidação lê o nó do metadata;
  `spack.yaml`/`spack.lock` **não** mudaram; nenhuma reinstalação.
- **Custo:** 5 jobs curtos adicionais (12–15 s cada).
