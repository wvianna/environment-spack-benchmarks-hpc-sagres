# Relatório de Benchmark — GEMM FP32 em CPU e GPU

> **Cluster:** Escola de Sagres · **Data:** 2026-12-12 · **Campanha:** 3 (estatística)
> **Nós:** `bartolomeu-dias`, `vasco-da-gama`, `pedro-alvares-cabral`
> **Ambiente:** `bench-cpu-gpu` (`spack.yaml` + `spack.lock`) · Spack 0.23.1
> **Job IDs:** 27353–27367 (15 jobs, todos `COMPLETED`, exit 0)

## 1. Resumo executivo

Medimos a multiplicação de matrizes densas em precisão simples ($C = A \cdot B$, FP32)
com o **mesmo binário** em três modos: CPU com OpenBLAS, 1 GPU e 2 GPUs com cuBLAS.

| Configuração | $N$ | Tempo médio (ms) | Desvio padrão (ms) | GFLOP/s | Speedup vs CPU |
|---|---:|---:|---:|---:|---:|
| CPU (`bartolomeu-dias`) | 2048 | 39,353 | 0,262 | 436,6 ± 2,9 | 1,00× |
| CPU (`vasco-da-gama`) | 2048 | 40,484 | 0,228 | 424,4 ± 2,4 | — |
| CPU (`pedro-alvares-cabral`) | 2048 | 40,775 | 1,430 | 421,8 ± 14,7 | 1,00× |
| 1 GPU A2 (kernel) | 2048 | 6,026 | 0,039 | 2.851,3 ± 18,5 | **6,77 ± 0,24×** |
| 1 GPU A2 (end-to-end) | 2048 | 9,994 | 0,042 | — | 4,08 ± 0,14× |
| 2 GPUs A2 (kernel) | 2048 | 3,013 | 0,004 | 5.702,8 ± 7,1 | **13,54 ± 0,47×** |
| CPU (`bartolomeu-dias`) | 4096 | 327,849 | 1,318 | 419,2 ± 1,7 | — |
| CPU (`vasco-da-gama`) | 4096 | 315,491 | 2,452 | 435,7 ± 3,4 | — |
| CPU (`pedro-alvares-cabral`) | 4096 | 317,612 | 5,726 | 432,9 ± 7,7 | 1,00× |
| 1 GPU A2 (kernel) | 4096 | 47,807 | 0,161 | 2.874,9 ± 9,7 | **6,64 ± 0,12×** |
| 1 GPU A2 (end-to-end) | 4096 | 63,345 | 0,158 | — | 5,01 ± 0,09× |
| 2 GPUs A2 (kernel) | 4096 | 23,977 | 0,158 | 5.732,4 ± 38,3 | **13,25 ± 0,25×** |

Três conclusões sustentadas pelos dados:

1. **A GPU compensa, mas menos do que o número do kernel sugere.** O ganho de kernel é
   ~6,7×; incluindo as transferências, cai para 4,1× ($N=2048$) e 5,0× ($N=4096$).
2. **O segundo dispositivo escala quase linearmente:** 2,00 ± 0,01× sobre 1 GPU
   ($N=2048$) e 1,99 ± 0,01× ($N=4096$) — eficiência de ~99,6%.
3. **O cluster é homogêneo na CPU, mas a carga alheia pesa:** os três nós têm dispersão
   de 0,4–3,5%, e o nó GPU, mais ocupado, é o mais ruidoso.

## 2. Arquitetura do experimento

```mermaid
flowchart LR
    subgraph LOGIN["mgt1 — login (planejamento)"]
        S1["spack concretize --reuse"] --> S2["spack.lock"]
        S2 --> S3["build.sh<br/>1 binário único"]
    end

    subgraph CPU["Partição cpu"]
        C1["bartolomeu-dias<br/>64 CPU · sem GPU"]
        C2["vasco-da-gama<br/>64 CPU · sem GPU"]
    end

    subgraph GPU["Partição gpu"]
        G1["pedro-alvares-cabral<br/>64 CPU · 2 × A2"]
    end

    S3 -->|sbatch -w| C1
    S3 -->|sbatch -w| C2
    S3 -->|sbatch| G1

    C1 --> R["reports/&lt;modo&gt;-&lt;nó&gt;-&lt;jobid&gt;.csv<br/>+ metadata-*.txt"]
    C2 --> R
    G1 --> R
    R --> A["summarize.py<br/>statistics + speedups"]
    A --> O["results.csv · comparisons.csv · summary.md"]
```

Todos os nós têm o mesmo hardware: AMD EPYC 7302 (2 sockets, 16 cores, 64 CPUs com SMT),
251 GiB de RAM, Rocky Linux 8.9. O nó GPU adiciona 2 × NVIDIA A2 (GA107, `sm_86`,
15.356 MiB, driver 550.54.14).

**Por que `target=zen` no manifesto:** os pacotes já instalados na árvore do usuário
foram construídos para `zen`. O nó de login detecta `zen2`; sem fixar o alvo, o
concretizador tentaria reinstalar `openblas` desnecessariamente.

## 3. Procedimento de medição

```mermaid
sequenceDiagram
    autonumber
    participant SL as Slurm
    participant J as Job (nó)
    participant B as gemm_bench
    participant HS as Hipótese de medida

    SL->>J: aloca 8 CPUs (+ GPU se pedido)
    J->>J: ativa ambiente Spack do lock
    J->>J: exporta OMP/OPENBLAS = 8 threads
    J->>B: --mode <cpu|gpu|multi-gpu> --n N --reps 15
    B->>B: aloca A, B, C (sementes fixas 42 e 1337)
    B->>B: execução de aquecimento (descartada)
    loop 15 repetições medidas
        B->>HS: t0
        B->>B: cblas_sgemm / cublasSgemm
        B->>HS: t1 (após sincronizar a GPU)
        B->>HS: registra t1 − t0
    end
    B->>B: mediana, média, desvio padrão (n−1), mín, máx, CV
    B->>B: valida contra referência CPU (erro absoluto máximo)
    B-->>J: linha CSV com estatísticas + amostras
```

### Desenho estatístico

```mermaid
flowchart TB
    CAMP["Campanha 3"] --> R1["REPEATS = 3<br/>jobs independentes"]
    R1 --> RJ["Job 27353 · 27358 · 27363<br/>(mesmo nó, mesmo N, mesmo modo)"]
    RJ --> M["REPS = 15<br/>repetições dentro do job"]
    M --> P["45 amostras pooled<br/>por (nó, N, modo)"]
    P --> D1["Dispersão intra-job<br/>ruído de curto prazo"]
    RJ --> D2["Dispersão entre jobs<br/>sensibilidade à carga do nó"]
```

Dois níveis de repetição permitem separar **ruído de medição** (variação entre as 15
repetições de um mesmo processo) de **repetibilidade entre execuções** (variação entre
jobs distintos, que pegam estados de carga diferentes do nó).

### Fórmulas usadas

Média, desvio padrão amostral e coeficiente de variação:

$$
\bar{t} = \frac{1}{n}\sum_{i=1}^{n} t_i, \qquad
s = \sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(t_i-\bar{t})^2}, \qquad
\mathrm{CV} = 100\,\frac{s}{\bar{t}}
$$

Desempenho e sua dispersão (GFLOP/s é calculado **por amostra**, não a partir da média
de tempo, porque $1/t$ é não linear):

$$
P_i = \frac{2N^3}{t_i \cdot 10^9}, \qquad
\bar{P} = \frac{1}{n}\sum_i P_i \;\pm\; s_P
$$

Propagação de incerteza no speedup, assumindo medidas independentes:

$$
\frac{\sigma_S}{S} = \sqrt{\left(\frac{s_{tc}}{\bar{t}_c}\right)^2 +
\left(\frac{s_{tg}}{\bar{t}_g}\right)^2}
$$

## 4. Resultados

### 4.1 GFLOP/s por configuração

```mermaid
xychart-beta
    title "GFLOP/s — N = 2048 (média de 45 amostras)"
    x-axis ["CPU bartolomeu", "CPU vasco", "CPU pedro", "1 GPU", "2 GPUs"]
    y-axis "GFLOP/s" 0 --> 6200
    bar [436.6, 424.4, 421.8, 2851.3, 5702.8]
```

```mermaid
xychart-beta
    title "GFLOP/s — N = 4096 (média de 45 amostras)"
    x-axis ["CPU bartolomeu", "CPU vasco", "CPU pedro", "1 GPU", "2 GPUs"]
    y-axis "GFLOP/s" 0 --> 6200
    bar [419.2, 435.7, 432.9, 2874.9, 5732.4]
```

A GPU estabiliza em ~2.870 GFLOP/s por dispositivo e ~5.700 GFLOP/s com dois. Esse
patamar é cerca de **63% do pico FP32 teórico de uma A2** (~4,5 TFLOP/s), coerente com
cuBLAS em matrizes deste tamanho — muito acima do que um kernel ingênuo atingiria.

### 4.2 Speedup e sua incerteza

| Comparação | $N=2048$ | $N=4096$ |
|---|---:|---:|
| CPU → 1 GPU (kernel) | **6,77 ± 0,24×** | **6,64 ± 0,12×** |
| CPU → 1 GPU (end-to-end) | 4,08 ± 0,14× | 5,01 ± 0,09× |
| CPU → 2 GPUs (kernel) | **13,54 ± 0,47×** | **13,25 ± 0,25×** |
| 1 GPU → 2 GPUs | 2,00 ± 0,01× | 1,99 ± 0,01× |

```mermaid
flowchart LR
    A["CPU<br/>100%"] -->|"kernel 6,7×"| B["1 GPU<br/>≈670%"]
    B -->|"2º dispositivo<br/>+99,6%"| C["2 GPUs<br/>≈1.335%"]
    A -.->|"com transferências<br/>4,1–5,0×"| D["Ganho real<br/>≈410–500%"]

    style A fill:#e8f0fe,stroke:#4a6fa5
    style B fill:#e6f4ea,stroke:#3f7d4f
    style C fill:#dff3e3,stroke:#2f6b3d
    style D fill:#fff4e5,stroke:#b07b2f
```

### 4.3 Onde o tempo vai (1 GPU, end-to-end)

```mermaid
pie showData
    title "N = 2048 — tempo até o resultado em memória host"
    "H2D (envio)" : 2.586
    "Kernel cuBLAS" : 6.026
    "D2H (retorno)" : 1.382
```

```mermaid
pie showData
    title "N = 4096 — tempo até o resultado em memória host"
    "H2D (envio)" : 10.270
    "Kernel cuBLAS" : 47.807
    "D2H (retorno)" : 5.268
```

| $N$ | H2D | Kernel | D2H | End-to-end | Fração de transferência |
|---:|---:|---:|---:|---:|---:|
| 2048 | 2,586 ms (25,9%) | 6,026 ms (60,3%) | 1,382 ms (13,8%) | 9,994 ± 0,042 ms | **39,7%** |
| 4096 | 10,270 ms (16,2%) | 47,807 ms (75,5%) | 5,268 ms (8,3%) | 63,345 ± 0,158 ms | **24,5%** |

Em $N=2048$ quase **40% do tempo** é cópia de memória. Isso explica por que o speedup
end-to-end (4,08×) é bem menor que o de kernel (6,77×). Com *pinned memory* e streams,
essa fração cairia — mas isso exige mudança de código (Gate A5) e não foi medido aqui.

### 4.4 Comparação entre nós (caminho CPU)

| $N$ | Nó | GFLOP/s (média ± dp) | CV | Relativo ao melhor |
|---:|---|---:|---:|---:|
| 2048 | `bartolomeu-dias` | 436,6 ± 2,9 | 0,67% | 1,000× |
| 2048 | `vasco-da-gama` | 424,4 ± 2,4 | 0,56% | 0,972× |
| 2048 | `pedro-alvares-cabral` | 421,8 ± 14,7 | 3,51% | 0,966× |
| 4096 | `vasco-da-gama` | 435,7 ± 3,4 | 0,78% | 1,000× |
| 4096 | `pedro-alvares-cabral` | 432,9 ± 7,7 | 1,80% | 0,994× |
| 4096 | `bartolomeu-dias` | 419,2 ± 1,7 | 0,40% | 0,962× |

```mermaid
flowchart TB
    subgraph HOM["Hardware idêntico nos 3 nós"]
        H1["EPYC 7302 · 64 CPU · 251 GiB"]
    end
    HOM --> V1["bartolomeu-dias<br/>32/64 CPU ocupadas<br/>CV 0,40–0,67%"]
    HOM --> V2["vasco-da-gama<br/>54/64 CPU ocupadas<br/>CV 0,56–0,78%"]
    HOM --> V3["pedro-alvares-cabral<br/>12/64 CPU ocupadas<br/>CV 1,80–3,51%"]
    V3 --> N1["maior variância:<br/>CPU divide o nó com jobs de GPU"]
```

A ordem entre nós **muda com $N$** (bartolomeu lidera em 2048, vasco em 4096), e as
diferenças (0,6–3,8%) são menores que a dispersão do nó GPU. Interpretação correta:
**não há evidência de diferença arquitetural**; há diferença de carga concorrente.

### 4.5 Repetibilidade entre jobs

| Nó | $N$ | Modo | dp entre medianas dos 3 jobs |
|---|---:|---|---:|
| `bartolomeu-dias` | 2048 | CPU | 0,102 ms |
| `bartolomeu-dias` | 4096 | CPU | 1,323 ms |
| `vasco-da-gama` | 2048 | CPU | 0,227 ms |
| `vasco-da-gama` | 4096 | CPU | 2,759 ms |
| `pedro-alvares-cabral` | 2048 | CPU | 1,725 ms |
| `pedro-alvares-cabral` | 4096 | CPU | 5,396 ms |
| `pedro-alvares-cabral` | 2048 | 1 GPU | 0,025 ms |
| `pedro-alvares-cabral` | 4096 | 1 GPU | 0,111 ms |
| `pedro-alvares-cabral` | 2048 | 2 GPUs | 0,001 ms |
| `pedro-alvares-cabral` | 4096 | 2 GPUs | 0,018 ms |

A GPU é **muito mais repetível entre jobs** que a CPU no mesmo nó (0,001–0,111 ms contra
1,7–5,4 ms). Isso é esperado: o kernel da GPU roda em um acelerador dedicado, enquanto o
OpenBLAS disputa as 64 CPUs do nó com outros usuários.

## 5. Validação numérica

| Item | $N=2048$ | $N=4096$ |
|---|---:|---:|
| Referência | GEMM OpenBLAS na CPU | idem |
| Métrica | erro absoluto máximo | idem |
| Tolerância declarada | 0,05 | 0,05 |
| Erro medido (1 GPU) | 9,16e-05 | 2,14e-04 |
| Erro medido (2 GPUs) | 9,16e-05 | 2,14e-04 |
| Margem até a tolerância | ~546× | ~234× |
| Status | **APROVADO** | **APROVADO** |

O erro vem da ordem de soma diferente entre `cblas_sgemm` e `cublasSgemm` em FP32 — é
esperado e não indica bug. O binário aborta com código 3 se o erro exceder 0,05 ou se o
resultado contiver `NaN`/`inf`.

## 6. Validade e limitações

```mermaid
flowchart TB
    Q{"Podemos publicar<br/>como medição controlada?"}
    Q -->|"não"| L1["Nós compartilhados:<br/>outros usuários alocaram<br/>até 54/64 CPUs"]
    Q -->|"não"| L2["Uma janela de medição:<br/>sem análise entre dias"]
    Q -->|"não"| L3["Transferências paginadas:<br/>sem pinned memory/streams"]
    Q -->|"não"| L4["2 GPUs no mesmo nó:<br/>não é multi-nó"]
    L1 --> A["Números são<br/>INDICATIVOS"]
    L2 --> A
    L3 --> A
    L4 --> A
    A --> B["Para publicação:<br/>repetir com --exclusive"]
```

Limitações registradas:

- **Contenção:** todos os nós estavam em produção. `vasco-da-gama` com 54/64 CPUs
  ocupadas; `pedro-alvares-cabral` com 12/64. Os CVs refletem isso.
- **Uma janela:** as 45 amostras por caso vêm de uma única janela de ~1 minuto; não
  capturam variação diária, térmica sazonal ou mudança de vizinhança.
- **Precisão única:** só FP32. Não medimos FP64, TF32 nem FP16.
- **Formato único:** GEMM quadrado denso. Não cobre banda de memória, esparso ou
  batched GEMM.
- **Sem MPI:** o modo 2 GPUs divide linhas dentro do mesmo nó; não há comunicação entre
  nós. `openmpi@5.0.3` está instalado, mas não foi usado.
- **Transferências paginadas:** `cudaMemcpy` síncrono, sem `cudaMallocHost` nem streams.
- **GRES nos metadados:** `SLURM_JOB_GRES` não é exportado pelo Slurm local, então o
  metadata mostra `gres=none`; o valor real vem de `scontrol show job`.

## 7. Como reproduzir

```bash
cd bench-cpu-gpu

# 1. ambiente (reutiliza pacotes já instalados)
spack -e . find                 # 3 specs [+] + 1 externo [e]

# 2. binário único
./scripts/build.sh

# 3. coleta: 5 configurações × 3 jobs × 15 repetições
N_LIST="2048 4096" REPS=15 REPEATS=3 ./scripts/submit-all.sh

# 4. consolidação estatística
python3 scripts/summarize.py reports
```

Saídas em `reports/`:

| Arquivo | Conteúdo |
|---|---|
| `results.csv` | uma linha por (nó, N, modo): jobs, n, mediana, média, dp, CV, mín, máx, GFLOP/s, dp entre jobs, amostras |
| `comparisons.csv` | speedups com desvio padrão propagado e speedup end-to-end |
| `summary.md` | as mesmas tabelas em Markdown |
| `metadata-*.txt` | nó, job, partição, threads, OpenBLAS, `nvcc`, driver, UUIDs das GPUs |

Para repetir em janela controlada, acrescente `--exclusive` ao `sbatch` em
`jobs/cpu-node.sbatch` e `jobs/gpu-one.sbatch` (Gate A4).

## 8. Conclusão

Para GEMM FP32 neste cluster:

- **1 GPU A2** entrega **6,6–6,8×** o desempenho da CPU em tempo de kernel, mas
  **4,1–5,0×** quando se inclui a cópia de memória — o ganho depende do tamanho do
  problema, porque a fração de transferência cai de 39,7% ($N=2048$) para 24,5%
  ($N=4096$).
- **2 GPUs A2** entregam **13,3–13,5×** a CPU, com escalonamento quase perfeito
  (1,99–2,00× sobre uma GPU).
- O **erro numérico** fica ~2–3 ordens de grandeza abaixo da tolerância adotada.
- O **cluster é homogêneo**; a variabilidade observada é dominada pela carga
  concorrente, não pelo hardware. O caminho CPU no nó GPU é o mais ruidoso
  (CV até 3,5%).

**Recomendação para publicação:** repetir a campanha com `--exclusive` nos três nós e
registrar a carga do nó no início e no fim de cada job. As estatísticas já estão
instrumentadas — basta reexecutar `submit-all.sh` e `summarize.py`.
