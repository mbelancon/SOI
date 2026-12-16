#!/bin/bash
# Passos 1+2: com o INOX montado e o feixe NA AMOSTRA (feixe aberto), sem mexer no alinhamento depois.
#  1) warm-up 10 min + varredura 2-4757 Hz, 35 pts, tau adaptativo ate 1 s, precisao 2 %, 3 repeticoes (+ mediana)
#  2) Sinal x t a 10, 100 e 1000 Hz, 20 min cada, PWM 100, tau 1 s, 1 ponto/s, warm-up 120 s (como ruido_allan_V2.sh)
#  Laser desligado (PWM 0) no fim. Duracao total ~ 10 min + varredura + 1 h 6 min.
# Uso: ./inox_varredura_allan.sh --confirmo-inox-montado [--simulado] [--duracao MIN] [--aquecer-varredura S]
#      independente da sessao: nohup setsid ./inox_varredura_allan.sh --confirmo-inox-montado >/dev/null 2>&1 &
cd "$(dirname "$0")" || exit 1
DUR=20; AQ=600; SIM=""; OK=0; AM=${AMOSTRA:-Inox_V2}
while [ $# -gt 0 ]; do case "$1" in
  --confirmo-inox-montado) OK=1;; --simulado) SIM="--simulado"; OK=1;;
  --duracao) DUR=$2; shift;; --aquecer-varredura) AQ=$2; shift;;
  *) echo "argumento desconhecido: $1"; exit 2;; esac; shift; done
[ $OK = 1 ] || { echo "Confirme Inox montado, feixe na amostra e interface fechada: --confirmo-inox-montado"; exit 2; }
if [ -z "$SIM" ] && ps -eo args | grep -q "[s]oi_controller\.py"; then
  echo "soi_controller.py esta em execucao. Feche a interface antes."; exit 3; fi
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen
mkdir -p interface/logs; LOG=interface/logs/inox_varredura_allan_$(date +%Y%m%d_%H%M%S).log
umask 002
{
echo "Inicio: $(date)"
echo "=== 1) varredura 2-4757 Hz, warm-up ${AQ} s ==="
"$PY" interface/soi_controller.py --varredura $SIM --amostra "${AM}" --fmin 2 --fmax 4757 --n 35 --tau 1 --precisao 2 --repeticoes 3 --pwm 100 --aquecer $AQ
for F in 10 100 1000; do
  echo "=== 2) Sinal x t ${F} Hz, PWM 100, ${DUR} min ==="
  "$PY" interface/soi_controller.py --sinal-t $SIM --amostra "${AM}_ruido" --f $F --pwm 100 --tau 1 --dt 1 --aquecer 120 --duracao $DUR
done
echo "=== laser desligado ==="
"$PY" interface/soi_controller.py --sinal-t $SIM --amostra "${AM}_fim" --f 10 --pwm 0 --tau 1 --dt 1 --duracao 0.2 --desligar
echo "Fim: $(date)"
} 2>&1 | tee -a "$LOG"
chmod g+rw "$LOG" interface/Medidas/${AM}* 2>/dev/null
