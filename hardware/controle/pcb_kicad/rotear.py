#!/usr/bin/env python3
"""Classes de trilha + roteamento automático (Freerouting) da placa de controle.

Uso: python3 rotear.py [passes]
  lê controle.kicad_pcb (gerado por gera_placa.py), grava controle_roteada.kicad_pcb
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import pcbnew

AQUI = Path(__file__).parent
ENTRADA = AQUI / 'controle.kicad_pcb'
SAIDA = AQUI / 'controle_roteada.kicad_pcb'
JAR = Path('/root/tools/freerouting/freerouting-2.6.0.jar')

# redes de potência (até 3 A; emissores ~1 A): trilha larga e folga para ~100 V entre trilhos
POTENCIA = ['+50V', '-50V', 'COL+', 'COL-', 'SAIDA+', 'SAIDA-', 'OUT+', 'OUT-', 'GND_P',
            'N159', 'N160', 'E16', 'N028', 'N161', 'E17']


def mm(v):
    return pcbnew.FromMM(float(v))


def classes(board):
    ds = board.GetDesignSettings()
    ns = ds.m_NetSettings
    padrao = ns.GetDefaultNetclass()
    fina = os.environ.get('PSU_FINA', '1') != '0'   # padrão: trilhas finas (mais passagens entre pernas); PSU_FINA=0 desliga
    padrao.SetTrackWidth(mm(0.25 if fina else 0.3)); padrao.SetClearance(mm(0.2 if fina else 0.25))
    padrao.SetViaDiameter(mm(0.9)); padrao.SetViaDrill(mm(0.45))
    pot = pcbnew.NETCLASS('Potencia')
    pot.SetTrackWidth(mm(1.5 if fina else 2.0)); pot.SetClearance(mm(0.6))   # 1,5 mm: 3 A com ~10 °C de aquecimento (1 oz)
    pot.SetViaDiameter(mm(1.8)); pot.SetViaDrill(mm(1.0))
    ns.SetNetclass('Potencia', pot)
    alim = pcbnew.NETCLASS('Alimentacao')
    alim.SetTrackWidth(mm(0.5 if fina else 0.6)); alim.SetClearance(mm(0.25 if fina else 0.3))
    alim.SetViaDiameter(mm(1.0)); alim.SetViaDrill(mm(0.5))
    ns.SetNetclass('Alimentacao', alim)
    ns.ClearNetclassPatternAssignments()
    for n in POTENCIA:
        ns.SetNetclassPatternAssignment(n, 'Potencia'); ns.SetNetclassPatternAssignment(n + '~*', 'Potencia')
    for n in ('+12V', '-12V', '+5V', 'GND', 'BOBINA', 'DRV+', 'DRV-'):
        ns.SetNetclassPatternAssignment(n, 'Alimentacao'); ns.SetNetclassPatternAssignment(n + '~*', 'Alimentacao')
    ns.RecomputeEffectiveNetclasses()
    ds.m_TrackMinWidth = mm(0.25)
    ds.m_MinClearance = mm(0.2)
    ds.m_MinResolvedSpokes = 1       # pads de GND apertados entre trilhas ficam com 1 raio de ligação ao plano
    for net in board.GetNetsByName().values():
        if net.GetNetCode() > 0:
            net.SetNetClass(ns.GetEffectiveNetClass(net.GetNetname()))


def area_proibida(board, x0, y0, x1, y1, nome, so_frente=False):
    """Rule area sem trilhas e sem vias nas duas camadas (coordenadas do KiCad, mm)."""
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu)
    if not so_frente:
        ls.AddLayer(pcbnew.B_Cu)
    z.SetLayerSet(ls)
    z.SetZoneName(nome)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(mm(x), mm(y))
    board.Add(z)


def proibicoes(board):
    # borda: faixa de 0,8 mm sem cobre (o Freerouting não aplica a folga da borda do KiCad)
    bb = board.GetBoardEdgesBoundingBox()
    X0, Y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
    X1, Y1 = X0 + pcbnew.ToMM(bb.GetWidth()), Y0 + pcbnew.ToMM(bb.GetHeight())
    f = 0.8
    area_proibida(board, X0 - 1, Y0 - 1, X1 + 1, Y0 + f, 'borda'); area_proibida(board, X0 - 1, Y1 - f, X1 + 1, Y1 + 1, 'borda')
    area_proibida(board, X0 - 1, Y0 - 1, X0 + f, Y1 + 1, 'borda'); area_proibida(board, X1 - f, Y0 - 1, X1 + 1, Y1 + 1, 'borda')
    # ponte de cobre dos net ties: o Freerouting não a enxerga
    for fp in board.GetFootprints():
        if fp.GetReference().startswith('NT'):
            ps = [p.GetPosition() for p in fp.Pads()]
            xa, xb = sorted(pcbnew.ToMM(p.x) for p in ps)
            ya, yb = sorted(pcbnew.ToMM(p.y) for p in ps)
            if xb - xa > yb - ya:
                area_proibida(board, xa + 1.1, ya - 1.0, xb - 1.1, yb + 1.0, 'net tie', so_frente=True)
            else:
                area_proibida(board, xa - 1.0, ya + 1.1, xb + 1.0, yb - 1.1, 'net tie', so_frente=True)


def planos_gnd(board):
    """Plano de GND nas duas camadas, no espaço que sobrou depois do roteamento."""
    net = board.FindNet('GND')
    bb = board.GetBoardEdgesBoundingBox()
    for camada in (pcbnew.B_Cu, pcbnew.F_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(camada); z.SetNet(net); z.SetZoneName('GND')
        z.SetLocalClearance(mm(0.35)); z.SetMinThickness(mm(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.4)); z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in ((bb.GetX(), bb.GetY()), (bb.GetRight(), bb.GetY()),
                     (bb.GetRight(), bb.GetBottom()), (bb.GetX(), bb.GetBottom())):
            o.Append(x, y)
        board.Add(z)


def main():
    passes = sys.argv[1] if len(sys.argv) > 1 else '40'
    board = pcbnew.LoadBoard(str(ENTRADA))
    classes(board)
    proibicoes(board)
    dsn = AQUI / 'controle.dsn'
    ses = AQUI / 'controle.ses'
    if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
        raise SystemExit('falha ao exportar o DSN')
    # placa SEM VIAS (pedido do usuário): tira do DSN as vias disponíveis; o roteador só troca
    # de camada nas pernas dos componentes (furos passantes)
    txt = dsn.read_text()
    txt = re.sub(r'\n\s*\(via "Via[^\n]*\)', '', txt, count=1)
    txt = re.sub(r'\(circuit\s*\(use_via "[^"]*"\)\s*\)', '', txt)
    dsn.write_text(txt)
    cmd = ['java', '-Djava.awt.headless=true', '-jar', str(JAR), '-de', str(dsn), '-do', str(ses),
           '-mp', passes, '-mt', '6', '--gui.enabled=false', '--router.neck_width_um=300']
    print(' '.join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    log = AQUI / 'freerouting.log'
    log.write_text(r.stdout + r.stderr)
    if not ses.exists():
        raise SystemExit(f'sem .ses; veja {log}')
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        raise SystemExit('falha ao importar o SES')
    planos_gnd(board)
    board.Save(str(SAIDA))
    subprocess.run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--save-board', '--format', 'json',
                    '-o', str(AQUI / 'drc.json'), str(SAIDA)], capture_output=True)
    print('gravado', SAIDA)


if __name__ == '__main__':
    main()
