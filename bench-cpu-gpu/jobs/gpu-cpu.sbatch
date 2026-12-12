#!/bin/bash
#SBATCH --job-name=gemm-gpu-cpu
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:10:00
#SBATCH --output=reports/%x-%j.out
#SBATCH --error=reports/%x-%j.err
# Referência CPU no próprio nó GPU, sem alocar GPU (comparação justa no mesmo hardware).
# O Slurm escolhe o nó da partição gpu (hoje, pedro-alvares-cabral).
set -euo pipefail
source "${SLURM_SUBMIT_DIR:-$PWD}/scripts/slurm-common.sh"
write_metadata "reports/metadata-gpu-node-cpu-${SLURM_JOB_ID}.txt"

HOST_SHORT="$(hostname -s)"
N_LIST="${N_LIST:-2048 4096}"
for N in $N_LIST; do
  echo "### mode=cpu node=${HOST_SHORT} n=${N}"
  srun --ntasks=1 --cpu-bind=cores ./build/gemm_bench \
    --mode cpu --n "$N" --reps "${REPS:-15}" \
    | tee -a "reports/cpu-${HOST_SHORT}-${SLURM_JOB_ID}.csv"
done
