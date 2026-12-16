#!/bin/bash
# Segunda rodada (chopper). Pre-requisito: bateria PWM terminada, interface fechada, Inox montado, OPT101 DEPOIS do disco vendo o feixe.
# Uso: nohup setsid ./bateria_chopper_20261216.sh 50 --confirmo-disco-montado >/dev/null 2>&1 &    (anel de 50 furos: 730-4600 Hz)
#      nohup setsid ./bateria_chopper_20261216.sh 10 --confirmo-disco-montado >/dev/null 2>&1 &    (anel de 10 furos: 135-930 Hz)
# 50 furos: aquecimento do chopper (10 min a ~2 kHz, laser ligado), 3 repeticoes na grade log + 1 repeticao no fim.
# A faixa fica limitada pela calibracao da ventoinha (teto = 95 % da rpm max) e pode cortar o fim da grade.
cd "$(dirname "$0")" || exit 1
RING=$1; [ "$2" = "--confirmo-disco-montado" ] && [[ "$RING" =~ ^(10|50)$ ]] || { echo "uso: $0 {10|50} --confirmo-disco-montado"; exit 2; }
ps -eo args | grep -q "[s]oi_controller\.py" && { echo "soi_controller em execucao"; exit 3; }
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen; umask 002
mkdir -p interface/logs; LOG=interface/logs/bateria_chopper${RING}_20261216_$(date +%H%M%S).log
C="$PY chopper_headless.py --furos $RING"
if [ "$RING" = 50 ]; then FMIN=730; FMAX=4600; N=15; WF=2000; else FMIN=135; FMAX=930; N=15; WF=300; fi
{
echo "Inicio: $(date)"
echo "=== aquecimento do chopper, ${WF} Hz, 10 min ==="
$C --sinal-t --amostra Inox_V2_aquec_chopper$RING --f $WF --pwm 100 --tau 1 --dt 1 --duracao 10
echo "=== chopper $RING furos, $FMIN-$FMAX Hz, 3 rep ==="
$C --varredura --amostra Inox_V2_diag_chopper$RING --fmin $FMIN --fmax $FMAX --n $N --tau 1 --precisao 2 --repeticoes 3 --pwm 100 --cal nenhuma
echo "=== chopper no fim (1 rep) ==="
$C --varredura --amostra Inox_V2_diag_chopper${RING}_fim --fmin $FMIN --fmax $FMAX --n $N --tau 1 --precisao 2 --repeticoes 1 --pwm 100 --cal nenhuma --desligar
echo "Fim: $(date)"
} > "$LOG" 2>&1
chmod g+rw "$LOG" interface/Medidas/Inox_V2_* 2>/dev/null
