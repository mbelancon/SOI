'''Figura das conexões do sistema SOI (STM32 Black Pill + componentes), pinagem conferida em firmware/src/main.c (2.7.1).

Uso:  python docs/images/system_wiring.py            (gera EN e PT em docs/images/)
Saída: system_wiring_<en|pt>.svg / .pdf / .png (300 dpi). Estilo do Marcos: Times, cores dodgerblue/coral/... .
Posição dos pinos é esquemática (agrupada por função), não a ordem física do conector.
'''
import os
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Polygon

plt.rcParams['font.family'] = ['Times New Roman', 'Liberation Serif', 'serif']
plt.rcParams['mathtext.fontset'] = 'stix'
plt.rcParams['svg.fonttype'] = 'none'     # texto editável no SVG
plt.rcParams['pdf.fonttype'] = 42

C = dict(v33='#d62728', gnd='#111111', i2s='dodgerblue', laser='coral', opt='#8a2be2', sync='#7f7f7f',
         fpwm='#1f4fd8', ftach='#2e9e44', f12='#e0a800', usb='#555555')

T = {
 'en': dict(
  title='SOI: system connections (firmware 2.7.1)',
  board='STM32 Black Pill', board2='WeAct, 25 MHz crystal, USB-C',
  mic='INMP441\nI2S microphone', cell='inside the photoacoustic cell',
  opt='OPT101\nphotodiode + amplifier', optnote='Vs = 3.3 V → Vout ≤ ~2 V\n(PA0 does not tolerate 5 V)',
  laser='Laser driver / module\n(TTL input) → laser 532 nm',
  r1='1 kΩ', r5='5 kΩ', pulldown='pull-down', c='1–10 nF at the input:\nsuggested, not installed', rec='dashed: not installed yet', 
  scope='Oscilloscope (sync, optional)',
  fan='4-wire PC fan\n(mechanical chopper)', fanblades='N blades or apertures:  f = rpm × N / 60',
  r330='330 Ω', r10='10 kΩ', pullup='pull-up',
  sup12l='12 V supply', sup12r='12 V supply', same='(may be the same supply)',
  pc='PC · SOI Controller', usb='USB-C CDC (data + 5 V)',
  gndnote='Common GND: board, supplies, sensors.\nPower the STM32 before the 12 V.',
  sw_pwm='PWM 5 kHz', sw_state='laser state', sw_pwm2='PWM 25 kHz', sw_tach='tach 2 pulses/rev',
  yellow='+12 V', black='GND', blue='PWM', green='TACH',
  legend='Pin positions are schematic (grouped by function).  All logic signals are 3.3 V.',
 ),
 'pt': dict(
  title='SOI: conexões do sistema (firmware 2.7.1)',
  board='STM32 Black Pill', board2='WeAct, cristal 25 MHz, USB-C',
  mic='INMP441\nmicrofone I2S', cell='dentro da célula fotoacústica',
  opt='OPT101\nfotodiodo + amplificador', optnote='Vs = 3,3 V → Vout ≤ ~2 V\n(PA0 não tolera 5 V)',
  laser='Driver / módulo de laser\n(entrada TTL) → laser 532 nm',
  r1='1 kΩ', r5='5 kΩ', pulldown='pull-down', c='1–10 nF na entrada:\nsugerido, não instalado', rec='tracejado: ainda não instalado', 
  scope='Osciloscópio (sincronismo, opcional)',
  fan='Ventoinha PC de 4 fios\n(chopper mecânico)', fanblades='N pás ou furos:  f = rpm × N / 60',
  r330='330 Ω', r10='10 kΩ', pullup='pull-up',
  sup12l='Fonte 12 V', sup12r='Fonte 12 V', same='(pode ser a mesma fonte)',
  pc='PC · SOI Controller', usb='USB-C CDC (dados + 5 V)',
  gndnote='GND comum: placa, fontes, sensores.\nLigar o STM32 antes dos 12 V.',
  sw_pwm='PWM 5 kHz', sw_state='estado do laser', sw_pwm2='PWM 25 kHz', sw_tach='tacômetro 2 pulsos/volta',
  yellow='+12 V', black='GND', blue='PWM', green='TACH',
  legend='A posição dos pinos é esquemática (agrupada por função).  Todos os sinais lógicos são de 3,3 V.',
 ),
}


def wire(ax, pts, color, lw=2.4, ls='-', z=2):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle='round', solid_joinstyle='round', zorder=z)


def dot(ax, x, y, color='k', r=0.75):
    ax.add_patch(Circle((x, y), r, fc=color, ec='none', zorder=6))


def pin(ax, x, y, color='k'):
    ax.add_patch(Circle((x, y), 0.95, fc='white', ec=color, lw=1.6, zorder=6))


def box(ax, x0, y0, x1, y1, fc='#f4f6f8', ec='#333', lw=1.6, r=1.2, z=3):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle='round,pad=0,rounding_size=%g' % r,
                                fc=fc, ec=ec, lw=lw, zorder=z))


def resistor(ax, x0, x1, y, color, label, label_dy=2.6, fs=10):
    '''zigue-zague horizontal de x0 a x1 em y'''
    n = 6
    w = (x1 - x0) / (n + 2)
    pts = [(x0, y), (x0 + w, y)]
    for i in range(n):
        pts.append((x0 + w * (1.5 + i), y + (1.4 if i % 2 == 0 else -1.4)))
    pts += [(x1 - w, y), (x1, y)]
    wire(ax, pts, color, lw=1.8, z=4)
    ax.text((x0 + x1) / 2, y + label_dy, label, ha='center', va='bottom', fontsize=fs, zorder=7)


def resistor_v(ax, x, y0, y1, color, label, side='r', fs=10, ls='-'):
    n = 6
    h = (y1 - y0) / (n + 2)
    pts = [(x, y0), (x, y0 + h)]
    for i in range(n):
        pts.append((x + (1.4 if i % 2 == 0 else -1.4), y0 + h * (1.5 + i)))
    pts += [(x, y1 - h), (x, y1)]
    wire(ax, pts, color, lw=1.8, z=4, ls=ls)
    ax.text(x + (2.4 if side == 'r' else -2.4), (y0 + y1) / 2, label, ha='left' if side == 'r' else 'right',
            va='center', fontsize=fs, zorder=7)


def gnd_symbol(ax, x, y):
    '''símbolo de terra com a haste descendo de (x, y)'''
    wire(ax, [(x, y), (x, y - 1.6)], C['gnd'], lw=1.8, z=4)
    for i, w in enumerate((2.4, 1.6, 0.8)):
        wire(ax, [(x - w, y - 1.6 - 0.9 * i), (x + w, y - 1.6 - 0.9 * i)], C['gnd'], lw=1.8, z=4)


def v33_tag(ax, x, y, label='3V3'):
    wire(ax, [(x, y), (x, y + 1.6)], C['v33'], lw=1.8, z=4)
    wire(ax, [(x - 1.8, y + 1.6), (x + 1.8, y + 1.6)], C['v33'], lw=2.2, z=4)
    ax.text(x, y + 2.3, label, ha='center', va='bottom', fontsize=9.5, color=C['v33'], zorder=7)


def draw(lang):
    t = T[lang]
    fig = plt.figure(figsize=(16.5, 10.2))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 165)
    ax.set_ylim(0, 102)
    ax.axis('off')

    ax.text(82.5, 99.2, t['title'], ha='center', va='center', fontsize=20, fontweight='bold')

    # ---------------------------------------------------------------- placa
    bx0, bx1, by0, by1 = 62, 100, 14, 92
    box(ax, bx0, by0, bx1, by1, fc='#e8f1fb', ec='#1b3a5c', lw=2.4, r=2.0, z=3)
    ax.text(81, 55, t['board'], ha='center', va='center', fontsize=17, fontweight='bold', color='#1b3a5c', zorder=7)
    ax.text(81, 51.2, t['board2'], ha='center', va='center', fontsize=11, color='#1b3a5c', zorder=7)
    # conector USB-C na borda inferior
    box(ax, 75, 11.2, 87, by0 + 0.4, fc='#cfd6dd', ec='#333', lw=1.4, r=1.0, z=4)
    ax.text(81, 12.7, 'USB-C', ha='center', va='center', fontsize=9, zorder=7)

    def bpin(side, y, name, func, color):
        x = bx0 if side == 'L' else bx1
        pin(ax, x, y, color)
        if side == 'L':
            ax.text(x + 1.9, y, r'$\bf{%s}$' % name + '  ' + func, ha='left', va='center', fontsize=10.5, zorder=7)
        else:
            ax.text(x - 1.9, y, func + '  ' + r'$\bf{%s}$' % name, ha='right', va='center', fontsize=10.5, zorder=7)
        return x, y

    # ---------------------------------------------------------------- INMP441 (esquerda, alto)
    mx0, mx1, my0, my1 = 8, 36, 62, 91
    box(ax, mx0, my0, mx1, my1, fc='#eaf4ff', ec='#1b5f9e')
    ax.text(22, 84.5, t['mic'], ha='center', va='center', fontsize=13, fontweight='bold', zorder=7)
    ax.text(22, 65.5, t['cell'], ha='center', va='center', fontsize=9.5, style='italic', color='#555', zorder=7)
    mic_pins = [('VDD', 89, C['v33']), ('WS', 83.5, C['i2s']), ('SCK', 78.5, C['i2s']), ('SD', 73.5, C['i2s']),
                ('L/R', 68.5, C['gnd'])]
    for nm, y, col in mic_pins:
        pin(ax, mx1, y, col)
        ax.text(mx1 - 1.8, y, nm, ha='right', va='center', fontsize=10.5, zorder=7)
    # fios placa -> mic
    p = bpin('L', 89, '3V3', '', C['v33']); wire(ax, [p, (mx1, 89)], C['v33'])
    p = bpin('L', 83.5, 'PB12', 'I2S2_WS', C['i2s']); wire(ax, [p, (mx1, 83.5)], C['i2s'])
    p = bpin('L', 78.5, 'PB13', 'I2S2_CK', C['i2s']); wire(ax, [p, (mx1, 78.5)], C['i2s'])
    p = bpin('L', 73.5, 'PB15', 'I2S2_SD', C['i2s']); wire(ax, [p, (mx1, 73.5)], C['i2s'])
    ax.annotate('', xy=(mx1 + 1.2, 73.5), xytext=(mx1 + 6, 73.5), arrowprops=dict(arrowstyle='-|>', color=C['i2s'], lw=0), zorder=8)
    ax.text(49, 85.2, 'WS', ha='center', fontsize=9.5, color=C['i2s'], zorder=7)
    ax.text(49, 80.2, 'SCK  (3,072 MHz)' if lang == 'pt' else 'SCK  (3.072 MHz)', ha='center', fontsize=9.5, color=C['i2s'], zorder=7)
    ax.text(49, 75.2, 'SD  (24 bits, 48 kHz)' if lang == 'pt' else 'SD  (24 bit, 48 kHz)', ha='center', fontsize=9.5, color=C['i2s'], zorder=7)
    # L/R ao GND
    wire(ax, [(mx1, 68.5), (mx1 + 4, 68.5)], C['gnd']); gnd_symbol(ax, mx1 + 4, 68.5)
    ax.text(mx1 + 8, 66.0, 'L/R → GND', ha='left', va='center', fontsize=9, color='#444', zorder=7)

    # ---------------------------------------------------------------- Laser (esquerda, meio)
    lx0, lx1, ly0, ly1 = 8, 36, 34, 55
    box(ax, lx0, ly0, lx1, ly1, fc='#fff1ea', ec='#b5482a')
    ax.text(22, 47.5, t['laser'], ha='center', va='center', fontsize=11.5, fontweight='bold', zorder=7)
    pin(ax, lx1, 40, C['laser'])
    ax.text(lx1 - 1.8, 40, 'IN (TTL)', ha='right', va='center', fontsize=10, zorder=7)
    # PA8 -> 1k -> nó -> IN
    p = bpin('L', 40, 'PA8', 'TIM1_CH1', C['laser'])
    ax.text(81 - 40.5, 43.0, '', fontsize=1)
    wire(ax, [p, (56, 40)], C['laser'])
    resistor(ax, 56, 48, 40, C['laser'], t['r1'], label_dy=2.0)
    wire(ax, [(48, 40), (lx1, 40)], C['laser'])
    dot(ax, 42, 40, C['laser'])
    resistor_v(ax, 42, 40, 30, C['laser'], t['r5'] + ' ' + t['pulldown'] + '\n(' + t['rec'] + ')', side='r', fs=9.5, ls=(0, (3, 2)))
    wire(ax, [(42, 30), (42, 28.5)], C['laser'], lw=1.8, ls=(0, (3, 2))); gnd_symbol(ax, 42, 28.5)
    ax.text(52, 36.6, t['sw_pwm'], ha='center', fontsize=9.5, color=C['laser'], zorder=7)
    ax.text(44, 24.4, t['c'], ha='left', va='center', fontsize=8.5, color='#555', zorder=7)

    # ---------------------------------------------------------------- fonte 12 V esquerda
    sx0, sx1, sy0, sy1 = 8, 36, 4, 14
    box(ax, sx0, sy0, sx1, sy1, fc='#fff8dc', ec='#8a6d00')
    ax.text(22, 6.8, t['sup12l'], ha='center', va='center', fontsize=11.5, fontweight='bold', zorder=7)
    pin(ax, 14, sy1, C['f12']); pin(ax, 26, sy1, C['gnd'])
    ax.text(14, sy1 - 1.9, '+12 V', ha='center', va='center', fontsize=8.5, zorder=7)
    ax.text(26, sy1 - 1.9, 'GND', ha='center', va='center', fontsize=8.5, zorder=7)
    wire(ax, [(14, sy1), (14, ly0)], C['f12'])
    pin(ax, 14, ly0, C['f12']); pin(ax, 26, ly0, C['gnd'])
    ax.text(14, ly0 + 1.9, '+12 V', ha='center', va='center', fontsize=8.5, zorder=7)
    ax.text(26, ly0 + 1.9, 'GND', ha='center', va='center', fontsize=8.5, zorder=7)
    wire(ax, [(26, sy1), (26, ly0)], C['gnd'])
    # GND comum: pino GND da placa (borda esquerda) -> junção em (26, 20)
    p = bpin('L', 20, 'GND', '', C['gnd'])
    wire(ax, [p, (26, 20)], C['gnd']); dot(ax, 26, 20, C['gnd'], 0.9)

    # ---------------------------------------------------------------- OPT101 (direita, alto)
    ox0, ox1, oy0, oy1 = 126, 156, 62, 82
    box(ax, ox0, oy0, ox1, oy1, fc='#f3ecff', ec='#6a2cb0')
    ax.text(141, 77.2, t['opt'], ha='center', va='center', fontsize=12, fontweight='bold', zorder=7)
    ax.text(141, 66.5, t['optnote'], ha='center', va='center', fontsize=9.2, color='#444', zorder=7)
    for nm, y, col in (('V+', 79.0, C['v33']), ('Vout', 71.5, C['opt'])):
        pin(ax, ox0, y, col)
        ax.text(ox0 + 1.8, y, nm, ha='left', va='center', fontsize=10.5, zorder=7)
    p = bpin('R', 79, '3V3', '', C['v33']); wire(ax, [p, (ox0, 79)], C['v33'])
    p = bpin('R', 71.5, 'PA0', 'ADC1_IN0', C['opt']); wire(ax, [p, (ox0, 71.5)], C['opt'])
    ax.annotate('', xy=(p[0] + 1.2, 71.5), xytext=(p[0] + 6, 71.5), arrowprops=dict(arrowstyle='-|>', color=C['opt'], lw=0), zorder=8)
    ax.text(112, 73.3, 'OPT101 → ADC', ha='center', fontsize=9.5, color=C['opt'], zorder=7)
    ax.text(112, 69.2, '12 bits, 200 kS/s', ha='center', fontsize=9.5, color=C['opt'], zorder=7)
    wire(ax, [(141, oy0), (141, oy0 - 1.2)], C['gnd'], lw=1.8); gnd_symbol(ax, 141, oy0 - 1.2)
    ax.text(143.5, oy0 - 3.0, 'GND', ha='left', va='center', fontsize=8.5, zorder=7)

    # ---------------------------------------------------------------- osciloscópio (direita, topo)
    cx0, cx1, cy0, cy1 = 126, 156, 86, 94
    box(ax, cx0, cy0, cx1, cy1, fc='#f1f1f1', ec='#666')
    ax.text(141, 90, t['scope'], ha='center', va='center', fontsize=10.5, zorder=7)
    pin(ax, cx0, 90, C['sync'])
    p = bpin('R', 90, 'PB0', 'GPIO', C['sync']); wire(ax, [p, (cx0, 90)], C['sync'], ls=(0, (4, 3)))
    ax.text(112, 91.8, t['sw_state'], ha='center', fontsize=9.5, color=C['sync'], zorder=7)

    # ---------------------------------------------------------------- ventoinha (direita, baixo)
    fx0, fx1, fy0, fy1 = 122, 156, 24, 56
    box(ax, fx0, fy0, fx1, fy1, fc='#eef7ee', ec='#2e7d32')
    ax.text(139, 51.3, t['fan'], ha='center', va='center', fontsize=12, fontweight='bold', zorder=7)
    # ícone de hélice (7 pás)
    import math
    hx, hy = 143, 39.5
    ax.add_patch(Circle((hx, hy), 6.6, fc='white', ec='#2e7d32', lw=1.3, zorder=4))
    for k in range(7):
        a0 = math.radians(k * 360 / 7)
        w = math.radians(30)
        pts = [(hx, hy)]
        for j in range(7):
            a = a0 + w * j / 6
            pts.append((hx + 5.8 * math.cos(a), hy + 5.8 * math.sin(a)))
        ax.add_patch(Polygon(pts, closed=True, fc='#9bc79b', ec='#2e7d32', lw=0.8, zorder=5))
    ax.add_patch(Circle((hx, hy), 1.3, fc='#2e7d32', ec='none', zorder=6))
    ax.text(139, 29.6, t['fanblades'], ha='center', va='center', fontsize=9.2, color='#333', zorder=7)
    # pinos: PWM (azul), TACH (verde) à esquerda
    for nm, y, col, lab in (('PWM', 44.5, C['fpwm'], t['blue']), ('TACH', 49.0, C['ftach'], t['green'])):
        pass
    pin(ax, fx0, 41, C['fpwm']); ax.text(fx0 + 1.8, 41, 'PWM', ha='left', va='center', fontsize=10, zorder=7)
    pin(ax, fx0, 47, C['ftach']); ax.text(fx0 + 1.8, 47, 'TACH', ha='left', va='center', fontsize=10, zorder=7)
    # PA2 -> 330 -> PWM
    p = bpin('R', 41, 'PA2', 'TIM9_CH1', C['fpwm'])
    wire(ax, [p, (106, 41)], C['fpwm'])
    resistor(ax, 106, 114, 41, C['fpwm'], t['r330'], label_dy=-4.6)
    wire(ax, [(114, 41), (fx0, 41)], C['fpwm'])
    ax.text(110, 43.4, t['sw_pwm2'], ha='center', fontsize=9.5, color=C['fpwm'], zorder=7)
    # PA1 <- TACH (com pull-up 10k a 3V3)
    p = bpin('R', 47, 'PA1', 'TIM5_CH2', C['ftach'])
    wire(ax, [p, (fx0, 47)], C['ftach'])
    dot(ax, 108, 47, C['ftach'])
    resistor_v(ax, 108, 47, 56.5, C['ftach'], t['r10'] + ' ' + t['pullup'], side='r', fs=9.2)
    v33_tag(ax, 108, 56.5)
    ax.annotate('', xy=(p[0] + 1.2, 47), xytext=(p[0] + 5, 47), arrowprops=dict(arrowstyle='-|>', color=C['ftach'], lw=0), zorder=8)
    ax.text(116, 48.7, '', fontsize=1)
    ax.text(117.2, 44.0, '', fontsize=1)

    # alimentação da ventoinha: 12 V amarelo, GND preto (pinos na borda inferior)
    pin(ax, 130, fy0, C['f12']); ax.text(130, fy0 + 1.9, '+12 V', ha='center', va='center', fontsize=8.5, zorder=7)
    pin(ax, 140, fy0, C['gnd']); ax.text(140, fy0 + 1.9, 'GND', ha='center', va='center', fontsize=8.5, zorder=7)
    rx0, rx1, ry0, ry1 = 122, 156, 4, 14
    box(ax, rx0, ry0, rx1, ry1, fc='#fff8dc', ec='#8a6d00')
    ax.text(139, 6.8, t['sup12r'], ha='center', va='center', fontsize=11.5, fontweight='bold', zorder=7)
    ax.text(150.5, 9.5, '', fontsize=1)
    pin(ax, 130, ry1, C['f12']); pin(ax, 140, ry1, C['gnd'])
    ax.text(130, ry1 - 1.9, '+12 V', ha='center', va='center', fontsize=8.5, zorder=7)
    ax.text(140, ry1 - 1.9, 'GND', ha='center', va='center', fontsize=8.5, zorder=7)
    wire(ax, [(130, ry1), (130, fy0)], C['f12'])
    wire(ax, [(140, ry1), (140, fy0)], C['gnd'])
    ax.text(131.2, 19.0, t['yellow'], ha='left', va='center', fontsize=8.5, color='#8a6d00', zorder=7)
    ax.text(141.2, 19.0, t['black'], ha='left', va='center', fontsize=8.5, zorder=7)
    # GND comum: placa (borda direita) -> junção em (140, 20)
    p = bpin('R', 20, 'GND', '', C['gnd'])
    wire(ax, [p, (140, 20)], C['gnd']); dot(ax, 140, 20, C['gnd'], 0.9)
    ax.text(150, 9.9, '', fontsize=1)
    ax.text(139, 1.6, t['same'], ha='center', va='center', fontsize=8.8, style='italic', color='#555', zorder=7)

    # ---------------------------------------------------------------- PC / USB
    px0, px1, py0, py1 = 66, 96, 1.2, 7.4
    box(ax, px0, py0, px1, py1, fc='#eeeeee', ec='#444')
    ax.text(81, 4.3, t['pc'], ha='center', va='center', fontsize=11.5, fontweight='bold', zorder=7)
    wire(ax, [(81, 11.2), (81, py1)], C['usb'], lw=3.2)
    ax.text(83.0, 9.3, t['usb'], ha='left', va='center', fontsize=9.5, color=C['usb'], zorder=7)

    # nota GND comum e legenda
    ax.text(81, 31.5, t['gndnote'], ha='center', va='center', fontsize=9.5, color='#333', zorder=7,
            bbox=dict(boxstyle='round,pad=0.4', fc='white', ec='#bbb', lw=0.8))
    ax.text(81, 96.0, t['legend'], ha='center', va='center', fontsize=10.5, style='italic', color='#444')

    out = os.path.dirname(os.path.abspath(__file__))
    for ext in ('svg', 'pdf', 'png'):
        fig.savefig(os.path.join(out, 'system_wiring_%s.%s' % (lang, ext)), dpi=300, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    for lang in (sys.argv[1:] or ['en', 'pt']):
        draw(lang)
