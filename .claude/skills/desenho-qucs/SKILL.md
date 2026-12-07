---
name: desenho-qucs
description: Desenhar, conferir e simular esquemáticos do Qucs-S da fonte PSU de forma legível — blocos com moldura, fios de verdade dentro de cada bloco, rótulos (CVP, VLP, CP, FVP1...) entre blocos, canal + em cima e - espelhado embaixo — gerados por script, conferidos automaticamente (pinos soltos, curtos, ligações contra a netlist SPICE) e simulados no Qucs-S numa tela virtual. Use ao criar ou alterar qualquer .sch, quando o usuário reclamar que o esquema está ilegível, ou pedir para ver a simulação no Qucs-S.
---

> Skill específica do PSU (os geradores qucs/gera_*.py importam estes scripts). O método geral, as
> ferramentas compartilhadas e as lições valem para todos os projetos na skill de usuário `eletronica`
> (~/.claude/skills/eletronica) — mantenha as duas em sincronia quando melhorar um script.

# Desenho de esquemáticos no Qucs-S

O usuário lê os esquemas no Qucs-S. Fluxo obrigatório: **desenhar por script → verificar → conferir
ligações → olhar a imagem → simular no Qucs-S → só então entregar.**

Arquivos (`scripts/`):
- `qucs_draw.py` — biblioteca: `Schematic`, `block(x0, y0, mirror)`, componentes (`R`, `C`, `Z`, `D4007`,
  `Q`, `TIP`, `OP` (LM324), `V`, `Vrect`, `IProbe`, `Pot`, `Relay`), `wire(*pontos)`, `label`, `gnd`,
  `gnd_up`, `text`, `verifica()` (pinos/fios soltos, componentes sobrepostos, CURTO).
- `confere.py desenho.sch referencia.cir --ignora ...` — exporta a netlist pelo Qucs-S e compara as
  redes com o circuito SPICE de referência. Tem de dar **0 diferenças**.
- `vtela.py` — Qucs-S numa tela virtual (Xvfb :77, 1920x1080): `abre arq.sch [--simula]`, `foto`,
  `tecla F2`, `clica X Y`, `fecha`. Use quando o usuário não estiver olhando a tela dele.
- `mostra.py` — abre na tela do usuário (sessão do `gabriel`, precisa de "remote interaction"
  habilitado no RDP; sem isso cliques e teclas não chegam).

Exemplo completo: `qucs/gera_controle.py` (gera `qucs/PSU - controle.sch`).

## Estilo (tirado de `Power Supply/PSU.sch` do usuário)

- Canal + em cima, canal - embaixo: o bloco negativo é o mesmo código com `mirror=True`.
  Não passe `mirror=1` nos componentes do bloco espelhado: o espelho do bloco já vira tudo
  (passar os dois desfaz o espelho e já causou curto C-E nos TIP142).
- Faixa do meio: alimentações (Vp12/Vn12, Vp50/Vn50, Vcc), fontes que fazem o papel do ATmega
  (PWMP/PWMN, ON), driver dos relés, AREF, `.TR` e `SpiceOptions rshunt=1e12`.
- Rótulos entre blocos com os nomes do projeto: CVP/CVN, FBP/FBN, PSP/PSN, VLP/VLN, CP/CN,
  FVP1/FVP2/FVN1/FVN2, RLY, Vp12/Vn12. LM324 sempre com Vp12/Vn12 nos pinos de alimentação.
- Gráficos à direita (um por canal), como nos esquemas do usuário.

## Geometria

Qucs-S aplica espelho (y → -y) e depois `rot` vezes (x, y) → (y, -x). Portas na orientação 0 estão em
`PORTS` de `qucs_draw.py` (ex.: LM324 + em (-40,-20), - em (-40,20), saída (60,0); `_BJT` B (-30,0),
C (0,-30), E (0,30); TIP C (20,-30), B (-30,0), E (20,50); trimpot B (-40,0), M (0,-20), T (40,0)).
Fios só horizontais/verticais (`wire` recusa diagonal). Fio que passa sobre um pino liga nele.

## Imagem

`qucs-s -p` (sem tela) pinta texto preto em fundo preto em PNG: exporte **SVG** e converta com
`magick -density 60 -background white x.svg -flatten x.png`. O modo de impressão não conhece
`SpiceOptions`: renderize uma cópia sem essa linha.

## Simular

Na tela virtual: `python3 scripts/vtela.py abre "qucs/PSU - controle.sch" --simula`, espere o
console mostrar "Simulation successful", `vtela.py clica 1110 734` (Exit) e capture. Ctrl+roda do
mouse dá zoom. Para números, prefira o ngspice direto (`sim/spice`, skill `simular`).
