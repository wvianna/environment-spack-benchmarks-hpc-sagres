# VALIDATION-REPORT — benchmark GEMM FP32 CPU vs GPU

> Data: **2026-12-12** · Nó de login: `mgt1` · Nós de cálculo: `bartolomeu-dias`,
> `vasco-da-gama`, `pedro-alvares-cabral`
> Ambiente: `bench-cpu-gpu` (por diretório) · Lock: gerado em 2026-12-12 14:30 · Spack 0.23.1
> Escopo: validar o ambiente, o binário e a execução GEMM em CPU (3 nós), 1 GPU e 2 GPUs.
> Fora de escopo: janela exclusiva, multi-nó MPI, outras precisões.

## 1. Resumo

| Status | Quantidade |
|---|---|
| APROVADO | 7 |
| REPROVADO | 0 |
| INCONCLUSIVO | 1 |
| NÃO EXECUTADO | 0 |
| PENDENTE | 0 |

**Conclusão:** o ambiente reutilizou todos os pacotes instalados, o mesmo binário
funcionou em três nós e em 1/2 GPUs, e os resultados numéricos ficaram dentro da
tolerância. A **comparação de desempenho é indicativa**, porque todos os nós estavam
compartilhados; para publicação em janela controlada, repetir com nó exclusivo.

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

Campanha 2 (multi-nó, aprovada em A5/A4):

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
**indicativos**, não janela controlada. Speedups calculados contra a CPU do mesmo nó.

| Nó | N | CPU (ms) | CPU GFLOP/s | GPU1 kernel (ms) | GPU1 GFLOP/s | GPU1 e2e (ms) | Speedup kernel | Speedup e2e | GPU2 kernel (ms) | GPU2 GFLOP/s | Speedup GPU2 | GPU2/GPU1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bartolomeu-dias` | 2048 | 39,12 | 439,17 | — | — | — | — | — | — | — | — | — |
| `bartolomeu-dias` | 4096 | 312,12 | 440,34 | — | — | — | — | — | — | — | — | — |
| `vasco-da-gama` | 2048 | 40,64 | 422,78 | — | — | — | — | — | — | — | — | — |
| `vasco-da-gama` | 4096 | 318,50 | 431,51 | — | — | — | — | — | — | — | — | — |
| `pedro-alvares-cabral` | 2048 | 40,39 | 425,30 | 5,99 | 2.868,04 | 9,95 | 6,74× | 4,06× | 3,01 | 5.699,80 | 13,40× | 1,99× |
| `pedro-alvares-cabral` | 4096 | 314,27 | 437,33 | 47,66 | 2.883,79 | 63,23 | 6,59× | 4,97× | 24,04 | 5.718,10 | 13,08× | 1,98× |

### CPU: comparação entre nós

| N | Nó | CPU (ms) | GFLOP/s | Relativo ao melhor |
|---:|---|---:|---:|---:|
| 2048 | `bartolomeu-dias` | 39,12 | 439,17 | 1,000× |
| 2048 | `pedro-alvares-cabral` | 40,39 | 425,30 | 0,968× |
| 2048 | `vasco-da-gama` | 40,64 | 422,78 | 0,963× |
| 4096 | `bartolomeu-dias` | 312,12 | 440,34 | 1,000× |
| 4096 | `pedro-alvares-cabral` | 314,27 | 437,33 | 0,993× |
| 4096 | `vasco-da-gama` | 318,50 | 431,51 | 0,980× |

- A dispersão entre nós foi de **3,7%** (N=2048) e **2,0%** (N=4096), compatível com
  hardware idêntico sob carga diferente; não indica diferença arquitetural.
- End-to-end = H2D + kernel + D2H. Para N=2048, as transferências dominam:
  2,73 ms + 1,38 ms contra 6,00 ms de kernel.
- 2 GPUs no mesmo nó tiveram eficiência de **1,99×** (N=2048) e **1,98×** (N=4096)
  sobre 1 GPU — praticamente linear para a divisão por linhas.
- **Não** é speedup multi-nó; as duas placas compartilham CPU e memória host.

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
- Uma única campanha de 7 repetições; não há análise de variância entre janelas.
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
