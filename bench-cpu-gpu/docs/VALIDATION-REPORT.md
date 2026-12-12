# VALIDATION-REPORT — benchmark GEMM FP32 CPU vs GPU

> Data: **2026-12-12** · Nó de login: `mgt1` · Nós de cálculo: `bartolomeu-dias`,
> `vasco-da-gama`, `pedro-alvares-cabral`
> Ambiente: `bench-cpu-gpu` (por diretório) · Lock: gerado em 2026-12-12 14:30 · Spack 0.23.1
> Escopo: validar o ambiente, o binário e a execução GEMM em CPU (3 nós), 1 GPU e 2 GPUs.
> Fora de escopo: janela exclusiva, multi-nó MPI, outras precisões.

## 1. Resumo

| Status | Quantidade |
|---|---|
| APROVADO | 10 |
| REPROVADO | 0 |
| INCONCLUSIVO | 1 |
| NÃO EXECUTADO | 0 |
| PENDENTE | 0 |

**Conclusão:** o ambiente reutilizou todos os pacotes instalados, o mesmo binário
funcionou em três nós e em 1/2 GPUs, os resultados numéricos ficaram dentro da
tolerância e a campanha 3 produziu estatística descritiva (média, desvio padrão, CV)
por configuração. A **comparação de desempenho é indicativa**, porque todos os nós
estavam compartilhados; para publicação em janela controlada, repetir com nó exclusivo.

## 2. Testes

| ID | Objetivo | Comando | Data/hora | Nó/job | Exit | Evidência | Status |
|---|---|---|---|---|---|---|---|
| T-001 | concretizar e reutilizar pacotes | `spack -e . concretize -f` | 14:30 | `mgt1` | 0 | 3 specs `[+]` + 1 externo `[e]` | APROVADO |
| T-002 | compilar e linkar o binário | `./scripts/build.sh` | 14:31 | `mgt1` | 0 | `build/gemm_bench`, `ldd` | APROVADO |
| T-003 | CPU em `bartolomeu-dias` | `sbatch -w bartolomeu-dias jobs/cpu-node.sbatch` | 14:37 | `27348` | 0 | `reports/cpu-bartolomeu-dias-27348.csv` | APROVADO |
| T-004 | CPU em `vasco-da-gama` | `sbatch -w vasco-da-gama jobs/cpu-node.sbatch` | 14:37 | `27349` | 0 | `reports/cpu-vasco-da-gama-27349.csv` | APROVADO |
| T-005 | CPU em `pedro-alvares-cabral` | `sbatch jobs/gpu-cpu.sbatch` | 14:37 | `27350` | 0 | `reports/cpu-pedro-alvares-cabral-27350.csv` | APROVADO |
| T-006 | 1 GPU (cuBLAS) | `sbatch jobs/gpu-one.sbatch` | 14:37 | `27351` | 0 | `reports/gpu1-pedro-alvares-cabral-27351.csv` | APROVADO |
| T-007 | 2 GPUs (cuBLAS) | `sbatch jobs/gpu-two.sbatch` | 14:37 | `27352` | 0 | `reports/gpu2-pedro-alvares-cabral-27352.csv` | APROVADO |
| T-008 | janela controlada de desempenho | — | — | — | — | nós compartilhados | INCONCLUSIVO |
| T-009 | instrumentação estatística | `./scripts/build.sh` + inspeção do CSV | 15:12 | `mgt1` | 0 | `samples_s`, `stddev_s`, `cv_pct` no CSV | APROVADO |
| T-010 | campanha 3 (15 jobs) | `REPS=15 REPEATS=3 ./scripts/submit-all.sh` | 15:13 | `27353–27367` | 0 | 15 CSVs + 15 metadados | APROVADO |
| T-011 | consolidação estatística | `python3 scripts/summarize.py reports` | 15:16 | `mgt1` | 0 | `results.csv` (10 linhas, 45 amostras/caso), `comparisons.csv` (6 linhas) | APROVADO |

## 3. Detalhamento

### T-001 — concretização

```text
==> Concretized 4 specs:
[+]  cmake@3.27.9%gcc@8.5.0 ...
[+]  ninja@1.11.1%gcc@8.5.0 ...
[+]  openblas@0.3.26%gcc@8.5.0 ... threads=openmp arch=linux-rocky8-zen
[e]  cuda@12.4.1%gcc@8.5.0 ... arch=linux-rocky8-zen
```

- `[+]` = já instalado e reutilizado; `[e]` = externo.
- Nenhum `spack install` executado.

### T-002 — compilação e link

```text
-- The CXX compiler identification is GNU 8.5.0
-- The CUDA compiler identification is NVIDIA 12.4.131
-- Found BLAS: .../.spack-env/view/lib/libopenblas.so
-- Found CUDAToolkit: .../cuda-12.4.1-keiif.../include (version "12.4.131")
[2/2] Linking CXX executable gemm_bench
```

`ldd build/gemm_bench` confirmou `libopenblas.so.0`, `libcudart.so.12`,
`libcublas.so.12` e `libcublasLt.so.12` nos prefixos corretos.

### T-003 a T-007 — execução Slurm

Campanha 2 (multi-nó, aprovada em A5/A4): jobs 27348–27352.
Campanha 3 (estatística): jobs 27353–27367, todos `COMPLETED` com exit 0.

| Job | Nome | Nó | Estado | Elapsed | CPUs | GRES real (`scontrol`) | Exit |
|---|---|---|---|---:|---:|---|---|
| 27348 | `gemm-cpu` | `bartolomeu-dias` | COMPLETED | 00:00:12 | 8 | nenhum | 0:0 |
| 27349 | `gemm-cpu` | `vasco-da-gama` | COMPLETED | 00:00:15 | 8 | nenhum | 0:0 |
| 27350 | `gemm-gpu-cpu` | `pedro-alvares-cabral` | COMPLETED | 00:00:10 | 8 | nenhum | 0:0 |
| 27351 | `gemm-gpu1` | `pedro-alvares-cabral` | COMPLETED | 00:00:08 | 8 | `gres/gpu:1` | 0:0 |
| 27352 | `gemm-gpu2` | `pedro-alvares-cabral` | COMPLETED | 00:00:07 | 8 | `gres/gpu:2` | 0:0 |

Campanha 1 (referência, somente nó GPU, aprovada antes do A5): jobs 27345, 27346,
27347, todos COMPLETED com exit 0. Os resultados de 27350–27352 substituem 27345–27347
na consolidação (mesmo nó, mesma configuração).

Carga dos nós na janela (`CPUS(A/I/O/T)`): `bartolomeu-dias` 32/32/0/64,
`vasco-da-gama` 54/10/0/64, `pedro-alvares-cabral` 12/52/0/64.

> O metadado registra `gres=none` porque `SLURM_JOB_GRES` não é exportado pelo
> Slurm local; o valor real foi obtido de `scontrol show job`.

## 4. Validação numérica

| Item | Valor |
|---|---|
| Referência | GEMM CPU OpenBLAS (`cblas_sgemm`) executado no mesmo binário |
| Métrica de erro | erro absoluto máximo, elemento a elemento |
| Tolerância declarada | `0.05` (FP32, ordens de soma diferentes) |
| Erro medido N=2048 | `9.155273438e-05` |
| Erro medido N=4096 | `2.136230469e-04` |
| Status | **APROVADO** |

## 5. Validação de desempenho

Condição: **todos os nós compartilhados** na janela de medição. Números
**indicativos**, não janela controlada. Campanha 3: 3 jobs × 15 repetições por caso
(45 amostras). Speedups calculados contra a CPU do mesmo nó.

| Nó | N | Modo | n | Média (ms) | DP (ms) | CV % | GFLOP/s | Speedup |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `bartolomeu-dias` | 2048 | CPU | 45 | 39,353 | 0,262 | 0,67 | 436,6 ± 2,9 | — |
| `bartolomeu-dias` | 4096 | CPU | 45 | 327,849 | 1,318 | 0,40 | 419,2 ± 1,7 | — |
| `vasco-da-gama` | 2048 | CPU | 45 | 40,484 | 0,228 | 0,56 | 424,4 ± 2,4 | — |
| `vasco-da-gama` | 4096 | CPU | 45 | 315,491 | 2,452 | 0,78 | 435,7 ± 3,4 | — |
| `pedro-alvares-cabral` | 2048 | CPU | 45 | 40,775 | 1,430 | 3,51 | 421,8 ± 14,7 | 1,00× |
| `pedro-alvares-cabral` | 2048 | 1 GPU | 45 | 6,026 | 0,039 | 0,65 | 2.851,3 ± 18,5 | 6,77 ± 0,24× |
| `pedro-alvares-cabral` | 2048 | 2 GPUs | 45 | 3,013 | 0,004 | 0,12 | 5.702,8 ± 7,1 | 13,54 ± 0,47× |
| `pedro-alvares-cabral` | 4096 | CPU | 45 | 317,612 | 5,726 | 1,80 | 432,9 ± 7,7 | 1,00× |
| `pedro-alvares-cabral` | 4096 | 1 GPU | 45 | 47,807 | 0,161 | 0,34 | 2.874,9 ± 9,7 | 6,64 ± 0,12× |
| `pedro-alvares-cabral` | 4096 | 2 GPUs | 45 | 23,977 | 0,158 | 0,66 | 5.732,4 ± 38,3 | 13,25 ± 0,25× |

### End-to-end (1 GPU): H2D + kernel + D2H

| N | Média (ms) | DP (ms) | CV % | Speedup vs CPU |
|---:|---:|---:|---:|---:|
| 2048 | 9,994 | 0,042 | 0,42 | 4,08 ± 0,14× |
| 4096 | 63,345 | 0,158 | 0,25 | 5,01 ± 0,09× |

### CPU: comparação entre nós

| N | Nó | GFLOP/s (média ± dp) | CV | Relativo ao melhor |
|---:|---|---:|---:|---:|
| 2048 | `bartolomeu-dias` | 436,6 ± 2,9 | 0,67% | 1,000× |
| 2048 | `vasco-da-gama` | 424,4 ± 2,4 | 0,56% | 0,972× |
| 2048 | `pedro-alvares-cabral` | 421,8 ± 14,7 | 3,51% | 0,966× |
| 4096 | `vasco-da-gama` | 435,7 ± 3,4 | 0,78% | 1,000× |
| 4096 | `pedro-alvares-cabral` | 432,9 ± 7,7 | 1,80% | 0,994× |
| 4096 | `bartolomeu-dias` | 419,2 ± 1,7 | 0,40% | 0,962× |

- A ordem entre nós **muda com N** (bartolomeu lidera em 2048, vasco em 4096), e as
diferenças (0,6–3,8%) são da mesma ordem que a dispersão do nó GPU. Interpretação:
**não há evidência de diferença arquitetural**, apenas de carga concorrente.
- End-to-end = H2D + kernel + D2H. Em N=2048 as transferências somam 3,97 ms contra
6,03 ms de kernel (39,7% do tempo total).
- 2 GPUs no mesmo nó: **2,00 ± 0,01×** e **1,99 ± 0,01×** sobre 1 GPU.
- **Não** é speedup multi-nó; as duas placas compartilham CPU e memória host.

### Validação da estatística (T-009 a T-011)

- O binário passou a emitir `stddev_s`, `cv_pct`, `min_s`, `max_s` e `samples_s`
  (ou `*_kernel_s` nos modos GPU); conferido por inspeção direta do CSV.
- Cada caso tem **45 amostras** = 3 jobs × 15 repetições. O desvio padrão usa divisor
  n−1; a média de GFLOP/s é calculada por amostra, não a partir da média de tempo.
- `comparisons.csv` propaga a incerteza: σ(S)/S = √[(σ_tc/tc)² + (σ_tg/tg)²].
- A dispersão **entre jobs** é reportada separadamente da dispersão intra-job; na GPU
  ela é 0,001–0,111 ms, contra 1,7–5,4 ms no caminho CPU do nó GPU.

## 6. Metadados de execução

| Item | Valor verificado |
|---|---|
| Driver NVIDIA | 550.54.14 |
| GPU | 2 × NVIDIA A2, 15.356 MiB, compute capability 8.6 |
| UUID GPU 0 | `GPU-385b9e19-e5f5-f8bd-d292-5311639b39be` |
| UUID GPU 1 | `GPU-20bac86e-1fa0-f5c5-afd2-e6ad5f6f911c` |
| `nvcc` | 12.4.131 (CUDA 12.4) |
| OpenBLAS | 0.3.26 `threads=openmp` |
| Threads | `OMP_NUM_THREADS=8`, `OPENBLAS_NUM_THREADS=8` |
| `CUDA_VISIBLE_DEVICES` | `0` (1 GPU), `0,1` (2 GPUs), `none` (CPU) |

Arquivos: `reports/metadata-*.txt`, `reports/*.out`, `reports/*.err`.

## 7. Limitações

- Todos os nós estavam compartilhados; `vasco-da-gama` com 54/64 CPUs alocadas.
- Uma única janela de medição: as 45 amostras por caso vêm de uma janela de poucos
  minutos; não capturam variação entre dias nem mudança de vizinhança no nó.
- Sem janela exclusiva: a comparação entre nós mistura efeito de hardware (nulo,
  pois o modelo é o mesmo) com efeito de carga concorrente.
- Transferências H2D/D2H paginadas (`cudaMemcpy`), sem pinned memory ou streams.
- Apenas FP32 e GEMM quadrado; não cobre outros padrões de acesso.
- 2 GPUs no mesmo nó, sem MPI nem comunicação entre nós.
- Multi-nó MPI não foi executado: `openmpi@5.0.3` está instalado, mas exigiria novo
  alvo de compilação (Gate A5).
- `gres=none` no metadado é limitação do Slurm local; usar `scontrol` para o GRES real.
- A comparação entre nós usa o caminho CPU; não há benchmark de rede entre nós.

## 8. Pendências de validação

| ID | O que falta | Bloqueio | Como desbloquear |
|---|---|---|---|
| PEND-001 | repetir em janela exclusiva | disponibilidade dos nós | solicitar `--exclusive` nos 3 nós e repetir |
| PEND-002 | medir com pinned memory/streams | mudança de escopo no código | abrir Gate A5 e justificar |
| PEND-003 | benchmark multi-nó MPI | novo alvo de compilação | `openmpi@5.0.3` já instalado; abrir Gate A5/A3 |

## 9. Significado dos status

| Status | Significado |
|---|---|
| APROVADO | executado, critério atingido, evidência disponível |
| REPROVADO | executado, critério não atingido |
| INCONCLUSIVO | executado em condição que impede julgamento |
| NÃO EXECUTADO | planejado e não executado, com justificativa |
| PENDENTE | bloqueado por hardware/autorização; nunca equivale a aprovação |
