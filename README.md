# environment-spack-benchmarks-hpc-sagres

Coleção de **skills para agentes de IA** aplicadas a um **benchmark HPC real** no cluster
Escola de Sagres. O repositório reúne o conhecimento operacional (skills em `SKILL.md`,
com regras, referências, templates e scripts) e um projeto completo que o coloca em
prática: um ambiente Spack reprodutível e a comparação de desempenho entre CPU e GPU em
multiplicação de matrizes densas FP32.

O objetivo é duplo:

1. **Empacotar conhecimento** — skills que ensinam um agente a planejar, construir,
   validar e documentar ambientes Spack e jobs Slurm sem improvisar, com gates de
   aprovação e evidências verificáveis.
2. **Provar que funciona** — `bench-cpu-gpu/` executa o ciclo completo no cluster:
   inventário somente leitura, `spack.yaml` + `spack.lock`, binário único, jobs Slurm em
   três nós, metadados de execução, relatório de validação e handoff.

| Item | O que é |
|---|---|
| **Skills** | Instruções para agentes (Copilot, Claude Code) em `.github/skills/` e `.agents/skills/` |
| **Ambiente Spack** | `bench-cpu-gpu/spack.yaml` + `spack.lock` com `cmake`, `ninja`, `openblas` e CUDA externo |
| **Benchmark** | GEMM FP32 (`C = A*B`) com OpenBLAS na CPU e cuBLAS em 1 ou 2 GPUs NVIDIA A2 |
| **Resultados** | Speedups de **6,8×** (1 GPU) e **13,5×** (2 GPUs) sobre a CPU do mesmo nó |
| **Documentação** | Inventário do cluster, plano, log de instalação, relatório de validação e handoff |

> Os números são **indicativos**: os nós estavam compartilhados durante a medição. A
> metodologia, os metadados e as limitações estão em
> [`bench-cpu-gpu/docs/VALIDATION-REPORT.md`](bench-cpu-gpu/docs/VALIDATION-REPORT.md).

## skills-agents

Cada skill é uma pasta com `SKILL.md` (frontmatter YAML com `name` e `description`) e,
quando necessário, subpastas `references/`, `rules/`, `templates/`, `workflows/`,
`scripts/` e `profiles/`, carregadas sob demanda — o agente lê só o que precisa.

Repositório: <https://github.com/wvianna/skills-agents>

## Estrutura

```
.github/skills/   # skills consumidas pelo GitHub Copilot (VS Code / GitHub)
.agents/skills/   # skills consumidas por agentes que leem .agents/skills
bench-cpu-gpu/    # projeto de demonstração: ambiente Spack + benchmark CPU vs GPU
  docs/           # inventário, relatório ilustrado e figuras PNG
  artigo/         # artigo científico em LaTeX + main.pdf compilado
docs/             # memorial e relatórios das skills
images/           # imagens usadas na documentação
HANDOFF.md        # estado atual do repositório e pendências
```

### Por que duas pastas?

O formato do conteúdo é o mesmo; muda apenas **onde cada cliente procura** a skill.

- **`.github/`** — pasta de convenção do ecossistema GitHub/Copilot. O VS Code descobre skills em `.github/skills/`, e a mesma pasta abriga as outras customizações do Copilot (`.github/prompts/`, `.github/instructions/`, `.github/agents/`, `.github/workflows/`).
- **`.agents/`** — convenção neutra de fornecedor, adotada por agentes que seguem o formato aberto de skills (Claude Code e similares). Não depende do GitHub.

| | `.github/skills/` | `.agents/skills/` |
|---|---|---|
| Quem lê | Copilot / VS Code | agentes genéricos (Claude Code etc.) |
| Formato | `SKILL.md` + frontmatter | idêntico |
| Outros usos da pasta | prompts, instructions, agents, workflows | só skills |

Consequência: uma skill em `.github/skills/` não é vista automaticamente por um agente que só olha `.agents/skills/`, e vice-versa. Para compartilhar, duplique a pasta ou crie um symlink.

## Skills disponíveis

### `.github/skills/`

| Skill | Para que serve |
|---|---|
| `sdd-software` | Especificar e implementar software (web, backend, APIs, serviços, apps) com Spec-Driven Development adaptativo; cobre features, endpoints, regras de negócio, schema, bugs e refatorações. |
| `artigo-cientifico-latex` | Produzir, revisar e compilar artigos científicos em LaTeX (BibTeX/BibLaTeX), com rigor metodológico e referências verificáveis. |
| `monografia-engenharia-latex` | Produzir e revisar monografias de Engenharia: ABNT, evidências verificáveis, diagramas Mermaid e projeto LaTeX compilável para PDF. |
| `ai-prompt-engineering-safety-review` | Revisar prompts quanto a segurança, viés, vulnerabilidades e eficácia, com recomendações e metodologia de teste. |

### `.agents/skills/`

| Skill | Para que serve |
|---|---|
| `spack-hpc-environment` | Planejar, construir, validar e documentar ambientes Spack reprodutíveis em clusters HPC (Slurm, CUDA, MPI, BLAS, build cache, handoff). |
| `convert-documents-to-markdown` | Converter Word, PowerPoint, Excel, OpenDocument, RTF, EPUB, CSV e PDF para Markdown (GFM). |
| `slurm-job-assistant` | Planejar, preparar, validar e documentar jobs HPC no Slurm: sbatch, GPU, MPI/OpenMP, arrays, diagnóstico e reprodutibilidade. |

## Skills de HPC em detalhe

As duas skills de HPC são complementares: o **Spack** entrega o ambiente reprodutível
(`spack.yaml` + `spack.lock`) e o **Slurm** entrega o job que executa nesse ambiente.
Ambas trabalham por gates de aprovação e não executam ação irreversível sem autorização
explícita do usuário. A `slurm-job-assistant` também tem cópia em `.github/skills/` para
descoberta direta pelo Copilot.

### `spack-hpc-environment`

Transforma uma necessidade científica em ambiente declarável, com inventário do cluster,
validação e handoff que outro agente consegue retomar.

- **Modelo de três estados:** Desired State (o que se quer) → Observed State (o que
  existe, obtido por inventário somente leitura) → Reconciliation Plan (o que reutilizar,
  declarar como externo ou compilar).
- **Ordem de reconciliação:** reutilizar instalação Spack existente → declarar externos
  institucionais (CUDA, MPI, BLAS, compilador) → reaproveitar build cache → compilar
  apenas o que falta.
- **Fluxo em 7 fases (F0–F7)** com 5 gates de aprovação (A1–A5): planejamento,
  preparação, instalação, validação operacional e mudança de escopo.
- **Regras duras:** diagnóstico somente leitura, sem `sudo`, nunca escrever na árvore
  institucional, concretizar no nó de login, versionar `spack.yaml` e `spack.lock`.

```mermaid
flowchart TB
    D["Desired State<br/>objetivo, linguagens, bibliotecas"] --> O["Observed State<br/>inventario somente leitura"]
    O --> R["Reconciliation Plan<br/>reutilizar, externo, build cache, compilar"]
    R --> V["Validacao<br/>teste minimo por tecnologia"]
    V --> H["Handoff<br/>spack.yaml e spack.lock versionados"]
```

| Recurso | Conteúdo |
|---|---|
| `scripts/inspect-hpc.sh` | inventário de SO, CPU, memória, GPU e Slurm |
| `scripts/inspect-spack.sh` | inventário do Spack, compiladores, externos e árvore de instalação |
| `scripts/validate-environment.sh` | validação do ambiente instalado |
| `scripts/generate-report.sh` | geração de relatório a partir das evidências |
| `templates/` | `spack.yaml`, `CLUSTER-INVENTORY.md`, `VALIDATION-REPORT.md`, `INSTALLATION-LOG.md`, `PROJECT-STATUS.md`, `HANDOFF.md` |
| `references/` | descoberta de pacotes, compiladores e variantes, MPI/OpenMP/CUDA, integração com Slurm, validação, segurança e aprovação, reprodutibilidade, handoff |
| `profiles/` | perfis de cluster prontos (`generic-hpc`, `escola-de-sagres`) |

### `slurm-job-assistant`

Converte um requisito computacional em job reprodutível, validado e documentado, em uma
pasta de job com submissão em rascunho, decisões registradas, manifesto de execução e
handoff.

- **Classificação de informação:** VERIFICADO, FORNECIDO, ESTIMADO ou DESCONHECIDO —
  estimativa nunca vira fato por repetição.
- **Modelos de execução:** CPU single, OpenMP, MPI, MPI+OpenMP, CUDA, multi-GPU, Python,
  job array, dependência entre jobs e interativo.
- **Gates A0–A7:** requisitos, caracterização do cluster, plano de recursos, criação dos
  arquivos, alteração de arquivo existente, validação remota, `sbatch` e `scancel`.
- **Segurança:** nada de `sbatch`, `srun`, `scancel` ou remoção de arquivos sem
  autorização específica; proibido mascarar erro removendo `set -euo pipefail`.

```mermaid
flowchart TB
    C["F0 Contexto e requisitos"] --> P["F2 Perfil do cluster"]
    P --> M["F3 Modelo de execucao<br/>CPU, GPU, MPI, array"]
    M --> G["F4 sbatch.slurm em rascunho<br/>campos PREENCHER e hipoteses"]
    G --> S["F5 Validacao estatica<br/>sem submeter"]
    S --> X["F6 Execucao autorizada<br/>manifesto previsto vs medido"]
```

| Recurso | Conteúdo |
|---|---|
| `scripts/validate-sbatch.sh` | validação estática de diretivas; nunca executa `sbatch` |
| `scripts/inspect-job.sh` | inspeção somente leitura de job |
| `scripts/generate-manifest.py` | manifesto de execução a partir das evidências |
| `templates/` | `sbatch.slurm`, `README.md`, `STATUS.md`, `DECISIONS.md`, `HANDOFF.md`, `execution-manifest.md`, `.gitignore` e `cluster-profile/*.yaml` |
| `references/` | boas práticas de sbatch, descoberta de cluster, estimativa de recursos, CPU/GPU/MPI, armazenamento e cotas, diagnóstico, reprodutibilidade, job arrays, checkpoint e retomada |
| `tests/` | cenários de aceitação (`cpu-single`, `mpi`, `gpu-cuda`, `job-array`, `python`, `handoff-continuity`, `safety-no-submit`) e testes de templates, sintaxe e `.gitignore` |

### Como as duas se encaixam

```mermaid
sequenceDiagram
    participant U as Usuario
    participant A as Agente
    participant SP as Spack
    participant SL as Slurm
    U->>A: objetivo cientifico e cluster
    A->>SP: inventario e plano de ambiente
    SP-->>A: spack.yaml e spack.lock
    A->>SL: job apontando para o ambiente do lock
    SL-->>A: JobID, tempo e memoria
    A-->>U: validacao, manifesto e handoff
```

O Spack resolve o "o quê roda" (bibliotecas, compilador, versões); o Slurm resolve o
"onde e como roda" (partição, recursos, tempo, paralelismo). O `spack.lock` é o contrato
entre os dois: o job carrega o ambiente fixado, não reconcilia dependências no nó de
cálculo.

## Projeto de demonstração: `bench-cpu-gpu/`

Aplicação real das duas skills de HPC no cluster Escola de Sagres: ambiente Spack
reprodutível (`spack.yaml` + `spack.lock`) e benchmark GEMM FP32 (`C = A*B`) comparando
**CPU com OpenBLAS** e **GPU com cuBLAS**. Um único binário executa CPU, 1 GPU e 2 GPUs.

### Resultados (2026-12-12, três nós, todos compartilhados)

| Nó | Configuração | N | Média (ms) | GFLOP/s | Speedup |
|---|---|---:|---:|---:|---:|
| `bartolomeu-dias` | CPU, 8 threads | 2048 | 39,353 ± 0,262 | 436,6 ± 2,9 | — |
| `vasco-da-gama` | CPU, 8 threads | 2048 | 40,484 ± 0,228 | 424,4 ± 2,4 | — |
| `pedro-alvares-cabral` | CPU, 8 threads | 2048 | 40,775 ± 1,430 | 421,8 ± 14,7 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2 (kernel) | 2048 | 6,026 ± 0,039 | 2.851,3 ± 18,5 | **6,77 ± 0,24×** |
| `pedro-alvares-cabral` | 2 × A2 (kernel) | 2048 | 3,013 ± 0,004 | 5.702,8 ± 7,1 | **13,54 ± 0,47×** |
| `bartolomeu-dias` | CPU, 8 threads | 4096 | 327,849 ± 1,318 | 419,2 ± 1,7 | — |
| `vasco-da-gama` | CPU, 8 threads | 4096 | 315,491 ± 2,452 | 435,7 ± 3,4 | — |
| `pedro-alvares-cabral` | CPU, 8 threads | 4096 | 317,612 ± 5,726 | 432,9 ± 7,7 | 1,00× |
| `pedro-alvares-cabral` | 1 × A2 (kernel) | 4096 | 47,807 ± 0,161 | 2.874,9 ± 9,7 | **6,64 ± 0,12×** |
| `pedro-alvares-cabral` | 2 × A2 (kernel) | 4096 | 23,977 ± 0,158 | 5.732,4 ± 38,3 | **13,25 ± 0,25×** |

- Campanha 3: 3 jobs × 15 repetições por caso (**45 amostras**); média ± desvio
  padrão amostral (n−1).
- Erro absoluto máximo GPU × CPU: `9,16e-05` (N=2048) e `2,14e-04` (N=4096).
- Dispersão entre nós no caminho CPU: 0,6–3,8% (maior no nó GPU, mais carregado).
- End-to-end com 1 GPU: **4,08 ± 0,14×** e **5,01 ± 0,09×** (inclui H2D + kernel + D2H).
- **Nós compartilhados:** números indicativos, não janela controlada.
- Relatório ilustrado com diagramas Mermaid e figuras PNG (barras de erro, legenda e
  alto contraste):
  [`bench-cpu-gpu/docs/BENCHMARK-REPORT.md`](bench-cpu-gpu/docs/BENCHMARK-REPORT.md).
- Artigo científico em LaTeX, 17 páginas, com o PDF compilado versionado:
  [`bench-cpu-gpu/artigo/main.pdf`](bench-cpu-gpu/artigo/main.pdf).

### Como reproduzir

```bash
cd bench-cpu-gpu
spack -e . find                 # 3 specs reutilizadas + 1 externo (CUDA)
./scripts/build.sh              # gera build/gemm_bench
N_LIST="2048 4096" REPS=15 REPEATS=3 ./scripts/submit-all.sh
python3 scripts/summarize.py reports
```

`submit-all.sh` descobre os nós da partição `cpu` via `sinfo` e submete um job de CPU em
cada nó, mais os jobs de GPU. Aceita `NODES="..."` para restringir e `SKIP_GPU=1` para
rodar apenas CPU. Detalhes, evidências e limitações:
[`bench-cpu-gpu/docs/VALIDATION-REPORT.md`](bench-cpu-gpu/docs/VALIDATION-REPORT.md) e
[`bench-cpu-gpu/HANDOFF.md`](bench-cpu-gpu/HANDOFF.md).

### O que é versionado nesse projeto

| Versionado | Ignorado |
|---|---|
| `spack.yaml`, `spack.lock` | `build/` (binários e objetos) |
| `src/`, `scripts/`, `jobs/` | `reports/` (CSVs, logs e metadados) |
| `docs/`, `README.md`, `HANDOFF.md` | `.spack-env/` (view gerada) |

## Como usar

**Em um projeto:** copie (ou crie um symlink de) a pasta da skill para uma destas localizações:

```
<projeto>/.github/skills/<nome-da-skill>/   # Copilot
<projeto>/.agents/skills/<nome-da-skill>/   # agentes que leem .agents/
```

**Nível de usuário** (disponível em todos os projetos):

```
~/.copilot/skills/<nome-da-skill>/
~/.agents/skills/<nome-da-skill>/
~/.claude/skills/<nome-da-skill>/
```

O agente seleciona a skill pela `description` do frontmatter — descrições devem listar os gatilhos (palavras e situações) em que a skill deve ser acionada.

## Convenções

- Idioma: português (pt-BR) em instruções e documentação.
- `SKILL.md` é o núcleo; conteúdo volumoso vai para `references/` e é lido sob demanda.
- Skills de documentação **não inventam dados, resultados ou referências**: informações ausentes são marcadas explicitamente.
- Scripts e templates devem ser executáveis/compiláveis como estão.

## Licença

[MIT](LICENSE) © 2026 William da Silva Vianna.
