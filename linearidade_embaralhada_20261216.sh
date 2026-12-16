#!/bin/bash
# Linearidade do laser (PWM 10-100 %) em ORDEM EMBARALHADA, para separar deriva de nao-linearidade.
# Inox, feixe aberto, SEM disco de chopper no feixe, interface fechada. Cada medida = um processo novo (filtros zerados).
# Por frequencia (padrao 203 e 3800 Hz): 2 passes; em cada passe, os 10 niveis em ordem aleatoria (semente no log), com a
# referencia PWM 100 % no inicio, a cada 4 niveis e no fim (4 refs) para medir a deriva. Cada medida: warm-up 20 s + 1 min.
# Duracao: 14 medidas x ~1,7 min x 2 passes x 2 freq = ~95 min (so 1 freq: ~48 min).
# Uso: nohup setsid ./linearidade_embaralhada_20261216.sh --confirmo-feixe-aberto [--freqs "203 3800"] [--semente N] >/dev/null 2>&1 &
cd "$(dirname "$0")" || exit 1
FREQS="203 3800"; SEED=$RANDOM; OK=0
while [ $# -gt 0 ]; do case "$1" in
  --confirmo-feixe-aberto) OK=1;; --freqs) FREQS=$2; shift;; --semente) SEED=$2; shift;;
  *) echo "argumento desconhecido: $1"; exit 2;; esac; shift; done
[ $OK = 1 ] || { echo "use --confirmo-feixe-aberto (Inox montado, sem disco no feixe, interface fechada)"; exit 2; }
ps -eo args | grep -q "[s]oi_controller\.py" && { echo "soi_controller em execucao"; exit 3; }
PY=${PY:-$HOME/.venvs/soi/bin/python}; export QT_QPA_PLATFORM=offscreen; umask 002
mkdir -p interface/logs; LOG=interface/logs/linearidade_embaralhada_20261216_$(date +%H%M%S).log
medir() {  # f pwm rotulo
  "$PY" interface/soi_controller.py --sinal-t --amostra "Inox_V2_linEmb_f$1_$3_pwm$2" --f "$1" --pwm "$2" --tau 1 --dt 1 --aquecer 20 --duracao 1
}
{
echo "Inicio: $(date); semente $SEED; freqs $FREQS"
for F in $FREQS; do for P in 1 2; do
  ORD=$(printf '%s\n' 10 20 30 40 50 60 70 80 90 100 | shuf --random-source=<(yes $((SEED+F+P))))
  echo "=== f=$F passe $P; ordem: $(echo $ORD | tr '\n' ' ') ==="
  i=0; medir $F 100 p${P}ref0
  for L in $ORD; do
    i=$((i+1)); medir $F $L p${P}n$i
    [ $((i % 4)) = 0 ] && [ $i -lt 10 ] && medir $F 100 p${P}ref$((i/4))
  done
  medir $F 100 p${P}ref3
done; done
"$PY" interface/soi_controller.py --sinal-t --amostra Inox_V2_linEmb_fim --f 203 --pwm 0 --tau 1 --dt 1 --duracao 0.2 --desligar
echo "Fim: $(date)"
} > "$LOG" 2>&1
chmod g+rw "$LOG" interface/Medidas/Inox_V2_linEmb_* 2>/dev/null
