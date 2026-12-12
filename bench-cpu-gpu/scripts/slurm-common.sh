#!/usr/bin/env bash
# Preparação comum dos jobs Slurm. Deve ser carregado com: source scripts/slurm-common.sh
# Requer que o sbatch seja submetido a partir da raiz do projeto.
set -euo pipefail

PROJECT="${PROJECT:-${SLURM_SUBMIT_DIR:-$PWD}}"
if [[ ! -f "$PROJECT/spack.yaml" ]]; then
  echo "erro: submeta o job a partir da raiz do projeto (PROJECT=$PROJECT)" >&2
  exit 1
fi
cd "$PROJECT"

source "$PROJECT/scripts/env-common.sh"

export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OMP_PROC_BIND="${OMP_PROC_BIND:-close}"
export OMP_PLACES="${OMP_PLACES:-cores}"

REPORTS_DIR="${REPORTS_DIR:-$PROJECT/reports}"
mkdir -p "$REPORTS_DIR"

# Compila apenas se o binário ainda não existir; jobs consecutivos reutilizam o build.
if [[ ! -x "$PROJECT/build/gemm_bench" ]]; then
  "$PROJECT/scripts/build.sh" "$PROJECT/build"
fi

# write_metadata <arquivo>: registra o contexto mínimo para reprodutibilidade.
write_metadata() {
  local out="$1"
  {
    echo "job_id=${SLURM_JOB_ID:-local}"
    echo "job_name=${SLURM_JOB_NAME:-local}"
    echo "node=$(hostname -f)"
    echo "partition=${SLURM_JOB_PARTITION:-none}"
    echo "nodelist=${SLURM_JOB_NODELIST:-none}"
    echo "gres=${SLURM_JOB_GRES:-none}"
    echo "cuda_visible_devices=${CUDA_VISIBLE_DEVICES:-none}"
    echo "cpus_per_task=${SLURM_CPUS_PER_TASK:-none}"
    echo "omp_num_threads=${OMP_NUM_THREADS}"
    echo "openblas_num_threads=${OPENBLAS_NUM_THREADS}"
    echo "openblas=$(timeout 20 spack -e "$PROJECT" find --format '{name}@{version} {variants}' openblas 2>/dev/null | head -1)"
    echo "cuda_prefix=${CUDA_PREFIX}"
    "$CUDA_PREFIX/bin/nvcc" --version 2>/dev/null | tail -2 || true
    if command -v nvidia-smi >/dev/null 2>&1; then
      nvidia-smi --query-gpu=index,name,uuid,driver_version,compute_cap,memory.total \
        --format=csv,noheader 2>/dev/null || echo "nvidia-smi indisponível"
    fi
    echo "spack=$(spack --version 2>/dev/null | head -1)"
    echo "date=$(date -Is)"
  } > "$out"
}
