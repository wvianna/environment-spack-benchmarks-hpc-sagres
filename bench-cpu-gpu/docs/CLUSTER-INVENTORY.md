# Inventário do cluster — Escola de Sagres

> Coletado em **2026-12-12 14:24 -03** no nó `mgt1`, com os scripts
> `inspect-hpc.sh` e `inspect-spack.sh` (somente leitura).
> Estado dinâmico (fila, carga, versões) deve ser reconfirmado antes de reutilizar.

## 1. Nó e sistema

| Item | Valor verificado |
|---|---|
| Nó de trabalho | `mgt1` (login/gerenciamento) |
| Usuário | `william.vianna` |
| SO | Rocky Linux 8.9 (Green Obsidian) |
| Kernel | 4.18.0-513.5.1.el8_9.x86_64 |
| Arquitetura | x86_64 |
| CPU | AMD EPYC 7302 16-Core, 2 sockets, 64 CPUs com SMT |
| NUMA | 2 nós |
| Memória | 251 GiB |
| `/home` | 77 TB, 57 TB livres (NFS4) |
| `/opt/software` | NFS4 institucional |

## 2. GPUs

- `nvidia-smi` **não funciona no nó de login** (sem driver exposto); a GPU só é
  visível no nó de cálculo com alocação Slurm.
- Perfil verificado anteriormente: 2 × NVIDIA A2, compute capability 8.6,
  15.356 MiB, driver 550.54.14.
- Este inventário **não confirma** a GPU em tempo real; a confirmação ocorre no job
  com `nvidia-smi --query-gpu=...` e é registrada em `reports/metadata-*.txt`.

## 3. Slurm

| Nó | Partição | CPUs | Memória (MB) | GRES |
|---|---|---|---|---|
| `bartolomeu-dias` | `cpu` | 64 | 257.113 | — |
| `vasco-da-gama` | `cpu` | 64 | 257.113 | — |
| `pedro-alvares-cabral` | `gpu` | 64 | 257.113 | `gpu:2` |

- Partição `gpu`: `MaxTime=UNLIMITED`, `TRES=cpu=64,mem=257113M,node=1,gres/gpu=2`.
- Submissão a partir da raiz do projeto (`SLURM_SUBMIT_DIR`).

## 4. Spack

| Item | Valor verificado |
|---|---|
| Versão | 0.23.1 |
| Raiz | `/opt/software/spack` (institucional, somente leitura) |
| `install_tree` | `/home/william.vianna/spack` (via `~/.spack/config.yaml`) |
| Plataforma detectada no login | `linux-rocky8-zen2` |
| Compilador registrado | `gcc@8.5.0` |
| Repositório | `builtin` |
| Build cache | nenhum configurado |

### Pacotes relevantes já instalados (target `zen`)

| Pacote | Versão | Situação |
|---|---|---|
| `cmake` | 3.27.9 | instalado e reutilizado |
| `ninja` | 1.11.1 | instalado e reutilizado |
| `openblas` | 0.3.26 `threads=openmp` | instalado e reutilizado |
| `cuda` | 12.4.1 | externo institucional (não instalado) |

## 5. CUDA externo

```yaml
spec: cuda@12.4.1
prefix: /opt/software/spack/opt/spack/linux-rocky8-zen/gcc-8.5.0/cuda-12.4.1-keiif6ssnp6ie2fldnbjbhuh2j55isb7
```

- `nvcc` 12.4.131 confirmado no prefixo.
- Compatível com o driver 550.54.14 (suporta até CUDA 12.4).
- `/usr/local/cuda` aponta para CUDA 12.3.2 e `/usr/local/cuda-12.9` existe, mas
  **nenhum dos dois é usado**: o ambiente fixa o externo 12.4.1.

## 6. Limitações do inventário

- GPU não verificável no nó de login; classificação `PENDENTE` até o job.
- Carga dos nós não foi medida; jobs podem compartilhar o nó.
- Versões e fila mudam; reconfirmar antes de nova campanha.
