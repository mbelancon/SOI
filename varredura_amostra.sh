#!/bin/bash
# Varredura de uma amostra (mesmo padrao do latao): 2-4757 Hz, 35 pts, tau adaptativo ate 1 s, 2 %,
# 3 repeticoes (+ mediana), warm-up de 120 s com o laser em PWM 100, PWM 0 no fim.
# Uso: ./varredura_amostra.sh NOME_DA_AMOSTRA --confirmo-montada [--simulado] [--aquecer S]
#   ex.: ./varredura_amostra.sh Inox_fino_acril --confirmo-montada
# Independente da sessao: nohup setsid ./varredura_amostra.sh Ti_acril --confirmo-montada >/dev/null 2>&1 &
# Feche a interface antes; lance so quando a amostra estiver montada. Saida: interface/Medidas/NOME_*.
cd "$(dirname "$0")" || exit 1
[ -n "$1" ] && [ "${1#--}" = "$1" ] || { echo "Uso: $0 NOME_DA_AMOSTRA --confirmo-montada"; exit 2; }
AM=$1; shift; AQ=120; SIM=""; OK=0
while [ $# -gt 0 ]; do case "$1" in
  --confirmo-montada) OK=1;; --simulado) SIM="--simulado"; OK=1;;
  --aquecer) AQ=$2; shift;;
  *) echo "argumento desconhecido: $1"; exit 2;; esac; shift; done
[ $OK = 1 ] || { echo "Confirme a amostra montada: --confirmo-montada"; exit 2; }
if [ -z "$SIM" ] && ps -eo args | grep -q "[s]oi_controller\.py"; then
  echo "soi_controller.py esta em execucao. Feche a interface antes."; exit 3; fi
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen
mkdir -p interface/logs; LOG=interface/logs/varredura_${AM}_$(date +%Y%m%d_%H%M%S).log
umask 002
{
echo "Inicio: $(date)  amostra: $AM"
"$PY" interface/soi_controller.py --varredura $SIM --amostra "$AM" --fmin 2 --fmax 4757 --n 35 --tau 1 --precisao 2 --repeticoes 3 --pwm 100 --aquecer $AQ --desligar
echo "Fim: $(date)"
} 2>&1 | tee -a "$LOG"
chmod g+rw "$LOG" interface/Medidas/${AM}_* 2>/dev/null
