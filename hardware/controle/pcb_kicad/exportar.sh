#!/usr/bin/env bash
# Gera as saídas da placa roteada: Gerbers + furação (zip), imagem das camadas e renders 3D.
# Uso: ./exportar.sh [placa.kicad_pcb]   (padrão: controle_roteada.kicad_pcb)
set -euo pipefail
cd "$(dirname "$0")"
PCB=${1:-controle_roteada.kicad_pcb}

rm -rf gerber && mkdir gerber
kicad-cli pcb export gerbers -o gerber/ \
    -l F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts "$PCB" >/dev/null
kicad-cli pcb export drill -o gerber/ --excellon-separate-th --generate-map --map-format gerberx2 "$PCB" >/dev/null
rm -f Gerber_controle.zip && (cd gerber && zip -q ../Gerber_controle.zip ./*)

# camadas (frente vermelha, trás azul, borda, serigrafia e desenho do dissipador)
kicad-cli pcb export svg -o placa_controle_roteada.svg --mode-single --page-size-mode 2 --exclude-drawing-sheet \
    -l B.Cu,F.Cu,F.Silkscreen,Edge.Cuts,Dwgs.User "$PCB" >/dev/null
rsvg-convert -z 6 -b white placa_controle_roteada.svg -o placa_controle_roteada.png
# 1:1 na tela do usuário (Philips 223V5LH + Gwenview: 4,315 px/mm medidos), com margem branca de 8 mm
rsvg-convert -z "$(python3 -c 'print(4.315 / (96 / 25.4))')" -b white placa_controle_roteada.svg -o /tmp/psu_1x1_$$.png
magick /tmp/psu_1x1_$$.png -bordercolor white -border 35 -units PixelsPerCentimeter -density 43.15 placa_controle_1x1_tela.png
rm -f placa_controle_roteada.svg /tmp/psu_1x1_$$.png

kicad-cli pcb render -o render_3d_topo.png --side top --width 2400 --height 1300 --quality high "$PCB" >/dev/null
kicad-cli pcb render -o render_3d_perspectiva.png --perspective --rotate -45,0,-25 --zoom 0.9 \
    --width 2400 --height 1500 --quality high "$PCB" >/dev/null
echo "gerado: Gerber_controle.zip, placa_controle_roteada.png, placa_controle_1x1_tela.png, render_3d_*.png"
