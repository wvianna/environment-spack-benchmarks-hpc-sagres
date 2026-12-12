#!/bin/bash
#SBATCH --job-name=gemm-gpu1
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --mem=16G
#SBATCH --time=00:10:00
#SBATCH --output=reports/%x-%j.out
#SBATCH --error=reports/%x-%j.err
# Uma GPU (NVIDIA A2, compute capability 8.6) no nó da partição gpu.
set -euo pipefail
source "${SLURM_SUBMIT_DIR:-$PWD}/scripts/slurm-common.sh"
write_metadata "reports/metadata-gpu1-${SLURM_JOB_ID}.txt"
nvidia-smi -L

HOST_SHORT="$(hostname -s)"
N_LIST="${N_LIST:-2048 4096}"
for N in $N_LIST; do
  echo "### mode=gpu node=${HOST_SHORT} device=0 n=${N}"
  srun --ntasks=1 --cpu-bind=cores ./build/gemm_bench \
    --mode gpu --device 0 --n "$N" --reps "${REPS:-15}" \
    | tee -a "reports/gpu1-${HOST_SHORT}-${SLURM_JOB_ID}.csv"
done
