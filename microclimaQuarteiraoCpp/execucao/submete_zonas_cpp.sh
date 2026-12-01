#!/usr/bin/env bash
# Submete simulacao (C++) e reconstrucao com afterok. -n so mostra os comandos.
set -euo pipefail

SIMULAR=0
if [ "${1:-}" = "-n" ]; then SIMULAR=1; shift; fi
[ "$#" -eq 1 ] || { echo "uso: bash submete_zonas_cpp.sh [-n] CASO" >&2; exit 2; }
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
CASO=$(cd "$1" && pwd)
[ -f "$CASO/constant/zonasTermicas.contrato" ] \
    || { echo "ERRO: converta antes com converte_caso_para_cpp.py" >&2; exit 1; }
NOME=$(basename "$CASO")
NRANKS=$(sed -n 's/^numberOfSubdomains[[:space:]]*\([0-9]*\);.*/\1/p' \
    "$CASO/system/decomposeParDict")
CMD=(sbatch --parsable -n "$NRANKS" -D "$CASO" -J "zcpp_${NOME}" \
    -o "$CASO/log.slurm_zonas.%j.out" -e "$CASO/log.slurm_zonas.%j.err" \
    "$RAIZ/microclimaQuarteiraoCpp/execucao/rodar_zonas_cpp.slurm" "$RAIZ" "$CASO")
if [ "$SIMULAR" = 1 ]; then
    printf '%q ' "${CMD[@]}"
    printf '\nReconstrucao: afterok do job de simulacao\n'
    exit 0
fi
JOB_SIM=$("${CMD[@]}")
echo "simulacao=$JOB_SIM"
[ "$NRANKS" -gt 1 ] || exit 0    # serial ja escreve na raiz: nada a reconstruir
JOB_REC=$(sbatch --parsable -D "$CASO" -J "rec_${NOME}" \
    -o "$CASO/log.slurm_rec.%j.out" -e "$CASO/log.slurm_rec.%j.err" \
    --dependency="afterok:$JOB_SIM" "$RAIZ/execucao/reconstruir_rodada.slurm")
echo "reconstrucao=$JOB_REC"
