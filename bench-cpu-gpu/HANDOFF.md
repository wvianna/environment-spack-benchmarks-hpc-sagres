# HANDOFF — benchmark GEMM CPU vs GPU

> Última atualização: **2026-12-12 14:40 -03**
> Estado geral: ambiente reutilizado, binário compilado e 8 jobs concluídos em 3 nós;
> falta apenas repetir em janela exclusiva para tratar o desempenho como medição controlada.
> Sessão/agente: GitHub Copilot · Nó de trabalho: `mgt1`

## 1. Identificação

- Projeto: `bench-cpu-gpu`
- Diretório: `/home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu`
- Responsável: `william.vianna`
- Regras permanentes: skill `spack-hpc-environment` (`.agents/skills/spack-hpc-environment/SKILL.md`)

## 2. Objetivo do usuário

Criar um ambiente Spack e executar benchmark HPC comparando CPU e GPU no cluster
Escola de Sagres.

## 3. Requisitos originais

| ID | Requisito | Tipo | Status |
|---|---|---|---|
| FR-001 | Criar ambiente Spack reprodutível (`spack.yaml` + `spack.lock`) | funcional | CONCLUÍDO |
| FR-002 | Compilar benchmark GEMM FP32 com CPU e GPU | funcional | CONCLUÍDO |
| FR-003 | Comparar CPU vs 1 GPU e 2 GPUs | funcional | CONCLUÍDO |
| FR-004 | Permitir uso de todos os nós do HPC | funcional | CONCLUÍDO (A5) |
| NFR-001 | Não alterar infraestrutura institucional | não funcional | CONCLUÍDO |
| NFR-002 | Reutilizar pacotes instalados, sem reinstalar | não funcional | CONCLUÍDO |
| NFR-003 | Registrar metadados e evidências | não funcional | CONCLUÍDO |
| CA-001 | Erro numérico GPU × CPU < 0,05 | aceitação | CONCLUÍDO (`9,16e-05` / `2,14e-04`) |
| CA-002 | Jobs concluírem com exit 0 | aceitação | CONCLUÍDO (3/3) |

## 4. Arquitetura da infraestrutura

- Login: `mgt1`. Cálculo: `bartolomeu-dias` e `vasco-da-gama` (partição `cpu`),
  `pedro-alvares-cabral` (partição `gpu`, `gpu:2`).
- Todos os nós: 64 CPUs, 257 GB, AMD EPYC 7302; GPU node com 2 × NVIDIA A2 `sm_86`,
  driver 550.54.14.
- Slurm 23.11.8; submissão a partir da raiz do projeto.
- Detalhes: `docs/CLUSTER-INVENTORY.md`.

## 4.1 Escopo multi-nó (Gate A5)

- Jobs **não** fixam nó; o job de CPU recebe `sbatch -w <no>` em `submit-all.sh`.
- `NODES` permite restringir; `SKIP_GPU=1` faz apenas CPU.
- CSVs incluem o nó no nome; `summarize.py` lê o nó do `metadata-*.txt`.
- `spack.yaml`/`spack.lock` inalterados; nenhuma reinstalação.

## 5. Inventário realizado

- Arquivo: `docs/CLUSTER-INVENTORY.md`
- Data: 2026-12-12 14:24 -03
- Comandos: `inspect-hpc.sh`, `inspect-spack.sh`
- Não verificado no login: GPU em tempo real (confirmada nos jobs).

## 6. Estado do Spack

| Item | Valor |
|---|---|
| Versão | 0.23.1 |
| Raiz | `/opt/software/spack` (somente leitura) |
| `install_tree` | `/home/william.vianna/spack` |
| Compiladores | `gcc@8.5.0` |
| Ambiente | `bench-cpu-gpu` (por diretório) |
| Lock | presente, 48.937 bytes, gerado em 2026-12-12 14:30 |

## 7. Especificações do ambiente

```yaml
specs:
- cmake@3.27.9
- ninja@1.11.1
- openblas@0.3.26 threads=openmp
- cuda@12.4.1
```

`target=zen` fixado em `packages:all` para reutilizar os binários existentes.

## 8. Pacotes solicitados

| Pacote | Motivo | Origem |
|---|---|---|
| `cmake@3.27.9` | build do benchmark | usuário/ambiente |
| `ninja@1.11.1` | backend de build | usuário/ambiente |
| `openblas@0.3.26 threads=openmp` | GEMM CPU | usuário/ambiente |
| `cuda@12.4.1` | cuBLAS/nvcc | externo institucional |

## 9. Pacotes instalados

| Pacote | Versão | Variantes | Prefixo | Status |
|---|---|---|---|---|
| cmake | 3.27.9 | — | `~/spack/linux-rocky8-zen/gcc-8.5.0/...` | CONCLUÍDO (reutilizado) |
| ninja | 1.11.1 | — | `~/spack/linux-rocky8-zen/gcc-8.5.0/...` | CONCLUÍDO (reutilizado) |
| openblas | 0.3.26 | `threads=openmp` | `~/spack/linux-rocky8-zen/gcc-8.5.0/openblas-0.3.26-hfd4...` | CONCLUÍDO (reutilizado) |

Nenhum `spack install` foi executado.

## 10. Pacotes externos reutilizados

| Pacote | Versão | Prefixo | Justificativa |
|---|---|---|---|
| cuda | 12.4.1 | `/opt/software/spack/opt/spack/linux-rocky8-zen/gcc-8.5.0/cuda-12.4.1-keiif6ssnp6ie2fldnbjbhuh2j55isb7` | institucional, compatível com driver 550.54.14 |

## 11. Versões e dependências relevantes

- Compilador: `gcc@8.5.0`; CUDA `12.4.131`; driver `550.54.14`.
- OpenBLAS `0.3.26 threads=openmp`; `OMP_NUM_THREADS=8`.
- GPU: 2 × A2, 15.356 MiB, compute capability 8.6.
- UUIDs: `GPU-385b9e19-e5f5-f8bd-d292-5311639b39be` e
  `GPU-20bac86e-1fa0-f5c5-afd2-e6ad5f6f911c`.

## 12. Arquivos criados

- `spack.yaml` — intenção, externo CUDA, `target=zen`.
- `spack.lock` — concretização.
- `CMakeLists.txt` — C++17 + CUDA, `sm_86`.
- `src/gemm_bench.cpp` — benchmark (reutilizado do projeto verificado).
- `scripts/env-common.sh` — ativação + prefixo CUDA via lock.
- `scripts/build.sh` — build CMake/Ninja.
- `scripts/slurm-common.sh` — threads, build e metadados.
- `scripts/submit-all.sh` — submissão em todos os nós (CPU por nó + GPU).
- `scripts/summarize.py` — consolida CSVs por nó (lê nó do metadata).
- `scripts/make_figures.py` — gera as figuras PNG do relatório a partir de `results.csv`.
- `docs/images/fig*.png` — figuras versionadas (alto contraste, legenda, barras de erro).
- `jobs/cpu-node.sbatch` — CPU em nó arbitrário da partição `cpu`.
- `jobs/gpu-cpu.sbatch`, `jobs/gpu-one.sbatch`, `jobs/gpu-two.sbatch`.
- `docs/CLUSTER-INVENTORY.md`, `docs/PROJECT-STATUS.md`,
  `docs/INSTALLATION-LOG.md`, `docs/VALIDATION-REPORT.md`.
- `docs/BENCHMARK-REPORT.md` — relatório ilustrado com diagramas Mermaid.
- `artigo/` — artigo científico em LaTeX (`main.tex`, `sections/`, `references.bib`,
  diagramas TikZ em `figures/`) e `artigo/main.pdf` compilado, versionado.
- `README.md`, `.gitignore`, `HANDOFF.md`.
- `reports/` — CSVs com amostras, metadados e logs (não versionado);
  `reports/archive-campaign-1-2/` preserva as campanhas sem amostras.

## 13. Arquivos modificados

- Nenhum arquivo de terceiros ou institucional foi modificado.
- Nenhuma configuração global do Spack foi alterada.

## 14. Comandos executados (que mudaram estado)

```bash
# 2026-12-12 14:26 — A1/A2 aprovado
mkdir -p bench-cpu-gpu/{src,scripts,jobs,reports,docs}
cp ~/spack/env/src/gemm_bench.cpp bench-cpu-gpu/src/
cp ~/spack/env/CMakeLists.txt bench-cpu-gpu/
chmod +x bench-cpu-gpu/scripts/*.sh bench-cpu-gpu/jobs/*.sbatch

# 2026-12-12 14:30 — A1/A2 aprovado
spack -e . concretize -f

# 2026-12-12 14:31 — A3 aprovado
./scripts/build.sh

# 2026-12-12 14:32 — A4 aprovado (campanha 1, nó GPU)
N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh

# 2026-12-12 14:37 — A5 + A4 aprovados (campanha 2, multi-nó)
N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh

# 2026-12-12 14:38 — consolidação (leitura)
python3 scripts/summarize.py reports
```

## 15. Aprovações recebidas

| Gate | Data | Escopo | Decisão |
|---|---|---|---|
| A1/A2 | 2026-12-12 14:26 | criar projeto e concretizar sem instalar | APROVADO |
| A3 | 2026-12-12 14:31 | compilar apenas o binário local | APROVADO |
| A4 | 2026-12-12 14:32 | submeter 3 jobs em `pedro-alvares-cabral` | APROVADO |
| A5 | 2026-12-12 14:35 | permitir outros nós; sem reinstalar | APROVADO |
| A4 | 2026-12-12 14:37 | submeter 5 jobs nos 3 nós + GPUs | APROVADO |
| A5 | 2026-12-12 15:05 | instrumentar amostras e desvio padrão (código) | APROVADO |
| A3 | 2026-12-12 15:11 | recompilar binário instrumentado | APROVADO |
| A4 | 2026-12-12 15:13 | submeter 15 jobs (REPS=15, REPEATS=3) | APROVADO |

## 16. Testes realizados

| ID | Teste | Comando | Data | Resultado |
|---|---|---|---|---|
| T-001 | concretização/reuso | `spack -e . concretize -f` | 14:30 | APROVADO |
| T-002 | build/link | `./scripts/build.sh` | 14:31 | APROVADO |
| T-003 | CPU `bartolomeu-dias` | job 27348 | 14:37 | APROVADO |
| T-004 | CPU `vasco-da-gama` | job 27349 | 14:37 | APROVADO |
| T-005 | CPU `pedro-alvares-cabral` | job 27350 | 14:37 | APROVADO |
| T-006 | 1 GPU | job 27351 | 14:37 | APROVADO |
| T-007 | 2 GPUs | job 27352 | 14:37 | APROVADO |
| T-008 | janela controlada | — | — | INCONCLUSIVO |
| T-009 | instrumentação estatística | build + inspeção de CSV | 15:12 | APROVADO |
| T-010 | campanha 3 (15 jobs) | jobs 27353–27367 | 15:13 | APROVADO |
| T-011 | consolidação estatística | `summarize.py` | 15:16 | APROVADO |

> Campanha 1 (jobs 27345–27347) e campanha 2 (27348–27352) concluíram com exit 0;
> as evidências foram arquivadas em `reports/archive-campaign-1-2/` porque não tinham
> amostras individuais.

## 17. Resultados (campanha 3: 45 amostras por caso)

| Nó | Configuração | N | Média (ms) | DP (ms) | GFLOP/s | Speedup |
|---|---|---:|---:|---:|---:|---:|
| `bartolomeu-dias` | CPU | 2048 | 39,353 | 0,262 | 436,6 ± 2,9 | — |
| `bartolomeu-dias` | CPU | 4096 | 327,849 | 1,318 | 419,2 ± 1,7 | — |
| `vasco-da-gama` | CPU | 2048 | 40,484 | 0,228 | 424,4 ± 2,4 | — |
| `vasco-da-gama` | CPU | 4096 | 315,491 | 2,452 | 435,7 ± 3,4 | — |
| `pedro-alvares-cabral` | CPU | 2048 | 40,775 | 1,430 | 421,8 ± 14,7 | 1,00× |
| `pedro-alvares-cabral` | 1 GPU kernel | 2048 | 6,026 | 0,039 | 2.851,3 ± 18,5 | 6,77 ± 0,24× |
| `pedro-alvares-cabral` | 1 GPU e2e | 2048 | 9,994 | 0,042 | — | 4,08 ± 0,14× |
| `pedro-alvares-cabral` | 2 GPUs kernel | 2048 | 3,013 | 0,004 | 5.702,8 ± 7,1 | 13,54 ± 0,47× |
| `pedro-alvares-cabral` | CPU | 4096 | 317,612 | 5,726 | 432,9 ± 7,7 | 1,00× |
| `pedro-alvares-cabral` | 1 GPU kernel | 4096 | 47,807 | 0,161 | 2.874,9 ± 9,7 | 6,64 ± 0,12× |
| `pedro-alvares-cabral` | 1 GPU e2e | 4096 | 63,345 | 0,158 | — | 5,01 ± 0,09× |
| `pedro-alvares-cabral` | 2 GPUs kernel | 4096 | 23,977 | 0,158 | 5.732,4 ± 38,3 | 13,25 ± 0,25× |

- 2 GPUs sobre 1 GPU: 2,00 ± 0,01× (N=2048) e 1,99 ± 0,01× (N=4096).
- CV: 0,40–0,78% nos nós CPU menos carregados; 3,51% no CPU do nó GPU;
  0,12–0,66% na GPU.
- Relatório ilustrado com Mermaid: `docs/BENCHMARK-REPORT.md`.
- Evidências: `reports/results.csv`, `reports/comparisons.csv`, `reports/summary.md`.

## 18. Problemas encontrados

| ID | Problema | Sintoma | Causa | Estado |
|---|---|---|---|---|
| P-001 | primeira concretização interrompida | exit 130, sem lock | interrupção do terminal | resolvido (repetida com timeout) |
| P-002 | `gres=none` no metadado | GRES real não registrado | `SLURM_JOB_GRES` não exportado | contornado com `scontrol` |
| P-003 | job de 2 GPUs em `PD` por instantes | `(Resources)` | 1 GPU ocupada pelo job de 1 GPU | resolvido (iniciou depois) |
| P-004 | nós compartilhados | carga alheia em 3 nós | outros usuários | registrado como limitação |
| P-005 | `vasco-da-gama` com 10 CPUs livres | risco de fila | 54/64 alocadas | job de 8 CPUs iniciou normalmente |
| P-006 | CSVs antigos sem amostras contaminariam a estatística | desvio padrão nulo | campanhas 1–2 só tinham mediana | arquivados em `reports/archive-campaign-1-2/` |

## 19. Soluções adotadas

- `target=zen` no manifesto para alinhar com a árvore já instalada; sem isso, o
  login (`zen2`) tentaria reinstalar.
- Prefixo CUDA resolvido do `spack.lock` em `env-common.sh`, sem `spack spec`.
- Um único binário para CPU/1 GPU/2 GPUs, sem recompilar por job.
- Warm-up + mediana de 7; kernel e end-to-end reportados separadamente.

## 20. Pendências

| ID | Pendência | Tipo | Depende de |
|---|---|---|---|
| PEND-001 | repetir em janela exclusiva nos 3 nós | PLANEJADO | disponibilidade dos nós |
| PEND-002 | pinned memory/streams | PLANEJADO | Gate A5 (mudança de código) |
| PEND-003 | benchmark multi-nó MPI | PLANEJADO | Gate A5/A3; `openmpi@5.0.3` já instalado |
| PEND-004 | commit do projeto | PENDENTE | solicitação do usuário |

## 21. Restrições ativas

- Nunca `spack spec`, `concretize` ou `install` em nó de cálculo.
- CUDA é externo (`buildable: false`) e não entra na view.
- Não escrever em `/opt/software/spack`.
- Manter `target=zen` e `openblas threads=openmp`.
- Jobs não fixam nó; CPU é direcionado por `sbatch -w` em `submit-all.sh`.
- Speedup é sempre contra a CPU **do mesmo nó**.
- Nós compartilhados: não tratar os números como janela controlada.
- Um único binário para todas as configurações comparadas.

## 22. Próximas ações recomendadas

1. Solicitar `--exclusive` nos três nós e repetir `REPS=15 REPEATS=3 ./scripts/submit-all.sh`.
2. Opcional: adicionar benchmark multi-nó MPI com `openmpi@5.0.3` (Gate A5/A3).
3. Se o objetivo for publicação, avaliar pinned memory/streams via Gate A5.
4. Fazer commit apenas quando solicitado.

O binário já emite `stddev_s`, `cv_pct`, `min_s`, `max_s` e `samples_s`; qualquer
reexecução gera estatística completa sem nova mudança de código.

## Desvios

| ID | Descrição | Causa | Impacto | Resolução |
|---|---|---|---|---|
| SPEC_DEVIATION-001 | perfil da skill citava CUDA 12.4.1; `/usr/local/cuda` aponta 12.3.2 | ambiente mudou desde a documentação | nenhum | usado o externo 12.4.1 do `spack.yaml`, não `/usr/local/cuda` |

## Verificação para quem retoma

```bash
cd /home/william.vianna/spack/env-skill-benchmarks/bench-cpu-gpu
squeue -u "$USER"
spack -e . find
ls -lt reports | head
cat reports/summary.md
```

Não confie neste documento para estado dinâmico: reconfirme antes de agir.
