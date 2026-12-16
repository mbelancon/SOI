#!/bin/bash
# Bateria longa de 16/12 (Inox 2,90 mm, celula V2, OPT101 vendo o feixe depois do disco de 50 furos).
#  a/b) warm-up 10 min + serie 20 min a 4757 Hz (PWM 100)   c) linearidade: PWM 10..100 % em 203 Hz e 3800 Hz
#  d) metade PWM do par diagnostico: 730-4600 Hz, 15 pts log, 3 repeticoes (PWM 100).  O chopper (d) e outro script.
# Uso: nohup setsid ./bateria_diag_20261216.sh --confirmo-feixe-aberto >/dev/null 2>&1 &
cd "$(dirname "$0")" || exit 1
[ "$1" = "--confirmo-feixe-aberto" ] || { echo "use --confirmo-feixe-aberto"; exit 2; }
ps -eo args | grep -q "[s]oi_controller\.py" && { echo "soi_controller em execucao"; exit 3; }
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen; umask 002
mkdir -p interface/logs; LOG=interface/logs/bateria_diag_20261216_$(date +%H%M%S).log
S="$PY interface/soi_controller.py"
{
echo "Inicio: $(date)"
echo "=== b) serie 4757 Hz, warm-up 600 s, 20 min ==="
$S --sinal-t --amostra Inox_V2_serie4757 --f 4757 --pwm 100 --tau 1 --dt 1 --aquecer 600 --duracao 20
echo "=== c) linearidade ==="
for F in 203 3800; do for P in 10 20 30 40 50 60 70 80 90 100; do
  echo "--- f=$F PWM=$P"
  $S --sinal-t --amostra Inox_V2_lin${F}_pwm${P} --f $F --pwm $P --tau 1 --dt 1 --aquecer 30 --duracao 1.5
done; done
echo "=== d) PWM 100, 730-4600 Hz, 3 rep ==="
$S --varredura --amostra Inox_V2_diag_PWM --fmin 730 --fmax 4600 --n 15 --tau 1 --precisao 2 --repeticoes 3 --pwm 100 --aquecer 60 --cal nenhuma
$S --sinal-t --amostra Inox_V2_fim --f 203 --pwm 0 --tau 1 --dt 1 --duracao 0.2 --desligar
echo "Fim: $(date)"
} > "$LOG" 2>&1
chmod g+rw "$LOG" interface/Medidas/Inox_V2_* 2>/dev/null
