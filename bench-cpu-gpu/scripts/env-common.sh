#!/usr/bin/env bash
# Ativa o ambiente Spack do projeto e exporta o CUDA externo a partir do spack.lock.
# Uso: source scripts/env-common.sh
set -euo pipefail

PROJECT="${PROJECT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ENV_DIR="${ENV_DIR:-$PROJECT}"

# Em jobs Slurm o bash não é interativo; carregue o setup do Spack explicitamente.
if ! command -v spack >/dev/null 2>&1; then
  if [[ -n "${SPACK_ROOT:-}" && -r "$SPACK_ROOT/share/spack/setup-env.sh" ]]; then
    # shellcheck disable=SC1091
    source "$SPACK_ROOT/share/spack/setup-env.sh"
  elif [[ -r /opt/software/spack/share/spack/setup-env.sh ]]; then
    # shellcheck disable=SC1091
    source /opt/software/spack/share/spack/setup-env.sh
  else
    echo "erro: spack não está no PATH" >&2
    exit 1
  fi
fi

spack env activate "$ENV_DIR"

# O CUDA é externo e não entra na view. O prefixo é lido do lock (sem spack spec,
# que tenta bootstrap do concretizador e falha nos nós sem acesso externo).
cuda_prefix_from_lock() {
  python3 - "$ENV_DIR/spack.lock" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as fh:
    lock = json.load(fh)

for spec in lock.get("concrete_specs", {}).values():
    if spec.get("name") == "cuda":
        external = spec.get("external") or {}
        prefix = spec.get("prefix") or external.get("path")
        if prefix:
            print(prefix)
            break
PY
}

CUDA_PREFIX="${CUDAToolkit_ROOT:-}"
if [[ -z "$CUDA_PREFIX" && -f "$ENV_DIR/spack.lock" ]]; then
  CUDA_PREFIX="$(cuda_prefix_from_lock)"
fi
if [[ -z "$CUDA_PREFIX" || ! -x "$CUDA_PREFIX/bin/nvcc" ]]; then
  echo "erro: CUDA externo não encontrado no ambiente ($CUDA_PREFIX)" >&2
  exit 1
fi

export CUDAToolkit_ROOT="$CUDA_PREFIX"
export CUDA_HOME="$CUDA_PREFIX"
export PATH="$CUDA_PREFIX/bin:$PATH"
export LD_LIBRARY_PATH="$CUDA_PREFIX/lib64:${LD_LIBRARY_PATH:-}"
