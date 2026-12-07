#!/bin/bash
# abre um .sim1 no SimulIDE (tela :77), dispensa o aviso de "travou", espera carregar, devolve o log
f="$1"; espera="${2:-15}"; log="${3:-/root/projetos/PSU/simulide/testes/ultimo.log}"
export DISPLAY=:77
for w in $(xdotool search --name 'SimulIDE' 2>/dev/null); do xdotool windowactivate --sync $w key ctrl+q 2>/dev/null; done
sleep 1; pkill -x simulide; sleep 0.5
(simulide "$f" > "$log" 2>&1 &)
for i in $(seq 1 $espera); do
  sleep 1
  grep -q 'Circuit Loaded' "$log" && break
  # aviso "Looks like SimulIDE crashed" (aparece se ele foi encerrado à força): botão Discard
  [ $i -ge 6 ] && xdotool mousemove 1093 577 click 1
done
grep -E 'null|Circuit Loaded|ERROR' "$log"
