#!/bin/bash
# Medida de ruido da celula V2 para a figura de ruido/Allan do artigo (Sinal x t pelo modo sem janela).
# Um bloco por frequencia (10, 100 e 1000 Hz): lock-in com tau 1 s, um ponto por segundo, DURACAO min cada.
#   BLOQ = laser ligado e modulado (PWM 100) com o feixe BLOQUEADO antes da celula (piso real: inclui a
#          interferencia eletrica coerente do driver/PWM); e DESL = laser desligado (PWM 0) por DURACAO_DESL min.
# Antes de lancar: FECHAR a interface (a serial so abre num programa), confirmar o feixe bloqueado.
# Uso:  ./ruido_allan_V2.sh --confirmo-feixe-bloqueado [--simulado] [--duracao MIN] [--duracao-desl MIN]
#       lancar independente da sessao:  nohup setsid ./ruido_allan_V2.sh --confirmo-feixe-bloqueado &
# Saida: interface/Medidas/Ruido_V2_*  (CSV+PNG por bloco) e interface/logs/ruido_allan_V2_<data>.log
cd "$(dirname "$0")" || exit 1
DUR=20; DUR_DESL=10; SIM=""; OK=0
while [ $# -gt 0 ]; do case "$1" in
  --confirmo-feixe-bloqueado) OK=1;; --simulado) SIM="--simulado"; OK=1;;
  --duracao) DUR=$2; shift;; --duracao-desl) DUR_DESL=$2; shift;;
  *) echo "argumento desconhecido: $1"; exit 2;; esac; shift; done
[ $OK = 1 ] || { echo "Confirme o feixe bloqueado: use --confirmo-feixe-bloqueado"; exit 2; }
if [ -z "$SIM" ] && pgrep -f "soi_controller.py" >/dev/null; then
  echo "soi_controller.py esta em execucao (medida em curso?). Feche a interface antes."; exit 3; fi
PY=${PY:-$HOME/.venvs/soi/bin/python}
export QT_QPA_PLATFORM=offscreen
mkdir -p interface/logs; LOG=interface/logs/ruido_allan_V2_$(date +%Y%m%d_%H%M%S).log
umask 002
{
echo "Inicio: $(date)"
for F in 10 100 1000; do
  echo "=== ${F} Hz, feixe bloqueado, PWM 100, ${DUR} min ==="
  "$PY" interface/soi_controller.py --sinal-t $SIM --amostra Ruido_V2_bloq --f $F --pwm 100 --tau 1 --dt 1 --aquecer 120 --duracao $DUR
  echo "=== ${F} Hz, laser desligado, PWM 0, ${DUR_DESL} min ==="
  "$PY" interface/soi_controller.py --sinal-t $SIM --amostra Ruido_V2_desl --f $F --pwm 0 --tau 1 --dt 1 --duracao $DUR_DESL --desligar
done
echo "Fim: $(date)"
} 2>&1 | tee -a "$LOG"
chmod g+rw "$LOG" interface/Medidas/Ruido_V2_* 2>/dev/null
