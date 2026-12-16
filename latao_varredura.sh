#!/bin/bash
# Passo 3: LATAO montado no lugar do Inox, SEM mexer no alinhamento: varredura igual a do Inox
# (warm-up 10 min, 2-4757 Hz, 35 pts, tau adaptativo ate 1 s, 2 %, 3 repeticoes). Laser desligado no fim.
# Uso: ./latao_varredura.sh --confirmo-latao-montado [--simulado] [--aquecer-varredura S]
cd "$(dirname "$0")" || exit 1
AQ=600; SIM=""; OK=0; AM=${AMOSTRA:-Latao_V2}
while [ $# -gt 0 ]; do case "$1" in
  --confirmo-latao-montado) OK=1;; --simulado) SIM="--simulado"; OK=1;;
  --aquecer-varredura) AQ=$2; shift;;
  *) echo "argumento desconhecido: $1"; exit 2;; esac; shift; done
[ $OK = 1 ] || { echo "Confirme Latao montado e interface fechada: --confirmo-latao-montado"; exit 2; }
if [ -z "$SIM" ] && ps -eo args | grep -q "[s]oi_controller\.py"; then
  echo "soi_controller.py esta em execucao. Feche a interface antes."; exit 3; fi
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen
mkdir -p interface/logs; LOG=interface/logs/latao_varredura_$(date +%Y%m%d_%H%M%S).log
umask 002
{
echo "Inicio: $(date)"
"$PY" interface/soi_controller.py --varredura $SIM --amostra "${AM}" --fmin 2 --fmax 4757 --n 35 --tau 1 --precisao 2 --repeticoes 3 --pwm 100 --aquecer $AQ --desligar
echo "Fim: $(date)"
} 2>&1 | tee -a "$LOG"
chmod g+rw "$LOG" interface/Medidas/${AM}* 2>/dev/null
