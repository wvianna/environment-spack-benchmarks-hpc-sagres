#!/usr/bin/env bash
# Compila o benchmark dentro do ambiente Spack do projeto.
# Uso: scripts/build.sh [dir_de_build]
set -euo pipefail

PROJECT="${PROJECT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
BUILD_DIR="${1:-$PROJECT/build}"
JOBS="${BUILD_JOBS:-${SLURM_CPUS_PER_TASK:-8}}"

source "$PROJECT/scripts/env-common.sh"

cmake -S "$PROJECT" -B "$BUILD_DIR" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CUDA_COMPILER="$CUDA_HOME/bin/nvcc" \
  -DCUDAToolkit_ROOT="$CUDAToolkit_ROOT"
cmake --build "$BUILD_DIR" -j "$JOBS"

echo "binário: $BUILD_DIR/gemm_bench"
