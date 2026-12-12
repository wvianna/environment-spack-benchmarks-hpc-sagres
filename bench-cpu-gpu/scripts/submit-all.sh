#!/usr/bin/env bash
# Submete o comparativo CPU vs GPU em todos os nós disponíveis.
# Requer aprovação A4 registrada.
#
# Uso:
#   N_LIST="2048 4096" REPS=7 ./scripts/submit-all.sh
#   NODES="bartolomeu-dias vasco-da-gama" ./scripts/submit-all.sh
#
# Variáveis:
#   NODES    nós da partição cpu que receberão o job de CPU (padrão: descobertos via sinfo)
#   N_LIST   dimensões do GEMM
#   REPS     repetições medidas DENTRO de cada job (amostras para desvio padrão)
#   REPEATS  número de jobs independentes por configuração (variabilidade entre execuções)
#   SKIP_GPU=1  não submete os jobs de GPU
set -euo pipefail

PROJECT="${PROJECT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
cd "$PROJECT"

N_LIST="${N_LIST:-2048 4096}"
REPS="${REPS:-15}"
REPEATS="${REPEATS:-3}"

# Descobre os nós da partição cpu; permite restringir via NODES.
if [[ -z "${NODES:-}" ]]; then
  NODES="$(sinfo -h -p cpu -N -o '%N' | sort -u | tr '\n' ' ')"
fi
if [[ -z "${NODES// }" ]]; then
  echo "erro: nenhum nó cpu encontrado (sinfo -p cpu)" >&2
  exit 1
fi

echo "Nós CPU: ${NODES}"
echo "N_LIST=${N_LIST} REPS=${REPS} REPEATS=${REPEATS}"

submitted=0
for repeat in $(seq 1 "$REPEATS"); do
  for node in $NODES; do
    state="$(sinfo -h -n "$node" -o '%t' 2>/dev/null | head -1)"
    case "$state" in
      down*|drain*|fail*|maint*)
        echo "AVISO: $node está em estado '$state'; job de CPU não submetido" >&2
        continue
        ;;
    esac
    sbatch -w "$node" --export=ALL,N_LIST="$N_LIST",REPS="$REPS" jobs/cpu-node.sbatch
    submitted=$((submitted + 1))
  done

  if [[ "${SKIP_GPU:-0}" != "1" ]]; then
    sbatch --export=ALL,N_LIST="$N_LIST",REPS="$REPS" jobs/gpu-cpu.sbatch
    sbatch --export=ALL,N_LIST="$N_LIST",REPS="$REPS" jobs/gpu-one.sbatch
    sbatch --export=ALL,N_LIST="$N_LIST",REPS="$REPS" jobs/gpu-two.sbatch
    submitted=$((submitted + 3))
  fi
done

echo "jobs submetidos: ${submitted}"
