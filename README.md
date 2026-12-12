# environment-spack-benchmarks-hpc-sagres




## skills-agents

Coleção de **skills para agentes de IA** (GitHub Copilot, Claude Code e compatíveis com o formato `SKILL.md`). Cada skill empacota instruções, regras, templates e scripts para que o agente execute uma tarefa especializada com consistência.

Repositório: <https://github.com/wvianna/skills-agents>

## Estrutura

```
.github/skills/   # skills consumidas pelo GitHub Copilot (VS Code / GitHub)
.agents/skills/   # skills consumidas por agentes que leem .agents/skills
```

Cada skill é uma pasta com `SKILL.md` (frontmatter YAML com `name` e `description`) e, quando necessário, subpastas `references/`, `rules/`, `templates/`, `workflows/`, `scripts/` e `profiles/` carregadas sob demanda.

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
