#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interface language for the SOI Controller (Portuguese or English).

The interface is written in Portuguese. When the language is English, `install()` wraps the Qt and
pyqtgraph calls that put text on screen (labels, buttons, tooltips, titles, combo items, dialogs, plot
labels, legends) so that each text goes through `tr()` first. Only what is shown changes: the strings
inside the program stay in Portuguese, so data files (names, CSV columns and header keys) are the same
in both languages and old files keep loading.

Language choice: the SOI_LANG environment variable (pt or en) wins; otherwise the Windows display
language (Portuguese -> pt, anything else -> en); on other systems, the locale.

To translate a new text, add it to EN below (the Portuguese text exactly as in the code). Texts built
from pieces (f-strings) are translated piece by piece, so add the fixed pieces.
"""

import os
import re
import sys


def _detect_language():
    v = os.environ.get('SOI_LANG', '').strip().lower()[:2]
    if v in ('pt', 'en'):
        return v
    if sys.platform == 'win32':
        try:
            import ctypes
            lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return 'pt' if (lid & 0x3FF) == 0x16 else 'en'      # 0x16 = Portuguese (Brazil and Portugal)
        except Exception:
            pass
    for k in ('LC_ALL', 'LC_MESSAGES', 'LANG', 'LANGUAGE'):
        v = os.environ.get(k, '')
        if v and v not in ('C', 'POSIX', 'C.UTF-8'):
            return 'pt' if v.lower().startswith('pt') else 'en'
    try:
        import locale
        loc = (locale.getlocale()[0] or '').lower()
    except Exception:
        loc = ''
    return 'pt' if loc.startswith('pt') else 'en'


LANG = _detect_language()

_cache = {}
_frag_re = None
# Applied after the piece-by-piece translation (English only)
_POST = (
    (re.compile(r'(\d),(\d)'), r'\1.\2'),                  # decimal comma
    (re.compile(r'(\d(?: ?(?:[kKmµ]?Hz|min|h|s))?)[ \u00a0]a[ \u00a0](\d)'), r'\1 to \2'),
    (re.compile(r'\bde (?=[\d.]+(?: ?[kKmµ]?Hz)? to \d)'), 'from '),
    (re.compile(r'(\d) de (\d)'), r'\1 of \2'),
    (re.compile(r'(\d %) em '), r'\1 at '),
    (re.compile(r'(\d) em (\d)'), r'\1 in \2'),
    (re.compile(r'\bcom ([\d.]+ mm is thermally thick)'), r'with \1'),
)


# Short words translated only when they are the whole text (never inside a sentence)
EN_EXACT = {
    'Esquema': 'Schematic',
    'Amostra': 'Sample',
    'Ajustar': 'Fit',
    'Etanol': 'Ethanol',
    'Água': 'Water',
    'Ar': 'Air',
    'Ao vivo': 'Live',
    'Medindo...': 'Measuring...',
    '■ Parar': '■ Stop',
    'Sem sinal': 'No signal',
    'Fundo medido.': 'Background measured.',
    'Ajustando...': 'Fitting...',
    'Laser de prova contínuo': 'Continuous probe laser',
    'a': 'to',
    'fim': 'end',
    'de': 'from',
    'Tempo': 'Time',
}


def _build():
    global _frag_re
    keys = sorted((k for k in EN if re.search(r'[A-Za-zÀ-ÿ]', k)), key=len, reverse=True)
    parts = []
    for k in keys:
        p = re.escape(k)
        if re.match(r'\w', k):
            p = r'(?<!\w)' + p
        if re.search(r'\w$', k):
            p = p + r'(?!\w)'
        parts.append(p)
    _frag_re = re.compile('|'.join(parts))


def _frag(m):
    return EN[m.group(0)]


def tr(s):
    '''Text s in the interface language.'''
    if LANG == 'pt' or not isinstance(s, str) or not s:
        return s
    r = _cache.get(s)
    if r is None:
        r = EN.get(s) or EN_EXACT.get(s)
        if r is None:
            if _frag_re is None:
                _build()
            r = _frag_re.sub(_frag, s)
            for rx, rep in _POST:
                r = rx.sub(rep, r)
        if len(_cache) > 5000:
            _cache.clear()
        _cache[s] = r
    return r


def _wrap(cls, name, idx=(0,), kw=(), lists=False):
    '''Make cls.name translate its positional arguments idx (and keywords kw) that are strings.'''
    orig = getattr(cls, name, None)
    if orig is None or getattr(orig, '_soi_tr', False):
        return

    def f(*a, **k):
        a = list(a)
        for i in idx:
            if i < len(a):
                if isinstance(a[i], str):
                    a[i] = tr(a[i])
                elif lists and isinstance(a[i], (list, tuple)):
                    a[i] = [tr(x) for x in a[i]]
        for n in kw:
            if isinstance(k.get(n), str):
                k[n] = tr(k[n])
        return orig(*a, **k)
    f._soi_tr = True
    setattr(cls, name, f)


def _tr_ctor(module, name):
    '''Replace module.name with a subclass whose constructor translates its first text argument.'''
    base = getattr(module, name)
    if getattr(base, '_soi_tr', False):
        return

    def __init__(self, *a, **k):
        a = [tr(x) if isinstance(x, str) else x for x in a]
        if isinstance(k.get('text'), str):
            k['text'] = tr(k['text'])
        if isinstance(k.get('title'), str):
            k['title'] = tr(k['title'])
        base.__init__(self, *a, **k)
    sub = type(name, (base,), {'__init__': __init__, '_soi_tr': True})
    setattr(module, name, sub)


def install(QtWidgets, QtGui, pg):
    '''Translate everything the interface puts on screen (does nothing in Portuguese).'''
    if LANG == 'pt':
        return
    W = QtWidgets
    # Methods are patched first (self is argument 0, so the text is argument 1)
    for cls, name in ((W.QLabel, 'setText'), (W.QAbstractButton, 'setText'), (W.QWidget, 'setToolTip'),
                      (W.QWidget, 'setWindowTitle'), (W.QGroupBox, 'setTitle'), (W.QLineEdit, 'setPlaceholderText'),
                      (W.QAbstractSpinBox, 'setSpecialValueText'), (W.QMessageBox, 'setText'),
                      (W.QMessageBox, 'setInformativeText'), (W.QTextEdit, 'setHtml'), (W.QTextEdit, 'setPlainText'),
                      (W.QMenu, 'addMenu'), (W.QMenu, 'addAction'), (W.QMenu, 'setTitle'), (QtGui.QAction, 'setText')):
        _wrap(cls, name, idx=(1,))
    _wrap(W.QMessageBox, 'addButton', idx=(1,))
    _wrap(W.QTabWidget, 'addTab', idx=(2,))
    _wrap(W.QTabWidget, 'setTabText', idx=(2,))
    _wrap(W.QTabWidget, 'setTabToolTip', idx=(2,))
    _wrap(W.QComboBox, 'addItem', idx=(1, 2))
    _wrap(W.QComboBox, 'addItems', idx=(1,), lists=True)
    _wrap(W.QComboBox, 'insertItem', idx=(2, 3))
    _wrap(W.QComboBox, 'setItemText', idx=(2,))
    _wrap(W.QComboBox, 'setItemData', idx=(2,))
    _wrap(QtGui.QPainter, 'drawText', idx=(1, 2, 3, 4, 5, 6))
    for name in ('information', 'warning', 'critical', 'question'):
        orig = getattr(W.QMessageBox, name)

        def box(*a, _orig=orig, **k):
            return _orig(*[tr(x) if isinstance(x, str) else x for x in a], **k)
        setattr(W.QMessageBox, name, staticmethod(box))
    for name in ('getOpenFileName', 'getSaveFileName'):
        orig = getattr(W.QFileDialog, name)

        def dlg(*a, _orig=orig, **k):
            a = list(a)
            for i in (1, 3):                    # caption and filter (not the folder)
                if i < len(a) and isinstance(a[i], str):
                    a[i] = tr(a[i])
            for n in ('caption', 'filter'):
                if isinstance(k.get(n), str):
                    k[n] = tr(k[n])
            return _orig(*a, **k)
        setattr(W.QFileDialog, name, staticmethod(dlg))
    for name in ('QLabel', 'QPushButton', 'QCheckBox', 'QRadioButton', 'QGroupBox'):
        base = getattr(W, name)
        _tr_ctor(W, name)
        try:                                    # pyqtgraph looks some widget types up by exact class
            from pyqtgraph.WidgetGroup import WidgetGroup
            if base in WidgetGroup.classes:
                WidgetGroup.classes[getattr(W, name)] = WidgetGroup.classes[base]
        except Exception:
            pass
    # pyqtgraph
    _wrap(pg.PlotItem, 'setLabel', idx=(2,), kw=('text',))
    _wrap(pg.PlotItem, 'setTitle', idx=(1,), kw=('title',))
    _wrap(pg.AxisItem, 'setLabel', idx=(1,), kw=('text',))
    _wrap(pg.LegendItem, 'addItem', idx=(2,))
    _wrap(pg.TextItem, 'setText', idx=(1,))
    _wrap(pg.TextItem, 'setHtml', idx=(1,))
    _wrap(pg.LabelItem, 'setText', idx=(1,))

# Portuguese text -> English text (exact strings and pieces of composed messages)
EN = {
    ' - problemas: ':
        ' - problems: ',
    ' (esperado ':
        ' (expected ',
    '), desvio de f<sup>−':
        '), deviation from f<sup>−',
    ' dB rms, fase constante ± ':
        ' dB rms, constant phase ± ',
    ' pontos, ':
        ' points, ',
    'arquivo sem dados':
        'file has no data',
    'não é uma varredura de fotoacústica (colunas de OPT101 e INMP441 não encontradas)':
        'not a photoacoustic sweep (OPT101 and INMP441 columns not found)',
    'arquivo sem pontos':
        'file has no points',
    'não registrada':
        'not recorded',
    'Corte PAS = ':
        'PAS cutoff = ',
    'Corte PAS < ':
        'PAS cutoff < ',
    ': n esperado ':
        ': expected n ',
    'Referência':
        'Reference',
    'Amostra fina sobre suporte espesso':
        'Thin sample on a thick backing',
    'Amostra fina livre':
        'Free thin sample',
    'Fora dos regimes padrão (n ≈ 1 ou 1,5)':
        'Outside the standard regimes (n ≈ 1 or 1.5)',
    '<b>Fit padrão:</b> <b>':
        '<b>Standard fit:</b> <b>',
    ' &nbsp; Atraso do sistema (td) = ':
        ' &nbsp; System delay (td) = ',
    '<br>Faixa confiável: ':
        '<br>Reliable range: ',
    ' pontos); x vermelho = ponto excluído':
        ' points); red x = excluded point',
    'Câmara':
        'Chamber',
    'OPC: a amostra fecha a abertura da célula; a luz chega pelo lado de fora e o microfone fica do outro lado.':
        'OPC: the sample closes the cell opening; the light arrives from outside and the microphone is on the other side.',
    'Câmara: a amostra fica dentro da célula, iluminada através de uma janela de vidro.':
        'Chamber: the sample sits inside the cell, illuminated through a glass window.',
    'Folha de Al fina (modo OPC)':
        'Thin Al foil (OPC mode)',
    'Folha de alumínio fina (papel alumínio, ~12 µm) tampando a abertura, bem esticada e vedada nas bordas (graxa ou fita). O laser incide na face de fora; o microfone fica do lado de dentro.':
        'Thin aluminum foil (kitchen foil, ~12 µm) covering the opening, well stretched and sealed at the edges (grease or tape). The laser hits the outer face; the microphone is on the inside.',
    'Al espesso dentro da câmara':
        'Thick Al inside the chamber',
    'Placa de alumínio (1 mm ou mais) no fundo da câmara, com a face lixada (fosca) para o laser. Feche com a janela de vidro e deixe 2–3 mm de ar ou mais sobre a amostra. Sinal fraco: o alumínio reflete ~90 % da luz.':
        'Aluminum plate (1 mm or more) at the bottom of the chamber, with the face toward the laser sanded (matte). Close with the glass window and leave 2–3 mm of air or more above the sample. Weak signal: aluminum reflects ~90 % of the light.',
    'Folha de Al fina dentro da câmara':
        'Thin Al foil inside the chamber',
    'Folha de alumínio (papel alumínio) com o lado fosco para o laser, lisa e colada sobre um apoio isolante (papel, plástico ou fita dupla face) no fundo da câmara, sob a janela de vidro, com 2–3 mm de ar ou mais por cima. Sem rugas nem bolhas: o sinal depende do contato com o apoio. Sinal fraco (reflete ~90 %); o Al pintado de preto dá mais sinal.':
        'Aluminum foil (kitchen foil), matte side toward the laser, flat and glued onto an insulating backing (paper, plastic or double-sided tape) at the bottom of the chamber, under the glass window, with 2–3 mm of air or more above. No wrinkles or bubbles: the signal depends on the contact with the backing. Weak signal (reflects ~90 %); black-painted Al gives more signal.',
    'Al pintado de preto fosco (câmara)':
        'Matte black painted Al (chamber)',
    'Placa de alumínio com a face voltada para o laser pintada de preto fosco (spray), no fundo da câmara, sob a janela de vidro, com 2–3 mm de ar ou mais por cima. A tinta é uma camada isolante sobre o Al: abaixo de ~10–100 Hz (depende da espessura da tinta) parte do calor vai para o Al e o sinal cai; acima disso segue f⁻¹ como a fita preta.':
        'Aluminum plate with the face toward the laser painted matte black (spray), at the bottom of the chamber, under the glass window, with 2–3 mm of air or more above. The paint is an insulating layer on the Al: below ~10–100 Hz (depends on the paint thickness) part of the heat goes into the Al and the signal drops; above that it follows f⁻¹ like the black tape.',
    'Negro de fumo (câmara)':
        'Carbon black (chamber)',
    'Fuligem de vela sobre um pedaço de lâmina de vidro (apoio isolante, não metal), em camada grossa (~0,1 mm, preto fosco e opaco contra a luz), na mesma altura das amostras, no fundo da câmara, com 2–3 mm de ar ou mais por cima. É o padrão clássico da fotoacústica: o mais próximo de f⁻¹ ideal. Frágil: não toque nem sopre.':
        'Candle soot on a piece of glass slide (insulating backing, not metal), in a thick layer (~0.1 mm, matte black and opaque against the light), at the same height as the samples, at the bottom of the chamber, with 2–3 mm of air or more above. The classic photoacoustic standard: the closest to an ideal f⁻¹. Fragile: do not touch or blow on it.',
    'Fita preta fosca (câmara)':
        'Matte black tape (chamber)',
    'Fita isolante preta (lado fosco) colada numa placa rígida, no fundo da câmara, sob a janela, com 2–3 mm de ar ou mais por cima. Rápida de montar e com sinal alto; boa para gerar a calibração ou para conferir a do negro de fumo. Limite a "Faixa" a ~1 kHz.':
        'Black electrical tape (matte side) stuck to a rigid plate, at the bottom of the chamber, under the window, with 2–3 mm of air or more above. Quick to set up and with a high signal; good for generating the calibration or for checking the carbon black one. Limit the "Range" to ~1 kHz.',
    'Personalizada (lei de potência)':
        'Custom (power law)',
    'Use um padrão cujo expoente n você conheça (S ∝ f⁻ⁿ, fase constante). A célula é a escolhida em "Célula" na linha superior.':
        'Use a standard whose exponent n you know (S ∝ f⁻ⁿ, constant phase). The cell is the one chosen in "Cell" on the top row.',
    '<b>Curva esperada:</b> S ∝ f<sup>−':
        '<b>Expected curve:</b> S ∝ f<sup>−',
    '</sup>, fase constante':
        '</sup>, constant phase',
    '<span style="color:#d00000;">⚠ acima de f₁/10 (':
        '<span style="color:#d00000;">⚠ above f₁/10 (',
    ') a folha deixa de ser termicamente fina e f<sup>−1,5</sup> não vale: use folha mais fina ou limite a faixa</span>':
        ') the foil is no longer thermally thin and f<sup>−1.5</sup> does not hold: use a thinner foil or limit the range</span>',
    'folha termicamente fina na faixa ✓':
        'foil thermally thin over the range ✓',
    'tinta isolante sobre Al: f<sup>−1</sup> acima de ~100 Hz (abaixo, o calor chega ao Al e o sinal cai)':
        'insulating paint on Al: f<sup>−1</sup> above ~100 Hz (below, the heat reaches the Al and the signal drops)',
    'termicamente grossa acima de f₁ = α/(πL²) = ':
        'thermally thick above f₁ = α/(πL²) = ',
    'opaca: f<sup>−1</sup> nos dois regimes, não depende de L nem de α':
        'opaque: f<sup>−1</sup> in both regimes, independent of L and α',
    'termicamente fina até f₁ = α/(πL²) = ':
        'thermally thin up to f₁ = α/(πL²) = ',
    ': o sinal vem da folha e do apoio, e continua f<sup>−1</sup> com o apoio termicamente grosso (papel ou plástico de ~0,1 mm ou mais)':
        ': the signal comes from the foil and the backing, and stays f<sup>−1</sup> with a thermally thick backing (paper or plastic of ~0.1 mm or more)',
    'opaca (Rosencwaig–Gersho): não depende da espessura nem da difusividade':
        'opaque (Rosencwaig–Gersho): independent of thickness and diffusivity',
    'expoente n = ':
        'exponent n = ',
    ', esperado ':
        ', expected ',
    ' (diferença ':
        ' (difference ',
    '; fase: ±':
        '; phase: ±',
    '° em torno do modelo':
        '° around the model',
    'a fase varia ±':
        'the phase varies ±',
    '° (descontados fc e td), esperado constante (±':
        '° (fc and td removed), expected constant (±',
    'faixa confiável de só ':
        'reliable range of only ',
    ' década(s), mínimo ':
        ' decade(s), minimum ',
    '; faixa confiável ':
        '; reliable range ',
    ' década(s)':
        ' decade(s)',
    'vazamento na célula, amostra solta ou mal vedada, folga de ar pequena sobre a amostra, sinal fraco (SNR baixo), absorção da janela de vidro, ou uma ressonância dentro da faixa do ajuste (limite com a "Faixa")':
        'leak in the cell, loose or poorly sealed sample, small air gap above the sample, weak signal (low SNR), absorption by the glass window, or a resonance inside the fit range (limit it with "Range")',
    '<b>Fotoacústico:</b> n = ':
        '<b>Photoacoustic:</b> n = ',
    'domina ':
        'dominates ',
    'domina a faixa toda':
        'dominates the whole range',
    'até ':
        'up to ',
    '× o fotoacústico':
        '× the photoacoustic',
    ';"><b>⚠ Fundo plano não fotoacústico detectado</b> (':
        ';"><b>⚠ Flat non-photoacoustic background detected</b> (',
    '). Verifique a montagem antes de seguir; não gere calibração com ele presente.</span>':
        '). Check the setup before going on; do not generate a calibration while it is present.</span>',
    '<span style="color:#2e7d32;">Sem fundo plano.</span>':
        '<span style="color:#2e7d32;">No flat background.</span>',
    'atraso = ':
        'delay = ',
    'ressonância ':
        'resonance ',
    '<b>Sistema:</b> ':
        '<b>System:</b> ',
    ';">⚠ Ajuste ruim: use só como indicação.</span>':
        ';">⚠ Poor fit: use only as an indication.</span>',
    'Fotoacústico: S ∝ f^-n, n = ':
        'Photoacoustic: S ∝ f^-n, n = ',
    ', fase constante.\n':
        ', constant phase.\n',
    'Fundo plano (amplitude e fase constantes): fundo/fotoacústico = ':
        'Flat background (constant amplitude and phase): background/photoacoustic = ',
    '; fase fundo − fotoacústico = ':
        '; phase background − photoacoustic = ',
    'fc = passa-alta do microfone (':
        'fc = microphone high-pass (',
    ' Hz).\nAtraso = atraso puro da cadeia do microfone em relação à do OPT101 (':
        ' Hz).\nDelay = pure delay of the microphone chain relative to the OPT101 chain (',
    ' µs), quase todo do filtro digital do INMP441;\nnão é o tempo de voo do som nem o atraso térmico da amostra. O atraso do driver/laser se cancela em Δφ.\n':
        ' µs), almost all from the INMP441 digital filter;\nit is not the sound time of flight nor the thermal delay of the sample. The driver/laser delay cancels in Δφ.\n',
    'Ressonância: f0 = ':
        'Resonance: f0 = ',
    ', pico em ':
        ', peak at ',
    'Resíduo rms: magnitude ':
        'Residual rms: magnitude ',
    ' %, fase ':
        ' %, phase ',
    '\nCom a calibração aplicada, o esperado é fc, atraso e ressonância quase nulos.':
        '\nWith the calibration applied, fc, delay and resonance are expected to be almost zero.',
    '<b>Canal óptico (sensor + driver/laser):</b> τ efetivo = ':
        '<b>Optical channel (sensor + driver/laser):</b> effective τ = ',
    ' µs pela fase (1 polo) &nbsp; banda (-3 dB) = ':
        ' µs from the phase (1 pole) &nbsp; bandwidth (-3 dB) = ',
    ' kHz &nbsp; subida 10–90 % = ':
        ' kHz &nbsp; rise 10–90 % = ',
    '° &nbsp; resíduo rms = ':
        '° &nbsp; residual rms = ',
    '<br><span style="color:#d00000;">τ não determinado: a fase até ':
        '<br><span style="color:#d00000;">τ not determined: the phase up to ',
    ' Hz não separa o polo do ruído (varra até frequências maiores).</span>':
        ' Hz does not separate the pole from the noise (sweep to higher frequencies).</span>',
    '<br>Verificação: τ pela queda de amplitude = ':
        '<br>Check: τ from the amplitude drop = ',
    ' &nbsp; <span style="color:#d00000;">⚠ fase e amplitude incompatíveis com um polo único: atraso puro (driver/laser) ou potência do laser variando com a frequência. O τ da fase é efetivo e inclui esse atraso.</span>':
        ' &nbsp; <span style="color:#d00000;">⚠ phase and amplitude not consistent with a single pole: pure delay (driver/laser) or laser power changing with frequency. The τ from the phase is effective and includes that delay.</span>',
    '<b>Luz (OPT101):</b> R = ':
        '<b>Light (OPT101):</b> R = ',
    ' em baixa frequência, ':
        ' at low frequency, ',
    ' (variação total ':
        ' (total change ',
    'estável':
        'stable',
    'a normalização desconta essa variação':
        'normalization removes this change',
    'Canal óptico = driver + laser + OPT101. Só o polo do OPT101 não é comum ao microfone; o atraso do\ndriver/laser se cancela em Δφ, e a calibração do microfone absorve o polo do OPT101 enquanto o\nresistor de realimentação for o mesmo. Nada aqui precisa ser calibrado no uso normal.':
        'Optical channel = driver + laser + OPT101. Only the OPT101 pole is not shared with the microphone; the\ndriver/laser delay cancels in Δφ, and the microphone calibration absorbs the OPT101 pole as long as the\nfeedback resistor stays the same. Nothing here needs calibrating in normal use.',
    'banda do canal óptico ≈ ':
        'optical channel bandwidth ≈ ',
    '<br><span style="color:#b35c00;">A varredura passa de metade da banda óptica: perto de ':
        '<br><span style="color:#b35c00;">The sweep goes past half the optical bandwidth: near ',
    ' parte da queda da luz pode ser do sensor. Se trocar o resistor do OPT101, use Calibração do microfone → Avançado.</span>':
        ' part of the light drop may come from the sensor. If you change the OPT101 resistor, use Microphone calibration → Advanced.</span>',
    'τ do sensor: os ganhos das duas varreduras são próximos demais (razão ':
        'Sensor τ: the gains of the two sweeps are too close (ratio ',
    '); use resistores que mudem o ganho pelo menos 1,3×.':
        '); use resistors that change the gain by at least 1.3×.',
    'τ do sensor = ':
        'Sensor τ = ',
    ' µs nesta varredura (':
        ' µs in this sweep (',
    ' µs na de referência; razão de ganho ':
        ' µs in the reference one; gain ratio ',
    ' frequências em comum)':
        ' common frequencies)',
    'Faixa com S ∝ f⁻ⁿ (n esperado da amostra)':
        'Range with S ∝ f⁻ⁿ (expected n of the sample)',
    'Lei de potência  S ∝ f⁻ⁿ':
        'Power law  S ∝ f⁻ⁿ',
    'Duas leis de potência (com quebra)':
        'Two power laws (with break)',
    'Difusão térmica (placa, detecção traseira)':
        'Thermal diffusion (plate, rear detection)',
    'Flexão termoelástica (Perondi–Miranda)':
        'Thermoelastic bending (Perondi–Miranda)',
    'Câmara: amostra opaca (RG, S ∝ f⁻¹)':
        'Chamber: opaque sample (RG, S ∝ f⁻¹)',
    'Câmara: transparente e termicamente grossa (RG, S ∝ f⁻¹·⁵)':
        'Chamber: transparent and thermally thick (RG, S ∝ f⁻¹·⁵)',
    'Ressonância da célula (oscilador amortecido + fundo)':
        'Cell resonance (damped oscillator + background)',
    'Escolha o n esperado da amostra (1: opaca na câmara; 1,5: folha fina em OPC ou transparente). O ajuste\nprocura a maior faixa contínua em que S segue f⁻ⁿ (n livre dentro de ±0,15 do esperado, desvio ≤ 1,5 dB rms\ne fase constante ± 10°) e a mostra sombreada. Fora dela, a forma vem do sistema (vazamento, ressonância)\nou a amostra não é a esperada. Com a calibração aplicada ("Usar"), a faixa mostra onde a calibração vale.':
        'Choose the expected n of the sample (1: opaque in the chamber; 1.5: thin foil in OPC or transparent). The fit\nlooks for the widest continuous range where S follows f⁻ⁿ (n free within ±0.15 of the expected, deviation ≤ 1.5 dB rms\nand constant phase ± 10°) and shows it shaded. Outside it, the shape comes from the system (leak, resonance)\nor the sample is not the expected one. With the calibration applied ("Use"), the range shows where the calibration holds.',
    'S ∝ f⁻ⁿ com fase constante. Ajusta só o expoente n (descritivo, sem modelo físico).':
        'S ∝ f⁻ⁿ with constant phase. Fits only the exponent n (descriptive, no physical model).',
    'Duas retas em log-log, contínuas na frequência de quebra fb: S ∝ f^-n1 abaixo de fb e f^-n2 acima.\nAjusta n1, n2 e fb (só a magnitude). Útil para separar regimes: por exemplo, a flexão termoelástica\nde uma placa grossa (n ≈ 1) e uma contribuição de fundo que domina em frequência alta (n ≈ 0).\nOs expoentes aparecem sobre cada trecho da reta no gráfico.':
        'Two straight lines in log-log, continuous at the break frequency fb: S ∝ f^-n1 below fb and f^-n2 above.\nFits n1, n2 and fb (magnitude only). Useful to separate regimes: for example, the thermoelastic bending\nof a thick plate (n ≈ 1) and a background contribution that dominates at high frequency (n ≈ 0).\nThe exponents are shown over each segment of the line in the plot.',
    'Difusão do calor através de uma placa iluminada numa face, com o gás do microfone na outra\n(célula aberta, OPC): S ∝ f^-0,5 / [σL·sinh(σL)], σL = (1+i)·√(f/f1).\nBaixa frequência (placa termicamente fina): S ∝ f^-1,5, como a folha de alumínio.\nAlta frequência: a amplitude cai como exp(−√(f/f1)) e a fase atrasa √(f/f1) radianos.':
        'Heat diffusion through a plate illuminated on one face, with the microphone gas on the other\n(open cell, OPC): S ∝ f^-0.5 / [σL·sinh(σL)], σL = (1+i)·√(f/f1).\nLow frequency (thermally thin plate): S ∝ f^-1.5, like the aluminum foil.\nHigh frequency: the amplitude drops as exp(−√(f/f1)) and the phase lags √(f/f1) radians.',
    'Flexão termoelástica de uma placa termicamente grossa em célula aberta (OPC):\nS ∝ f⁻¹·[(1 − 1/x) + i/x], x = √(f/f1). Costuma dominar em placas metálicas.\nA fase cai ~90° em torno de f1 e se estabiliza acima dela.\nRef.: L. F. Perondi, L. C. M. Miranda, J. Appl. Phys. 62, 2955 (1987);\nG. Rousset, F. Lepoutre, L. Bertrand, J. Appl. Phys. 54, 2383 (1983).':
        'Thermoelastic bending of a thermally thick plate in an open cell (OPC):\nS ∝ f⁻¹·[(1 − 1/x) + i/x], x = √(f/f1). Usually dominates in metal plates.\nThe phase drops ~90° around f1 and levels off above it.\nRef.: L. F. Perondi, L. C. M. Miranda, J. Appl. Phys. 62, 2955 (1987);\nG. Rousset, F. Lepoutre, L. Bertrand, J. Appl. Phys. 54, 2383 (1983).',
    'Célula fechada com a amostra dentro (Rosencwaig–Gersho). Amostra opaca: S ∝ f⁻¹ com fase constante,\nseja ela termicamente fina ou grossa. Sem parâmetro de forma: o ajuste mede só o quanto os dados\nse afastam do modelo (resíduos). Use com a calibração aplicada.\nRef.: A. Rosencwaig, A. Gersho, J. Appl. Phys. 47, 64 (1976).':
        'Closed cell with the sample inside (Rosencwaig–Gersho). Opaque sample: S ∝ f⁻¹ with constant phase,\nwhether thermally thin or thick. No shape parameter: the fit only measures how far the data\ndeviate from the model (residuals). Use with the calibration applied.\nRef.: A. Rosencwaig, A. Gersho, J. Appl. Phys. 47, 64 (1976).',
    'Célula fechada com a amostra dentro (Rosencwaig–Gersho). Amostra transparente (absorção fraca) e\ntermicamente grossa: S ∝ f⁻¹·⁵, fase constante (−90° em relação à opaca). Se a amostra for\nsemitransparente, o expoente fica entre 1 e 1,5. Sem parâmetro de forma: veja os resíduos.':
        'Closed cell with the sample inside (Rosencwaig–Gersho). Transparent (weakly absorbing) and\nthermally thick sample: S ∝ f⁻¹·⁵, constant phase (−90° relative to the opaque one). If the sample is\nsemitransparent, the exponent lies between 1 and 1.5. No shape parameter: look at the residuals.',
    'Ressonância acústica da célula: z(f) = A·e^{i(φ0 − 2πfτ)}·[f0²/(f0² − f² + i·f·f0/Q) + b·e^{iβ}].\nAjusta f0, Q, a largura (f0/Q) e o ganho do pico sobre o fundo. Sem "Faixa", o pico é achado sozinho;\nou use "Marcar pico" e clique dos dois lados dele no gráfico da esquerda.\nMeça com "Usar" desmarcado: a calibração do microfone remove a ressonância da célula.':
        'Acoustic resonance of the cell: z(f) = A·e^{i(φ0 − 2πfτ)}·[f0²/(f0² − f² + i·f·f0/Q) + b·e^{iβ}].\nFits f0, Q, the width (f0/Q) and the peak gain over the background. Without "Range", the peak is found automatically;\nor use "Mark peak" and click on both sides of it in the left plot.\nMeasure with "Use" unchecked: the microphone calibration removes the cell resonance.',
    '   espera: ':
        '   settling: ',
    'Constante de tempo de cada polo do passa-baixas aplicado depois da demodulação (2 polos em cascata).\nτ maior = menos ruído e leitura mais estável, porém resposta mais lenta.\nAs setas andam na sequência 1–3–10: 1 ms, 3 ms, 10 ms … 30 s, 100 s. Também aceita um valor digitado\n(ex.: 0,5 s ou 200 ms).\nUse τ de pelo menos ~3 períodos da modulação (τ ≥ 3/f) para rejeitar o resíduo em 2f.\nAo mudar a frequência, volta ao automático: ~3 períodos, arredondado para 0,3 s, 1 s ou 3 s.':
        'Time constant of each pole of the low-pass applied after demodulation (2 poles in cascade).\nLarger τ = less noise and steadier reading, but slower response.\nThe arrows step in the 1–3–10 sequence: 1 ms, 3 ms, 10 ms … 30 s, 100 s. A typed value is also accepted\n(e.g. 0.5 s or 200 ms).\nUse τ of at least ~3 modulation periods (τ ≥ 3/f) to reject the 2f residue.\nWhen the frequency changes, it returns to automatic: ~3 periods, rounded to 0.3 s, 1 s or 3 s.',
    'Passa-altas de 1 polo antes da demodulação: estima e remove o nível DC do sinal\n(luz ambiente, offset do sensor), deixando só a parte modulada.\nPrecisa ficar bem abaixo da frequência de modulação: corte alto atenua e adianta a fase do sinal.\nNo OPT101 o DC estimado também é o usado em R/DC e na coluna DC_Offset das varreduras.\nAo mudar a frequência, volta ao automático: 2 % da frequência, entre 0,01 e 0,05 Hz.':
        '1-pole high-pass before demodulation: estimates and removes the DC level of the signal\n(ambient light, sensor offset), leaving only the modulated part.\nIt must stay well below the modulation frequency: a high cutoff attenuates and advances the signal phase.\nOn the OPT101 the estimated DC is also the one used in R/DC and in the DC_Offset column of the sweeps.\nWhen the frequency changes, it returns to automatic: 2 % of the frequency, between 0.01 and 0.05 Hz.',
    'Calculados a partir do τ (2 polos em cascata, 12 dB/oitava):\n−3 dB: frequência de corte do filtro, 0,644/(2πτ).\nENBW: banda equivalente de ruído, 1/(8τ). O ruído na saída cresce com √ENBW.\nespera: 9τ, tempo para a saída chegar a ~0,1 % do valor final após um degrau\n(~95 % em 4,7τ e ~99 % em 6,6τ). É o que as varreduras esperam em cada ponto.':
        'Computed from τ (2 poles in cascade, 12 dB/octave):\n−3 dB: filter cutoff frequency, 0.644/(2πτ).\nENBW: equivalent noise bandwidth, 1/(8τ). The output noise grows with √ENBW.\nsettling: 9τ, time for the output to reach ~0.1 % of the final value after a step\n(~95 % at 4.7τ and ~99 % at 6.6τ). This is what the sweeps wait at each point.',
    'poucas amostras para o teste (mínimo 1024)':
        'too few samples for the test (minimum 1024)',
    '<b style="color:#d00000;">O laser estava modulando durante a medida.</b> O sinal entra como "ruído" e o resultado não vale; repita com PWM 0 % ou luz constante.':
        '<b style="color:#d00000;">The laser was modulating during the measurement.</b> The signal counts as "noise" and the result is not valid; repeat with PWM 0 % or constant light.',
    '<b style="color:#d00000;">Sem dither:</b> σ = ':
        '<b style="color:#d00000;">No dither:</b> σ = ',
    ' LSB, quase todas as amostras caem no mesmo código (':
        ' LSB, almost all samples fall on the same code (',
    ' códigos distintos). O ruído das médias até cai, mas a média converge para o código errado (viés de até ~½ LSB): não há resolução nova. A sobreamostragem precisa de ruído de ~0,5 LSB ou mais (ganho maior no OPT101 ajuda).':
        ' distinct codes). The noise of the averages still drops, but the average converges to the wrong code (bias of up to ~½ LSB): there is no new resolution. Oversampling needs noise of ~0.5 LSB or more (a higher OPT101 gain helps).',
    '<b style="color:#e07000;">Dither marginal:</b> σ = ':
        '<b style="color:#e07000;">Marginal dither:</b> σ = ',
    ' LSB. O ganho pode ficar abaixo do ideal; ruído um pouco maior (ou ganho maior no OPT101) ajudaria.':
        ' LSB. The gain may fall short of ideal; a bit more noise (or a higher OPT101 gain) would help.',
    'Dither suficiente: σ = ':
        'Enough dither: σ = ',
    ' LSB por amostra (':
        ' LSB per sample (',
    ' códigos distintos).':
        ' distinct codes).',
    'O ruído cai como 1/√N até <b>N = ':
        'The noise falls as 1/√N up to <b>N = ',
    '): ganho de ':
        '): gain of ',
    ' bits efetivos.':
        ' effective bits.',
    'Acima disso a curva se afasta do ideal: ruído 1/f, interferência ou deriva dominam e aumentar o OSR quase não melhora a resolução (o lock-in continua filtrando pela banda do τ).':
        'Above that the curve departs from ideal: 1/f noise, interference or drift dominate and raising the OSR barely improves the resolution (the lock-in keeps filtering by the τ bandwidth).',
    'Conexão com o STM32 perdida ao escrever: ':
        'Connection to the STM32 lost while writing: ',
    'Conexão com o STM32 perdida ao ler: ':
        'Connection to the STM32 lost while reading: ',
    '] Perda USB no OPT101: ':
        '] USB loss on the OPT101: ',
    ' vezes':
        ' times',
    'Conexão com o Arduino perdida ao escrever: ':
        'Connection to the board lost while writing: ',
    'Processo de leitura da serial terminou; voltando à leitura em thread.':
        'Serial reader process ended; switching back to reading in a thread.',
    'Conectando à porta ':
        'Connecting to port ',
    'Conectado! Parâmetros enviados: F=':
        'Connected! Parameters sent: F=',
    'Erro ao abrir porta serial (':
        'Error opening serial port (',
    'Leitura da serial em processo separado indisponível (':
        'Serial reading in a separate process unavailable (',
    '); usando thread.':
        '); using a thread.',
    'Conexão com o Arduino perdida ao ler: ':
        'Connection to the board lost while reading: ',
    'Tempo antes do instante atual':
        'Time before the current instant',
    'Clique para alternar: cima = Lock-In, baixo = Valor Médio':
        'Click to toggle: up = Lock-In, down = Average',
    'Erro na thread de processamento: ':
        'Error in the processing thread: ',
    'Resultados':
        'Results',
    '</b> <span style="color:#808080;">(arraste para mover)</span>':
        '</b> <span style="color:#808080;">(drag to move)</span>',
    'Recolhe ou mostra os resultados.':
        'Collapses or shows the results.',
    'amostra\n(fecha)':
        'sample\n(closes)',
    'OPC: a amostra fecha a célula':
        'OPC: the sample closes the cell',
    'janela\nde vidro':
        'glass\nwindow',
    'amostra\n(dentro)':
        'sample\n(inside)',
    'Câmara: amostra dentro, janela de vidro':
        'Chamber: sample inside, glass window',
    'Excitação:':
        'Excitation:',
    'Amostra:':
        'Sample:',
    'nome da amostra':
        'sample name',
    'Todos os arquivos salvos na pasta Medidas começam com este nome.\nCaracteres inválidos em nomes de arquivo viram "_". Vazio = sem prefixo.':
        'All files saved in the Medidas folder start with this name.\nCharacters not allowed in file names become "_". Empty = no prefix.',
    'Calibração:':
        'Calibration:',
    'Usar':
        'Use',
    'Corrige a varredura em frequência de fotoacústica pela calibração escolhida:\nS é dividido pela sensibilidade relativa e Δφ é descontado da fase do sistema.\nDesmarque para gerar uma calibração nova (ela usa os dados brutos).':
        'Corrects the photoacoustic frequency sweep with the chosen calibration:\nS is divided by the relative sensitivity and Δφ has the system phase removed.\nUncheck to generate a new calibration (it uses the raw data).',
    'Célula:':
        'Cell:',
    'Configuração da célula nesta medida:\n':
        'Cell configuration for this measurement:\n',
    '\nA calibração do microfone só vale na configuração em que foi feita (o volume de gás e a\nacústica mudam); a interface avisa se a calibração escolhida for de outra. Vai para os CSV.':
        '\nThe microphone calibration only holds in the configuration it was made in (the gas volume and the\nacoustics change); the interface warns if the chosen calibration is from another one. Goes into the CSV files.',
    'Simular amostragem':
        'Simulate sampling',
    'Gera um sinal simulado (com ruído) quando não há STM32 conectado.':
        'Generates a simulated (noisy) signal when no STM32 is connected.',
    'Finalizar experimento':
        'Finish experiment',
    'Compacta num ZIP (pasta Medidas, nome = amostra + data) todos os arquivos salvos\ndesde que a interface abriu (ou desde o último "Finalizar experimento"),\njunto com a calibração do microfone em uso.':
        'Packs into a ZIP (Medidas folder, name = sample + date) all files saved\nsince the interface opened (or since the last "Finish experiment"),\ntogether with the microphone calibration in use.',
    'Inicializando...':
        'Initializing...',
    'Janela (s):':
        'Window (s):',
    'Filtro 60 Hz':
        '60 Hz filter',
    'Rejeita 60 Hz e múltiplos (até 1,5 kHz) no sinal bruto e no lock-in.\nNotches que caem sobre a frequência de modulação são omitidos.':
        'Rejects 60 Hz and its multiples (up to 1.5 kHz) in the raw signal and in the lock-in.\nNotches that fall on the modulation frequency are skipped.',
    'Disponível apenas no lock-in em Python.':
        'Only available in the Python lock-in.',
    'Sobreamostragem:':
        'Oversampling:',
    'O STM32 envia todas as amostras do ADC (12 bits, 200 kS/s). A interface tira a média de\nOSR amostras seguidas: o ruído branco cai com √OSR (+½ bit a cada dobra) e a taxa\ncai para 200/OSR kS/s. 16x reproduz a versão 1.0.0 (12,5 kS/s).\nUse "Teste de resolução" para ver até onde o ganho é real no seu sinal.\nBloqueado durante varreduras.':
        'The STM32 sends every ADC sample (12 bits, 200 kS/s). The interface averages\nOSR consecutive samples: white noise falls with √OSR (+½ bit per doubling) and the rate\nfalls to 200/OSR kS/s. 16x reproduces version 1.0.0 (12.5 kS/s).\nUse "Resolution test" to see how far the gain is real on your signal.\nLocked during sweeps.',
    'Teste de resolução':
        'Resolution test',
    'Mede, com sinal estável (laser desligado ou luz constante), quanto a sobreamostragem\nreduz o ruído de fato: ruído × OSR comparado com o ideal 1/√OSR, bits efetivos e\nhistograma dos códigos crus do ADC.':
        'Measures, with a steady signal (laser off or constant light), how much oversampling\nactually reduces the noise: noise × OSR compared with the ideal 1/√OSR, effective bits and\nhistogram of the raw ADC codes.',
    'Sinal bruto do ADC (PA0, <span style="color:#000;">preto</span>) e referência do laser (<span style="color:#009600;">verde tracejado</span>, 0/1)':
        'Raw ADC signal (PA0, <span style="color:#000;">black</span>) and laser reference (<span style="color:#009600;">green dashed</span>, 0/1)',
    'Tempo (s)':
        'Time (s)',
    'Limiar de Saturação':
        'Saturation threshold',
    'Visualização reduzida, f>50 Hz':
        'Reduced view, f>50 Hz',
    'Magnitude (u.a.)':
        'Magnitude (a.u.)',
    'Fase (Graus)':
        'Phase (degrees)',
    'Valor Médio':
        'Average',
    'Magnitude e fase do lock-in ao longo do tempo.':
        'Lock-in magnitude and phase over time.',
    'Forma de onda média do ADC sobre vários pulsos (permite o ajuste exponencial).':
        'Average ADC waveform over several pulses (allows the exponential fit).',
    'Pausa:':
        'Pause:',
    'Salvar':
        'Save',
    'CSV e PNG serão salvos na pasta Medidas':
        'CSV and PNG will be saved in the Medidas folder',
    'Espectro do sinal bruto do ADC (coluna da direita).':
        'Raw ADC signal spectrum (right column).',
    'Varreduras ▸':
        'Sweeps ▸',
    'Mostra ou esconde as varreduras em frequência e PWM do OPT101.':
        'Shows or hides the OPT101 frequency and PWM sweeps.',
    'Para ajustar exponenciais, pause o gráfico:':
        'To fit exponentials, pause the plot:',
    '⏸ Pausar e ajustar':
        '⏸ Pause and fit',
    'Análise da curva':
        'Curve analysis',
    'Modelo:':
        'Model:',
    '1 exponencial':
        '1 exponential',
    '2 exponenciais':
        '2 exponentials',
    'Plota o modelo com os parâmetros atuais (de t=0 até o fim do pulso)':
        'Plots the model with the current parameters (from t=0 to the end of the pulse)',
    'Otimizar':
        'Optimize',
    'Ajusta por mínimos quadrados usando os valores atuais como ponto de partida':
        'Least-squares fit using the current values as the starting point',
    'Clique para alternar: cima = Fit do On, baixo = Fit do Off':
        'Click to toggle: up = On fit, down = Off fit',
    'Fit do On':
        'On fit',
    'Fit do Off':
        'Off fit',
    'Requer o Modo Lock-In.':
        'Requires Lock-In mode.',
    'Varredura em frequência (OPT101)':
        'Frequency sweep (OPT101)',
    'Início:':
        'Start:',
    'Fim:':
        'End:',
    'Varredura em PWM (OPT101)':
        'PWM sweep (OPT101)',
    'Ajusta o maior pico perto da referência com a forma exata do pico\nde uma senoide na FFT com janela Hann: frequência e amplitude\ncorrigidas, mesmo quando o tom cai entre dois bins.':
        'Fits the largest peak near the reference with the exact peak shape\nof a sine wave in a Hann-windowed FFT: corrected frequency and amplitude,\neven when the tone falls between two bins.',
    'Espectro completo':
        'Full spectrum',
    'Desligado: região em torno da frequência de referência, com FFT longa\n(':
        'Off: region around the reference frequency, with a long FFT\n(',
    ' s, resolução fina).\nLigado: 0 a FS/2 (metade da taxa depois da sobreamostragem),\nFFT de ':
        ' s, fine resolution).\nOn: 0 to FS/2 (half the rate after oversampling),\nFFT of ',
    ' pontos a 12,5 kS/s (cresce com a taxa).':
        ' points at 12.5 kS/s (grows with the rate).',
    'OPT101 - espectro do ADC (FFT)':
        'OPT101 - ADC spectrum (FFT)',
    'Frequência (Hz)':
        'Frequency (Hz)',
    'Pulsos:':
        'Pulses:',
    'Número de pulsos somados na média.':
        'Number of pulses summed in the average.',
    'Mostra mais tempo antes do início do pulso (+10 ms de pré-trigger).':
        'Shows more time before the pulse start (+10 ms of pre-trigger).',
    'Mostra menos tempo antes do início do pulso (−10 ms de pré-trigger).':
        'Shows less time before the pulse start (−10 ms of pre-trigger).',
    'Pré: -0.000 s':
        'Pre: -0.000 s',
    'Pré-trigger: tempo exibido antes da borda de subida do laser.':
        'Pre-trigger: time shown before the laser rising edge.',
    'Inicializando áudio...':
        'Initializing audio...',
    'Exibição':
        'Display',
    'Mostra ou esconde as varreduras em frequência e PWM do INMP441.':
        'Shows or hides the INMP441 frequency and PWM sweeps.',
    'Gráficos:':
        'Plots:',
    'Ruído/SNR':
        'Noise/SNR',
    'Média e desvio-padrão da saída do lock-in numa janela móvel.\nUse uma janela bem maior que τ (≥ 10τ) para uma estimativa confiável.':
        'Mean and standard deviation of the lock-in output over a moving window.\nUse a window much longer than τ (≥ 10τ) for a reliable estimate.',
    'Exibição do lock-in: R e Fase (esquerda) ou X e Y (direita).\nAo passar para X/Y a auto-fase é aplicada.':
        'Lock-in display: R and Phase (left) or X and Y (right).\nSwitching to X/Y applies auto-phase.',
    'Auto-fase':
        'Auto-phase',
    'Ajusta o offset de fase para que o sinal fique todo em X (θ ≈ 0),\nusando a média do último ':
        'Adjusts the phase offset so the signal lies entirely in X (θ ≈ 0),\nusing the average of the last ',
    'Rejeita 60 Hz e múltiplos (até 1,5 kHz) no sinal do lock-in.\nNotches que caem sobre a frequência de modulação são omitidos.':
        'Rejects 60 Hz and its multiples (up to 1.5 kHz) in the lock-in signal.\nNotches that fall on the modulation frequency are skipped.',
    'Tempo exibido nos gráficos do lock-in e do ruído/SNR (até ':
        'Time shown in the lock-in and noise/SNR plots (up to ',
    ' s).\nA estatística de ruído/SNR usa esta mesma janela (até ':
        ' s).\nThe noise/SNR statistics use this same window (up to ',
    'Varredura em frequência (INMP441)':
        'Frequency sweep (INMP441)',
    'Varredura em PWM (INMP441)':
        'PWM sweep (INMP441)',
    'Ruído/SNR: aguardando dados':
        'Noise/SNR: waiting for data',
    'INMP441 - Lock-In (Magnitude e Fase)':
        'INMP441 - Lock-In (Magnitude and Phase)',
    'Magnitude (escala completa 24 bits)':
        'Magnitude (24-bit full scale)',
    'Tempo relativo (s)':
        'Relative time (s)',
    'Alerta SNR < (dB):':
        'SNR alert < (dB):',
    'A barra de status fica vermelha com "SINAL BAIXO" quando o SNR da\njanela de ruído cai abaixo deste valor (linha tracejada vermelha).\n10 dB ≈ sinal 3x maior que o desvio-padrão do ruído (limite prático de detecção).':
        'The status bar turns red with "LOW SIGNAL" when the SNR of the\nnoise window drops below this value (dashed red line).\n10 dB ≈ signal 3x larger than the noise standard deviation (practical detection limit).',
    ' s, resolução fina).\nLigado: 0 a ':
        ' s, fine resolution).\nOn: 0 to ',
    ' kHz, FFT de ':
        ' kHz, FFT of ',
    ' pontos.':
        ' points.',
    'INMP441 - espectro (FFT)':
        'INMP441 - spectrum (FFT)',
    'Média no tempo (τ atual)':
        'Time average (current τ)',
    'Integração longa (τ da varredura)':
        'Long integration (sweep τ)',
    'Média no tempo: usa os filtros dos dois lock-ins (na varredura em frequência, os cortes automáticos\nde cada frequência); espera 9τ do mais lento e faz a média por 4τ.\nIntegração longa: durante a varredura os dois passa-baixas passam a ter o τ escolhido (restaurados no fim);\nespera 9τ e faz a média por 1τ. Menos ruído por ponto, varredura mais lenta.':
        'Time average: uses the filters of both lock-ins (in the frequency sweep, the automatic cutoffs\nfor each frequency); waits 9τ of the slower one and averages for 4τ.\nLong integration: during the sweep both low-pass filters take the chosen τ (restored at the end);\nwaits 9τ and averages for 1τ. Less noise per point, slower sweep.',
    'Medida:':
        'Measurement:',
    'Varredura casada em PWM':
        'Matched PWM sweep',
    'Logarítmico':
        'Logarithmic',
    'N pontos:':
        'N points:',
    'Varredura em frequência':
        'Frequency sweep',
    'Espaçamento:':
        'Spacing:',
    'Varredura em frequência (normalizada pelo OPT101)':
        'Frequency sweep (normalized by the OPT101)',
    'Refinar ressonância':
        'Refine resonance',
    'Ajusta a ressonância da célula (oscilador amortecido + fundo, acima de 250 Hz) na varredura atual\ne mede mais pontos, igualmente espaçados, dentro do pico, f0 ± f0/(2Q). Os pontos novos entram na\nmesma varredura (em ordem de frequência) e o CSV é gravado de novo com todos. Usa a Medida e o τ\ndeste quadro. Serve também para uma varredura aberta do disco.':
        'Fits the cell resonance (damped oscillator + background, above 250 Hz) on the current sweep\nand measures more points, evenly spaced, inside the peak, f0 ± f0/(2Q). The new points join the\nsame sweep (in frequency order) and the CSV is written again with all of them. Uses the Measurement and the τ\nof this panel. Also works for a sweep opened from disk.',
    'Pontos novos:':
        'New points:',
    'Varredura ▸':
        'Sweep ▸',
    'Varredura em frequência (calibrar e medir), Refinar ressonância e, recolhida,\na varredura casada em PWM (linearidade com a potência do laser).':
        'Frequency sweep (calibrate and measure), Refine resonance and, collapsed,\nthe matched PWM sweep (linearity with the laser power).',
    'Calibração ▸':
        'Calibration ▸',
    'Calibração do microfone: referência, esquema da montagem, Gerar curva de calibração e\nVerificar com outra referência.':
        'Microphone calibration: reference, setup diagram, Generate calibration curve and\nVerify with another reference.',
    'Comparar com…':
        'Compare with…',
    'Remover comparação':
        'Remove comparison',
    'Comparar com varredura salva':
        'Compare with a saved sweep',
    'Comparar':
        'Compare',
    'A comparação precisa de uma varredura em frequência.':
        'The comparison needs a frequency sweep.',
    'Comparando com ':
        'Comparing with ',
    ' (cinza).':
        ' (grey).',
    'Abre uma varredura em frequência já salva como curva de comparação (cinza). Ela fica no gráfico\nenquanto você mede ou abre outra. Segue "Normalizar pelo OPT101" e "Usar" (calibração) da tela;\nnão leva a correção do τ do sensor nem entra nos ajustes.':
        'Opens a saved frequency sweep as a comparison curve (grey). It stays on the plot while you\nmeasure or open another one. It follows the screen\'s "Normalize by OPT101" and "Use" (calibration);\nit has no sensor-τ correction and does not enter the fits.',
    'Comparação aberta: ':
        'Comparison open: ',
    ' (curvas cinza, aparecem nos dois gráficos).\nClique para remover.':
        ' (grey curves, shown in both plots).\nClick to remove.',
    ', ao vivo)':
        ', live)',
    ' (n fixo)':
        ' (fixed n)',
    ' (ao vivo)':
        ' (live)',
    'Abrir varredura…':
        'Open sweep…',
    'Carrega uma varredura de fotoacústica já salva (CSV da pasta Medidas) para analisar:\ncalibração, ajuste com modelos, exclusão de pontos, Fitar padrão e Salvar de novo.':
        'Loads a saved photoacoustic sweep (CSV from the Medidas folder) for analysis:\ncalibration, model fitting, point exclusion, standard Fit and Save again.',
    'Casada em PWM ▸':
        'Matched PWM ▸',
    'Casada em PWM ':
        'Matched PWM ',
    'Arranjo dos gráficos':
        'Plot arrangement',
    'Lado a lado':
        'Side by side',
    'Empilhado':
        'Stacked',
    'Sobrepostos (fase no eixo da direita)':
        'Overlaid (phase on the right axis)',
    'Clique num ponto para tirá-lo do ajuste.':
        'Click a point to remove it from the fit.',
    'Clique num ponto do gráfico da esquerda para tirá-lo do ajuste; clique de novo para incluí-lo.':
        'Click a point in the left plot to remove it from the fit; click again to include it.',
    'Incluir todos':
        'Include all',
    'Volta a usar no ajuste todos os pontos excluídos com clique.':
        'Uses again in the fit all points excluded by clicking.',
    'Salvar de novo':
        'Save again',
    'Grava CSV e PNG novos (sufixo _editado) com o ajuste, os pontos excluídos e a\ncalibração atuais. O arquivo salvo no fim da varredura não é alterado.':
        'Writes new CSV and PNG files (suffix _editado) with the current fit, excluded points and\ncalibration. The file saved at the end of the sweep is not changed.',
    'Diagnóstico':
        'Diagnostics',
    'Varredura em frequência: separa o sinal fotoacústico (S ∝ f^-n, fase constante) de um fundo plano\n(luz chegando ao microfone, chiado do driver, acoplamento elétrico), ajustando amplitude e fase juntas,\ncom o passa-alta do microfone, o atraso do sistema e a ressonância da célula. Desenha as componentes\n(vermelho: fotoacústico; roxo: fundo; preto: soma) e diz o que encontrou. Leva alguns segundos.':
        'Frequency sweep: separates the photoacoustic signal (S ∝ f^-n, constant phase) from a flat background\n(light reaching the microphone, driver whine, electrical coupling), fitting amplitude and phase together,\nwith the microphone high-pass, the system delay and the cell resonance. Draws the components\n(red: photoacoustic; purple: background; black: sum) and reports what it found. Takes a few seconds.',
    'Normalizar pelo OPT101':
        'Normalize by the OPT101',
    'Varredura em frequência. Marcado: S = R_INMP441 / R_OPT101 e Δφ = φ_INMP441 − φ_OPT101 (desconta a\nvariação da potência e da fase da luz com a frequência). Desmarcado: só o INMP441 (R e fase brutos).\nFitar padrão, gerar calibração e aplicar a calibração pedem a normalização. Os CSV guardam sempre os dois sensores.':
        'Frequency sweep. Checked: S = R_INMP441 / R_OPT101 and Δφ = φ_INMP441 − φ_OPT101 (removes the\nchange of light power and phase with frequency). Unchecked: INMP441 only (raw R and phase).\nStandard fit, generating and applying the calibration require normalization. The CSV files always keep both sensors.',
    'Mostrar sinais de cada sensor':
        "Show each sensor's signals",
    'Mostra abaixo, além da curva principal, a amplitude R e a fase de cada sensor\n(INMP441 e OPT101) em função da variável da varredura.':
        'Shows below the main curve the amplitude R and the phase of each sensor\n(INMP441 and OPT101) as a function of the sweep variable.',
    'Amplitude de cada sensor (R ÷ mediana da varredura)':
        'Amplitude of each sensor (R ÷ sweep median)',
    'R relativo':
        'Relative R',
    'Fase de cada sensor (desenrolada)':
        'Phase of each sensor (unwrapped)',
    'fase (graus)':
        'phase (degrees)',
    'Sem dados: escolha uma medida no painel à esquerda e clique em ▶ Varredura.':
        'No data: choose a measurement in the left panel and click ▶ Sweep.',
    'Calibração do microfone ▸':
        'Microphone calibration ▸',
    'Mostra ou esconde a calibração do microfone.\nEscolha a referência (padrão de calibração): ela define a curva teórica esperada e a célula (OPC ou câmara).\nCom o painel fechado, "Fitar padrão" não é aplicado.':
        'Shows or hides the microphone calibration.\nChoose the reference (calibration standard): it sets the expected theoretical curve and the cell (OPC or chamber).\nWith the panel closed, "Standard fit" is not applied.',
    'Calibração do microfone (com uma referência de comportamento conhecido)':
        'Microphone calibration (with a reference of known behavior)',
    '<b>Referência:</b>':
        '<b>Reference:</b>',
    'Padrão usado na calibração. Cada um tem a sua curva teórica (S ∝ f⁻ⁿ, fase constante)\ne vale numa configuração da célula (escolhida automaticamente em "Célula", no topo).':
        'Standard used in the calibration. Each one has its theoretical curve (S ∝ f⁻ⁿ, constant phase)\nand holds in one cell configuration (chosen automatically in "Cell", at the top).',
    'Espessura da referência (micrômetro). No modo OPC define f₁ = α/(πL²), o limite da\nfolha termicamente fina; dentro da câmara é só informativa (opaca: f⁻¹ nos dois regimes).':
        'Reference thickness (micrometer). In OPC mode it sets f₁ = α/(πL²), the limit of the\nthermally thin foil; inside the chamber it is informative only (opaque: f⁻¹ in both regimes).',
    'Difusividade térmica da referência. Alumínio puro ≈ 0,97 cm²/s; ligas de folha\n(1235, 8079) ≈ 0,9; liga 6061 ≈ 0,65 cm²/s.':
        'Thermal diffusivity of the reference. Pure aluminum ≈ 0.97 cm²/s; foil alloys\n(1235, 8079) ≈ 0.9; 6061 alloy ≈ 0.65 cm²/s.',
    'Expoente esperado da referência personalizada: S ∝ f⁻ⁿ com fase constante.':
        'Expected exponent of the custom reference: S ∝ f⁻ⁿ with constant phase.',
    'Monte a referência como no esquema, rode a <b>Varredura</b> e clique em <b>Gerar curva de calibração</b>. Para conferir: monte outra referência, escolha-a acima, meça com <b>Usar</b> marcado e clique em <b>Verificar</b>.':
        'Set up the reference as in the diagram, run the <b>Sweep</b> and click <b>Generate calibration curve</b>. To check it: set up another reference, choose it above, measure with <b>Use</b> checked and click <b>Verify</b>.',
    'Avançado ▸':
        'Advanced ▸',
    'Correção do polo do OPT101: só é necessária se você trocar o resistor de\nrealimentação do OPT101 entre a calibração e a medida.':
        'OPT101 pole correction: only needed if you change the OPT101 feedback\nresistor between the calibration and the measurement.',
    'Polo do OPT101, que depende do resistor de realimentação. É descontado do OPT101 antes de S e Δφ:\nfase + atan(2π·f·τ) e amplitude × √(1 + (2π·f·τ)²).\nNão precisa ser calibrado no uso normal: com o mesmo resistor na calibração e na medida, a calibração\ndo microfone já absorve esse polo. Preencha só se trocar o resistor (0 = sem correção), e então\ngere a calibração de novo com o mesmo valor.\nMedir…: compara a varredura em frequência atual com outra já salva (mesma luz, outro resistor) e preenche τ.\nO atraso do driver/laser não entra aqui: é comum ao microfone e se cancela em Δφ.':
        'OPT101 pole, which depends on the feedback resistor. It is removed from the OPT101 before S and Δφ:\nphase + atan(2π·f·τ) and amplitude × √(1 + (2π·f·τ)²).\nNo calibration needed in normal use: with the same resistor in the calibration and the measurement, the\nmicrophone calibration already absorbs this pole. Fill it in only if you change the resistor (0 = no correction), and then\ngenerate the calibration again with the same value.\nMeasure…: compares the current frequency sweep with another saved one (same light, another resistor) and fills in τ.\nThe driver/laser delay does not belong here: it is shared with the microphone and cancels in Δφ.',
    'τ do sensor OPT101:':
        'OPT101 sensor τ:',
    '0 (sem correção)':
        '0 (no correction)',
    'Medir…':
        'Measure…',
    'Só se trocar o resistor do OPT101 entre a calibração e a medida; com o mesmo resistor, deixe 0.':
        'Only if you change the OPT101 resistor between the calibration and the measurement; with the same resistor, leave 0.',
    'Gerar curva de calibração':
        'Generate calibration curve',
    'Disponível depois de uma varredura em frequência da referência, com "Usar" (linha superior) desmarcado.\n\nEm teoria a referência dá S ∝ f⁻ⁿ (n da referência escolhida); então M(f) = S(f)·fⁿ é a resposta relativa\ndo sistema microfone + célula, normalizada pela faixa plana. A fase do sistema é Δφ(f) − φ0, com φ0 a fase\nmédia na faixa plana. Entram todos os pontos com SNR suficiente (inclusive a ressonância).\nO arquivo registra a referência, a célula e se o comportamento foi verificado.\nSalva CSV e PNG na pasta Medidas (prefixo CAL_). Nada é guardado sem este clique: guarde só as\ncalibrações que valerem a pena (curva limpa, repetível).':
        'Available after a frequency sweep of the reference, with "Use" (top row) unchecked.\n\nIn theory the reference gives S ∝ f⁻ⁿ (n of the chosen reference); so M(f) = S(f)·fⁿ is the relative response\nof the microphone + cell system, normalized by the flat range. The system phase is Δφ(f) − φ0, with φ0 the mean\nphase over the flat range. All points with enough SNR are included (resonance too).\nThe file records the reference, the cell and whether the behavior was verified.\nSaves CSV and PNG in the Medidas folder (prefix CAL_). Nothing is stored without this click: keep only the\ncalibrations worth keeping (clean, repeatable curve).',
    'Faixa plana ±':
        'Flat range ±',
    'Tolerância para a faixa em que a sensibilidade do microfone é constante (±1 dB ≈ ±12 %). A calibração procura o maior trecho de frequências dentro dela.':
        'Tolerance for the range where the microphone sensitivity is constant (±1 dB ≈ ±12 %). The calibration looks for the widest stretch of frequencies within it.',
    'Verificar com esta medida':
        'Verify with this measurement',
    'Com a calibração em uso ("Usar"), meça uma SEGUNDA referência (escolha-a em Referência: ex. calibrou com o\nnegro de fumo, confira com a fita preta). Corrigida, ela deve seguir f⁻ⁿ com fase constante numa faixa\nde pelo menos uma década (|n − n esperado| ≤ ':
        'With the calibration in use ("Use"), measure a SECOND reference (choose it in Reference: e.g. calibrated with\ncarbon black, check with the black tape). Once corrected, it should follow f⁻ⁿ with constant phase over a range\nof at least one decade (|n − expected n| ≤ ',
    '° rms).\nSe seguir, a calibração passa a "verificada" e a faixa fica registrada no arquivo dela.':
        '° rms).\nIf it does, the calibration becomes "verified" and the range is recorded in its file.',
    'Ajuste ▸':
        'Fit ▸',
    'Ajusta a varredura em frequência (magnitude, fase ou as duas) com modelos\nfísicos de célula aberta. Use com a calibração aplicada ("Usar").':
        'Fits the frequency sweep (magnitude, phase or both) with physical\nopen-cell models. Use with the calibration applied ("Use").',
    'Ajuste da varredura em frequência':
        'Frequency sweep fit',
    'Nenhum':
        'None',
    'Ajustar:':
        'Fit:',
    'Fase':
        'Phase',
    'Fase e magnitude':
        'Phase and magnitude',
    'Fase: em geral a grandeza mais robusta (não depende da escala da luz nem da absorção da amostra).\nMagnitude: sensível a desvios de amplitude da referência e da calibração.\nNa lei de potência só a magnitude é ajustada (o modelo tem fase constante).':
        'Phase: usually the most robust quantity (independent of the light scale and of the sample absorption).\nMagnitude: sensitive to amplitude deviations of the reference and of the calibration.\nIn the power law only the magnitude is fitted (the model has constant phase).',
    'Espessura L:':
        'Thickness L:',
    'não informada':
        'not given',
    'Espessura da amostra (meça com micrômetro). Com ela, a difusividade térmica sai\nde f1: α = π·f1·L². Referências: Ti puro ≈ 9,3e-6 m²/s; Ti-6Al-4V ≈ 2,9e-6 m²/s;\naço inox ≈ 4e-6 m²/s; alumínio ≈ 9,7e-5 m²/s; cobre ≈ 1,1e-4 m²/s.':
        'Sample thickness (measure with a micrometer). With it, the thermal diffusivity comes\nfrom f1: α = π·f1·L². References: pure Ti ≈ 9.3e-6 m²/s; Ti-6Al-4V ≈ 2.9e-6 m²/s;\nstainless steel ≈ 4e-6 m²/s; aluminum ≈ 9.7e-5 m²/s; copper ≈ 1.1e-4 m²/s.',
    'n esperado:':
        'Expected n:',
    'Expoente esperado da amostra: 1 (opaca na câmara) ou 1,5 (folha fina em OPC).':
        'Expected exponent of the sample: 1 (opaque in the chamber) or 1.5 (thin foil in OPC).',
    'Faixa: de':
        'Range: from',
    'Limita o ajuste do modelo a esta faixa de frequência (os outros pontos continuam no gráfico).\nUse quando o modelo só vale numa região da varredura. Pontos excluídos com clique também\nficam fora. A curva verde é desenhada só na faixa ajustada.':
        'Limits the model fit to this frequency range (the other points stay on the plot).\nUse it when the model only holds in one region of the sweep. Points excluded by clicking also\nstay out. The green curve is drawn only over the fitted range.',
    'início':
        'start',
    'Marcar pico (2 cliques)':
        'Mark peak (2 clicks)',
    'Para o modelo de ressonância: clique no gráfico da esquerda um pouco abaixo e um pouco\nacima do pico; os dois cliques preenchem a Faixa. Com a Faixa vazia (início/fim),\no pico é achado sozinho.':
        'For the resonance model: click in the left plot a little below and a little\nabove the peak; the two clicks fill in the Range. With the Range empty (start/end),\nthe peak is found automatically.',
    'Fotoacústica':
        'Photoacoustics',
    'τ dos dois lock-ins durante a varredura (integração longa): espera 9τ e faz a média por 1τ em\ncada ponto. É o mesmo τ do INMP441: mudar aqui muda lá e vice-versa (e na outra varredura).':
        'τ of both lock-ins during the sweep (long integration): waits 9τ and averages for 1τ at\neach point. It is the same τ as the INMP441: changing it here changes it there and vice versa (and in the other sweep).',
    ' &nbsp; <b>Célula:</b> ':
        ' &nbsp; <b>Cell:</b> ',
    'Termine ou cancele a varredura em andamento antes de carregar os parâmetros.':
        'Finish or cancel the running sweep before loading the parameters.',
    'Parâmetros de calibração carregados (PWM ':
        'Calibration parameters loaded (PWM ',
    ' %): confira o pico do OPT101 (% da saturação) antes de rodar a varredura.':
        ' %): check the OPT101 peak (% of saturation) before running the sweep.',
    'Fotoacústico × intensidade óptica':
        'Photoacoustic × optical intensity',
    'INMP441 R (escala completa 24 bits)':
        'INMP441 R (24-bit full scale)',
    'OPT101 R (u.a., ∝ intensidade)':
        'OPT101 R (a.u., ∝ intensity)',
    'Calibração: intensidade óptica × PWM':
        'Calibration: optical intensity × PWM',
    'OPT101 R (u.a.)':
        'OPT101 R (a.u.)',
    'PWM do laser (%)':
        'Laser PWM (%)',
    '  +  fase (eixo da direita)':
        '  +  phase (right axis)',
    'Sinal fotoacústico normalizado (INMP441 R / OPT101 R)':
        'Normalized photoacoustic signal (INMP441 R / OPT101 R)',
    'Diferença de fase INMP441 − OPT101':
        'Phase difference INMP441 − OPT101',
    'Δφ (graus)':
        'Δφ (degrees)',
    'Sinal fotoacústico sem normalização (INMP441 R)':
        'Photoacoustic signal without normalization (INMP441 R)',
    'R_INMP441 (escala completa 24 bits)':
        'R_INMP441 (24-bit full scale)',
    'Fase do INMP441 (sem descontar o OPT101)':
        'INMP441 phase (OPT101 not removed)',
    'φ_INMP441 (graus)':
        'φ_INMP441 (degrees)',
    ' (mediana R = ':
        ' (median R = ',
    'Tempo estimado: ':
        'Estimated time: ',
    ' pontos':
        ' points',
    'Espere a varredura atual terminar (ou cancele) antes de refinar.':
        'Wait for the current sweep to finish (or cancel it) before refining.',
    'Rode (ou abra) uma varredura em frequência antes de refinar a ressonância.':
        'Run (or open) a frequency sweep before refining the resonance.',
    'Não achei um pico de ressonância acima de 250 Hz nesta varredura.':
        'No resonance peak found above 250 Hz in this sweep.',
    'sem pico claro acima de 250 Hz':
        'no clear peak above 250 Hz',
    'pelo pico':
        'from the peak',
    'ajuste: Q = ':
        'fit: Q = ',
    'Os pontos em volta da ressonância já foram medidos.':
        'The points around the resonance have already been measured.',
    'Refino da ressonância: +':
        'Resonance refinement: +',
    ' pontos de ':
        ' points from ',
    ' Hz em torno de f0 = ':
        ' Hz around f0 = ',
    ' Hz (largura ':
        ' Hz (width ',
    '); medidos com ':
        '); measured with ',
    'PWM do laser em ':
        'Laser PWM at ',
    ' % (recomendado ':
        ' % (recommended ',
    ' %, mais sinal).':
        ' %, more signal).',
    '): desloca a fase':
        '): shifts the phase',
    'Filtro de 60 Hz ligado (':
        '60 Hz filter on (',
    ' de um lock-in e contamina Δφ.':
        ' of one lock-in and contaminates Δφ.',
    ' e a amplitude perto de 60 Hz.':
        ' and the amplitude near 60 Hz.',
    '"Usar" da calibração marcado: a calibração nova precisa dos dados brutos.':
        'Calibration "Use" checked: the new calibration needs the raw data.',
    'Varredura da calibração':
        'Calibration sweep',
    'Antes de calibrar, confira:':
        'Before calibrating, check:',
    'Corrigir e rodar':
        'Fix and run',
    'Rodar assim':
        'Run as is',
    'Cancelar':
        'Cancel',
    ' %, filtros de 60 Hz desligados e calibração desmarcada: confira o pico do OPT101 (% da saturação).':
        ' %, 60 Hz filters off and calibration unchecked: check the OPT101 peak (% of saturation).',
    'Varredura de fotoacústica cancelada pelo usuário.':
        'Photoacoustic sweep cancelled by the user.',
    'As varreduras de fotoacústica precisam do OPT101 no Modo Lock-In.':
        'Photoacoustic sweeps need the OPT101 in Lock-In mode.',
    'Já existe uma varredura em andamento.':
        'A sweep is already running.',
    '⏹ Cancelar':
        '⏹ Cancel',
    'Restante: ':
        'Remaining: ',
    ' | estabilizando os lock-ins (':
        ' | settling the lock-ins (',
    ' | medindo (':
        ' | measuring (',
    'Fotoacústica: sem dados em ':
        'Photoacoustics: no data at ',
    ' (OPT101 e INMP441 conectados?)':
        ' (OPT101 and INMP441 connected?)',
    '; medindo o ponto de novo.':
        '; measuring the point again.',
    '; ponto pulado.':
        '; point skipped.',
    'O ajuste com modelos vale só para a varredura em frequência.':
        'Model fitting only applies to the frequency sweep.',
    '<span style="color:#606060;">OPT101 corrigido pelo τ do sensor = ':
        '<span style="color:#606060;">OPT101 corrected by the sensor τ = ',
    ' µs (Calibração do microfone → Avançado).</span>':
        ' µs (Microphone calibration → Advanced).</span>',
    '<span style="color:#606060;">Calibração não aplicada: ela vale para o sinal normalizado (marque "Normalizar pelo OPT101").</span>':
        '<span style="color:#606060;">Calibration not applied: it holds for the normalized signal (check "Normalize by the OPT101").</span>',
    '<b>Calibração INMP441:</b> nenhuma calibração válida selecionada na linha superior.':
        '<b>INMP441 calibration:</b> no valid calibration selected on the top row.',
    '° em ':
        '° at ',
    '<b>Atraso do sistema:</b> ':
        '<b>System delay:</b> ',
    ' µs (inclinação de Δφ, ':
        ' µs (slope of Δφ, ',
    '; calibração = ':
        '; calibration = ',
    ' µs; diferença = ':
        ' µs; difference = ',
    '; calibração: faixa em comum curta demais para comparar':
        '; calibration: common range too short to compare',
    '<br><span style="color:#d00000;">⚠ Atraso diferente do da calibração: ':
        '<br><span style="color:#d00000;">⚠ Delay differs from the calibration: ',
    '. Em amostra maciça e opaca, algo mudou desde a calibração (célula, microfone ou fixação, firmware); com filme ou chapa fina, pode ser o efeito térmico da própria amostra.</span>':
        '. For a bulk opaque sample, something changed since the calibration (cell, microphone or mounting, firmware); with a film or a thin sheet, it may be the thermal effect of the sample itself.</span>',
    '<b>Calibração INMP441:</b> ':
        '<b>INMP441 calibration:</b> ',
    ' ponto(s) fora da faixa ':
        ' point(s) outside the range ',
    ' Hz ocultados)':
        ' Hz hidden)',
    '<br><span style="color:#d00000;">⚠ Calibração antiga: feita antes do firmware com o marcador de modulação corrigido (23/10/2026 14:43) ou com a correção pelo τ efetivo. A fase do sistema não é comparável (td ~100 µs maior); gere uma calibração nova.</span>':
        '<br><span style="color:#d00000;">⚠ Old calibration: made before the firmware with the corrected modulation marker (2026-10-23 14:43) or with the effective-τ correction. The system phase is not comparable (td ~100 µs larger); generate a new calibration.</span>',
    '<br><span style="color:#d00000;">⚠ A calibração foi gerada ':
        '<br><span style="color:#d00000;">⚠ The calibration was generated ',
    ' a correção pelo τ do sensor, e esta varredura está ':
        ' the sensor τ correction, and this sweep is ',
    ' ela: S e a fase do sistema ficam inconsistentes.</span>':
        ' it: S and the system phase become inconsistent.</span>',
    '<br><span style="color:#d00000;">⚠ A calibração foi feita na configuração ':
        '<br><span style="color:#d00000;">⚠ The calibration was made in the configuration ',
    ' e a célula escolhida é ':
        ' and the chosen cell is ',
    ': a acústica muda e a correção não vale. Gere uma calibração nesta configuração.</span>':
        ': the acoustics change and the correction does not hold. Generate a calibration in this configuration.</span>',
    '<br><span style="color:#d00000;">⚠ A ressonância desta medida (':
        '<br><span style="color:#d00000;">⚠ The resonance of this measurement (',
    ') difere da calibração (':
        ') differs from the calibration (',
    '): perto dela a correção não vale. A amostra tem altura diferente da referência? Use amostras da mesma altura ou ignore a região da ressonância.</span>':
        '): near it the correction does not hold. Does the sample have a different height from the reference? Use samples of the same height or ignore the resonance region.</span>',
    'Quanto a saída de cada lock-in está acima do ruído, nos últimos 10τ (de 4 a 30 s;':
        'How far each lock-in output is above the noise, over the last 10τ (4 to 30 s;',
    'atualiza a cada segundo; "—" nos primeiros segundos):':
        'updated every second; "—" in the first seconds):',
    'SNR = 20·log10(|⟨Z⟩| / σ), com Z = X + jY a saída do lock-in e σ o desvio-padrão de X e de Y (média das':
        'SNR = 20·log10(|⟨Z⟩| / σ), with Z = X + jY the lock-in output and σ the standard deviation of X and Y (mean of the',
    'duas quadraturas). Inclui tudo o que flutua na janela (ruído e deriva) e melhora com τ maior.':
        'two quadratures). It includes everything that fluctuates in the window (noise and drift) and improves with a larger τ.',
    'Verde ≥ 40 dB (erro de uma varredura ≲ 2 %), amarelo 30–40 dB':
        'Green ≥ 40 dB (error of one sweep ≲ 2 %), yellow 30–40 dB',
    '(~2 a 7 %), vermelho abaixo (> ~7 %); o erro cai ~3·10^(−SNR/20) (bateria de 26/11).':
        '(~2 to 7 %), red below (> ~7 %); the error falls as ~3·10^(−SNR/20) (26/11 battery).',
    'OPT: precisa do Modo Lock-In na aba OPT101. INMP: precisa do lock-in do INMP441 ligado.':
        'OPT: needs Lock-In Mode in the OPT101 tab. INMP: needs the INMP441 lock-in on.',
    'ℹ Resultados (passe o mouse)':
        'ℹ Results (hover to read)',
    '<br><span style="color:#d00000;">⚠ Calibração ainda não verificada experimentalmente: confira com uma segunda referência ("Verificar com esta medida", no painel Calibração).</span>':
        '<br><span style="color:#d00000;">⚠ Calibration not yet verified experimentally: check it with a second reference ("Verify with this measurement", in the Calibration panel).</span>',
    'Calibração: marque "Normalizar pelo OPT101" (a referência é comparada com o sinal normalizado).':
        'Calibration: check "Normalize by the OPT101" (the reference is compared with the normalized signal).',
    'Calibração: são necessários pelo menos 4 pontos com SNR suficiente.':
        'Calibration: at least 4 points with enough SNR are needed.',
    'sistema plano (±':
        'flat system (±',
    'nenhuma faixa com o sistema plano (±':
        'no range with a flat system (±',
    '<b>Calibração em uso</b> (':
        '<b>Calibration in use</b> (',
    '): os dados já estão corrigidos. Para guardar uma calibração nova, desmarque "Usar".':
        '): the data are already corrected. To store a new calibration, uncheck "Use".',
    '<b>Referência ':
        '<b>Reference ',
    '</sup>): a calibração guarda M = S·f<sup>':
        '</sup>): the calibration stores M = S·f<sup>',
    ' pontos com SNR suficiente), normalizada onde o ':
        ' points with enough SNR), normalized where the ',
    ' (linha laranja, f<sup>−':
        ' (orange line, f<sup>−',
    '</sup>). O resto da forma é a resposta da célula, que a calibração corrige.':
        '</sup>). The rest of the shape is the cell response, which the calibration corrects.',
    ' ponto(s) excluído(s) do ajuste com clique: ':
        ' point(s) excluded from the fit by clicking: ',
    '\nReferência: ':
        '\nReference: ',
    '; célula: ':
        '; cell: ',
    '; NÃO verificada':
        '; NOT verified',
    '(nenhuma calibração na pasta Medidas)':
        '(no calibration in the Medidas folder)',
    'Nenhuma calibração encontrada (CAL_*microfone_*.csv na pasta Medidas).\nGere uma na aba Fotoacústica: varredura em frequência → Fitar padrão → Gerar curva de calibração.':
        'No calibration found (CAL_*microfone_*.csv in the Medidas folder).\nGenerate one in the Photoacoustics tab: frequency sweep → Standard fit → Generate calibration curve.',
    '\nA lista é relida da pasta Medidas ao abrir.':
        '\nThe list is reread from the Medidas folder when opened.',
    'Faixa plana (±':
        'Flat range (±',
    ' dB): não encontrada (normalizada pela mediana)':
        ' dB): not found (normalized by the median)',
    '<span style="color:#b35c00;">não verificada</span>':
        '<span style="color:#b35c00;">not verified</span>',
    'Sensibilidade relativa do microfone + célula (M = S·f<sup>':
        'Relative sensitivity of microphone + cell (M = S·f<sup>',
    ', célula ':
        ', cell ',
    'M(f) relativa':
        'Relative M(f)',
    'Fase do sistema (Δφ − φ0)':
        'System phase (Δφ − φ0)',
    'Calibração do microfone salva: ':
        'Microphone calibration saved: ',
    '. Confira com uma segunda referência ("Verificar com esta medida").':
        '. Check it with a second reference ("Verify with this measurement").',
    'Calibração salva: ':
        'Calibration saved: ',
    'Erro ao salvar a calibração: ':
        'Error saving the calibration: ',
    'Calibração do microfone':
        'Microphone calibration',
    'São necessários pelo menos 5 pontos válidos.':
        'At least 5 valid points are needed.',
    'não segue':
        'does not follow',
    ' década(s); mínimo 1): n = ':
        ' decade(s); minimum 1): n = ',
    'varredura atual':
        'current sweep',
    '<span style="color:#b35c00;">Mesma referência da calibração (':
        '<span style="color:#b35c00;">Same reference as the calibration (',
    '): isso mede só a repetibilidade (':
        '): this only measures the repeatability (',
    '° rms). Para verificar, use outra referência.</span>':
        '° rms). To verify, use another reference.</span>',
    'aprovada - ':
        'passed - ',
    'reprovada - ':
        'failed - ',
    'Não foi possível gravar o resultado na calibração: ':
        'Could not write the result into the calibration: ',
    '<span style="color:#2e7d32;"><b>✓ Calibração verificada</b> com ':
        '<span style="color:#2e7d32;"><b>✓ Calibration verified</b> with ',
    '<span style="color:#d00000;"><b>⚠ Não passou</b> com ':
        '<span style="color:#d00000;"><b>⚠ Did not pass</b> with ',
    '. As duas referências discordam: uma delas não é ideal nesta faixa ou a montagem mudou (altura, vedação, posição do feixe). Refaça a medida ou use uma terceira referência para decidir qual vale.</span>':
        '. The two references disagree: one of them is not ideal in this range or the setup changed (height, sealing, beam position). Repeat the measurement or use a third reference to decide which one holds.</span>',
    'Avançado ▾':
        'Advanced ▾',
    'Medir τ do sensor: rode antes uma varredura em frequência de fotoacústica com o resistor atual.':
        'Measure sensor τ: first run a photoacoustic frequency sweep with the current resistor.',
    'Varredura de referência (mesma luz, outro resistor)':
        'Reference sweep (same light, another resistor)',
    'Fotoacústica em frequência (*DUPLO_freq_*.csv)':
        'Photoacoustic frequency sweep (*DUPLO_freq_*.csv)',
    'Medir τ do sensor: arquivo inválido (':
        'Measure sensor τ: invalid file (',
    'Medir τ do sensor: menos de 4 frequências em comum, ou o ajuste não convergiu.':
        'Measure sensor τ: fewer than 4 common frequencies, or the fit did not converge.',
    ' — referência: ':
        ' — reference: ',
    'Varredura casada em PWM ':
        'Matched PWM sweep ',
    ' pontos), modulação ':
        ' points), modulation ',
    'Varredura em frequência ':
        'Frequency sweep ',
    ' pontos), PWM ':
        ' points), PWM ',
    'Varredura de fotoacústica salva de novo: ':
        'Photoacoustic sweep saved again: ',
    'Salva de novo: ':
        'Saved again: ',
    'Varredura de fotoacústica concluída: ':
        'Photoacoustic sweep finished: ',
    'Concluída: ':
        'Finished: ',
    'Erro ao salvar a varredura de fotoacústica: ':
        'Error saving the photoacoustic sweep: ',
    '▶ Varredura':
        '▶ Sweep',
    'Tempo estimado: --:--':
        'Estimated time: --:--',
    'Varreduras ▾':
        'Sweeps ▾',
    'Calibração ':
        'Calibration ',
    'Varredura ':
        'Sweep ',
    'Termine ou cancele a varredura em andamento antes de abrir outra.':
        'Finish or cancel the running sweep before opening another.',
    'Abrir varredura de fotoacústica':
        'Open photoacoustic sweep',
    'Varreduras de fotoacústica (*DUPLO*.csv);;Todos os CSV (*.csv)':
        'Photoacoustic sweeps (*DUPLO*.csv);;All CSV files (*.csv)',
    'Abrir varredura':
        'Open sweep',
    'Não foi possível abrir ':
        'Could not open ',
    'em frequência':
        'frequency',
    'casada em PWM':
        'matched PWM',
    'Varredura aberta (':
        'Opened sweep (',
    ' pontos): ':
        ' points): ',
    'Ajuste ':
        'Fit ',
    'Escolha um modelo para ajustar à varredura em frequência.':
        'Choose a model to fit to the frequency sweep.',
    '<b>Diagnóstico:</b> são necessários pelo menos 12 pontos cobrindo uma década de frequência.':
        '<b>Diagnostics:</b> at least 12 points covering one decade of frequency are needed.',
    'Modelo (soma)':
        'Model (sum)',
    'Fotoacústico (∝ f⁻ⁿ, n = ':
        'Photoacoustic (∝ f⁻ⁿ, n = ',
    'Fundo plano (não fotoacústico)':
        'Flat background (not photoacoustic)',
    '<br><span style="color:#606060;">Sem calibração aplicada, a resposta da célula + microfone entra no ajuste e parte do "fundo" pode ser dela. Para separar componentes da amostra, aplique a calibração.</span>':
        '<br><span style="color:#606060;">Without the calibration applied, the cell + microphone response enters the fit and part of the "background" may come from it. To separate sample components, apply the calibration.</span>',
    '<b>Diagnóstico</b> &nbsp; ':
        '<b>Diagnostics</b> &nbsp; ',
    'Marcar pico: clique no gráfico da esquerda um pouco abaixo e depois um pouco acima do pico.':
        'Mark peak: click in the left plot a little below and then a little above the peak.',
    'Marcar pico: ':
        'Mark peak: ',
    ' Hz; agora clique do outro lado do pico.':
        ' Hz; now click on the other side of the peak.',
    'Faixa da ressonância: ':
        'Resonance range: ',
    'Ajuste com modelo: são necessários pelo menos ':
        'Model fit: at least ',
    ' pontos válidos.':
        ' valid points are needed.',
    'Ajuste com modelo: não convergiu.':
        'Model fit: did not converge.',
    'fase e magnitude':
        'phase and magnitude',
    '</b> (ajuste da ':
        '</b> (fit of the ',
    ' (abaixo da quebra)':
        ' (below the break)',
    ' (acima)':
        ' (above)',
    '<b>quebra fb = ':
        '<b>break fb = ',
    'expoente fixo n = ':
        'fixed exponent n = ',
    ' (sem parâmetro de forma)':
        ' (no shape parameter)',
    ' µm; sem incluir o erro de L, que conta em dobro)':
        ' µm; not including the error in L, which counts double)',
    'informe L para obter α':
        'give L to get α',
    'resíduo rms da magnitude ':
        'magnitude residual rms ',
    'resíduo rms da fase ':
        'phase residual rms ',
    '"Usar" desmarcado':
        '"Use" unchecked',
    'sinal sem normalização pelo OPT101':
        'signal not normalized by the OPT101',
    '<br><span style="color:#d00000;">⚠ Sem calibração aplicada (':
        '<br><span style="color:#d00000;">⚠ No calibration applied (',
    '): magnitude e fase incluem a resposta do microfone/célula e o atraso do sistema.</span>':
        '): magnitude and phase include the microphone/cell response and the system delay.</span>',
    'Faixa com S ∝ f⁻ⁿ: são necessários pelo menos 5 pontos válidos na faixa.':
        'Range with S ∝ f⁻ⁿ: at least 5 valid points in the range are needed.',
    ', desvio de f<sup>−':
        ', deviation from f<sup>−',
    ' dB rms, fase ± ':
        ' dB rms, phase ± ',
    ' pontos)':
        ' points)',
    '</sup> de ':
        '</sup> from ',
    ' década(s)): ':
        ' decade(s)): ',
    '<span style="color:#b35c00;"><b>Nenhuma faixa segue f<sup>−':
        '<span style="color:#b35c00;"><b>No range follows f<sup>−',
    '</sup></b> (critério: n ± 0,15, ≤ 1,5 dB rms, fase ± 10° rms). Mais próxima: ':
        '</sup></b> (criterion: n ± 0.15, ≤ 1.5 dB rms, phase ± 10° rms). Closest: ',
    '<br><span style="color:#d00000;">⚠ Sem calibração aplicada: a forma inclui a resposta do microfone/célula.</span>':
        '<br><span style="color:#d00000;">⚠ No calibration applied: the shape includes the microphone/cell response.</span>',
    'Ressonância: nenhum pico claro encontrado (ou menos de 6 pontos na faixa). Use "Marcar pico" e clique dos dois lados dele.':
        'Resonance: no clear peak found (or fewer than 6 points in the range). Use "Mark peak" and click on both sides of it.',
    'Ressonância: o ajuste não convergiu (são necessários pelo menos 6 pontos na faixa).':
        'Resonance: the fit did not converge (at least 6 points in the range are needed).',
    'pico achado automaticamente':
        'peak found automatically',
    'faixa escolhida':
        'chosen range',
    'largura (f0/Q) = ':
        'width (f0/Q) = ',
    'ganho do pico sobre o fundo = ':
        'peak gain over the background = ',
    ' dB (máximo em ':
        ' dB (maximum at ',
    '°; atraso τ = ':
        '°; delay τ = ',
    '<br><span style="color:#b35c00;">Poucos pontos no pico: para f0 e Q confiáveis, faça uma varredura linear em volta dele (passo ≤ largura/5).</span>':
        '<br><span style="color:#b35c00;">Few points on the peak: for reliable f0 and Q, run a linear sweep around it (step ≤ width/5).</span>',
    '<br><span style="color:#d00000;">⚠ Com a calibração aplicada ("Usar"), a ressonância da célula é removida dos dados: desmarque "Usar" para medir a ressonância da célula.</span>':
        '<br><span style="color:#d00000;">⚠ With the calibration applied ("Use"), the cell resonance is removed from the data: uncheck "Use" to measure the cell resonance.</span>',
    'Calibração do microfone ':
        'Microphone calibration ',
    'Passo:':
        'Step:',
    "<span style='color:#1a7f1a;'>●</span> STM32 conectado (":
        "<span style='color:#1a7f1a;'>●</span> STM32 connected (",
    "<span style='color:#d07000;font-weight:bold;'>● SIMULAÇÃO (sem STM32)</span>":
        "<span style='color:#d07000;font-weight:bold;'>● SIMULATION (no STM32)</span>",
    "<span style='color:#d07000;'>●</span> STM32 desconectado, procurando...":
        "<span style='color:#d07000;'>●</span> STM32 disconnected, searching...",
    'Nenhuma porta do STM32 (USB VID 0x0483) encontrada.':
        'No STM32 port (USB VID 0x0483) found.',
    'frequência':
        'frequency',
    ': ponto ':
        ': point ',
    ', restante ':
        ', remaining ',
    'Fotoacústica em ':
        'Photoacoustics in ',
    'Pré: -':
        'Pre: -',
    'Teste de resolução da sobreamostragem':
        'Oversampling resolution test',
    'Deixe o sinal <b>estável</b>: laser desligado (PWM 0 %) ou luz constante, sem mexer na montagem. A interface grava as amostras cruas do ADC (200 kS/s) e calcula o ruído das médias de N amostras (desvio de Allan, em LSB do ADC de 12 bits). Enquanto os pontos seguem a reta tracejada (1/√N), a sobreamostragem está entregando resolução de verdade.':
        'Keep the signal <b>steady</b>: laser off (PWM 0 %) or constant light, without touching the setup. The interface records the raw ADC samples (200 kS/s) and computes the noise of averages of N samples (Allan deviation, in LSB of the 12-bit ADC). While the points follow the dashed line (1/√N), oversampling is delivering real resolution.',
    'Duração (s):':
        'Duration (s):',
    'Medir':
        'Measure',
    'Salvar CSV e PNG':
        'Save CSV and PNG',
    'N (amostras por média = OSR)':
        'N (samples per average = OSR)',
    'Ruído σ (LSB do ADC de 12 bits)':
        'Noise σ (LSB of the 12-bit ADC)',
    'OSR em uso':
        'OSR in use',
    'Código do ADC (12 bits)':
        'ADC code (12 bits)',
    'Amostras':
        'Samples',
    'Histograma dos códigos crus':
        'Histogram of the raw codes',
    'Sem dados: conecte o STM32 ou ligue a simulação.':
        'No data: connect the STM32 or turn on the simulation.',
    'Gravando...':
        'Recording...',
    'Gravando... ':
        'Recording... ',
    'Os dados não chegaram a tempo (STM32 desconectado?).':
        'The data did not arrive in time (STM32 disconnected?).',
    'Houve perda de amostras no USB durante a gravação: o resultado não vale. Meça de novo.':
        'Samples were lost on USB during the recording: the result is not valid. Measure again.',
    'Erro na análise: ':
        'Analysis error: ',
    ' amostras (':
        ' samples (',
    ' s) sem perdas, média = código ':
        ' s) without losses, mean = code ',
    '<table border="1" cellspacing="0" cellpadding="3"><tr><th>N</th><th>kS/s</th><th>σ (LSB)</th><th>ideal</th><th>ganho (bit)</th><th>ideal (bit)</th><th>bits efetivos</th></tr>':
        '<table border="1" cellspacing="0" cellpadding="3"><tr><th>N</th><th>kS/s</th><th>σ (LSB)</th><th>ideal</th><th>gain (bit)</th><th>ideal (bit)</th><th>effective bits</th></tr>',
    '<br><small>Bits efetivos = 12 − log₂(σ·√12): resolução de um conversor ideal com o mesmo ruído. Linhas em cinza: N fora das opções de sobreamostragem (mostram a tendência para médias mais longas, como as do lock-in).</small>':
        '<br><small>Effective bits = 12 − log₂(σ·√12): resolution of an ideal converter with the same noise. Gray rows: N outside the oversampling options (they show the trend for longer averages, like those of the lock-in).</small>',
    'Salvo: ':
        'Saved: ',
    'Erro ao salvar: ':
        'Error saving: ',
    'A sobreamostragem não pode mudar durante uma varredura.':
        'Oversampling cannot change during a sweep.',
    'Sobreamostragem ':
        'Oversampling ',
    ' kS/s no OPT101 (lock-in, osciloscópio, FFT e Valor Médio). O INMP441 não muda.':
        ' kS/s on the OPT101 (lock-in, oscilloscope, FFT and Average). The INMP441 does not change.',
    'Passa-Altas (Hz):':
        'High-pass (Hz):',
    'Não há dados para ajustar.':
        'No data to fit.',
    'Poucos pontos na janela selecionada (laser Off).':
        'Too few points in the selected window (laser Off).',
    'Poucos pontos na janela selecionada (laser On).':
        'Too few points in the selected window (laser On).',
    'Sem ajuste.':
        'No fit.',
    'Falha no ajuste: ':
        'Fit failed: ',
    'Termine ou cancele a varredura em andamento antes de finalizar o experimento.':
        'Finish or cancel the running sweep before finishing the experiment.',
    'Nenhum arquivo foi salvo desde o início da sessão (ou desde o último "Finalizar experimento").':
        'No file has been saved since the session started (or since the last "Finish experiment").',
    'Erro ao criar o ZIP:\n':
        'Error creating the ZIP:\n',
    'Experimento finalizado':
        'Experiment finished',
    ' arquivo(s) compactado(s) em:\n':
        ' file(s) packed into:\n',
    '\n\nOs originais continuam na pasta Medidas. Os próximos arquivos salvos começam um novo experimento.':
        '\n\nThe originals stay in the Medidas folder. The next saved files start a new experiment.',
    'Não há dados para salvar.':
        'No data to save.',
    'Gráfico salvo: ':
        'Plot saved: ',
    'ADC médio':
        'Average ADC',
    'Tempo desde o início do pulso (s)':
        'Time since the pulse start (s)',
    'Forma de Onda Média do ADC':
        'Average ADC Waveform',
    'A varredura está disponível apenas no Modo Lock-In.':
        'The sweep is only available in Lock-In mode.',
    'A varredura casada (Fotoacústica) está em andamento.':
        'The matched sweep (Photoacoustics) is running.',
    'Varredura cancelada pelo usuário.':
        'Sweep cancelled by the user.',
    'Fim da varredura: PWM 0, feixe desligado.':
        'Sweep finished: PWM 0, beam off.',
    ' % religado para a varredura.':
        ' % switched back on for the sweep.',
    ' | Estabilizando (':
        ' | Settling (',
    ' | Medindo (':
        ' | Measuring (',
    ' amostras)...':
        ' samples)...',
    'Normalizado (R/DC %)':
        'Normalized (R/DC %)',
    'Bruto (u.a.)':
        'Raw (a.u.)',
    'Varredura concluída! Dados em: ':
        'Sweep finished! Data in: ',
    'Erro ao salvar arquivo CSV: ':
        'Error saving CSV file: ',
    'Varredura concluída: ':
        'Sweep finished: ',
    'Frequência':
        'Frequency',
    'Resposta em ':
        'Response vs ',
    'Eixo X (':
        'X axis (',
    ') em Escala Logarítmica':
        ') on a logarithmic scale',
    'Eixo Y (Amplitude) em Escala Logarítmica':
        'Y axis (Amplitude) on a logarithmic scale',
    'Lei de potência (A·xⁿ)':
        'Power law (A·xⁿ)',
    'Sem fit':
        'No fit',
    'Lei de potência: reta em log-log (n = -1 para 1/f). Ajustada nos dados, independe da escala.\nLinear: reta nos eixos lineares.':
        'Power law: straight line in log-log (n = -1 for 1/f). Fitted to the data, independent of the scale.\nLinear: straight line on linear axes.',
    'Resposta em Frequência (':
        'Frequency response (',
    ' Hz, passo ':
        ' Hz, step ',
    'Resposta em PWM (':
        'PWM response (',
    ' %, passo ':
        ' %, step ',
    ' %, modulação ':
        ' %, modulation ',
    'Frequência do Laser (Hz)':
        'Laser frequency (Hz)',
    'PWM do Laser (%)':
        'Laser PWM (%)',
    'Erro ao salvar imagem PNG: ':
        'Error saving PNG image: ',
    'Clique: frequência e magnitude do ponto mais próximo (o marcador acompanha o espectro)\nRoda do mouse: zoom (sobre um eixo: só naquele eixo) | Arrastar: mover\nDuplo clique: volta à escala automática | Botão direito: apaga o marcador':
        'Click: frequency and magnitude of the nearest point (the marker follows the spectrum)\nMouse wheel: zoom (over an axis: that axis only) | Drag: pan\nDouble click: back to auto scale | Right button: clears the marker',
    'INMP441 - espectro (FFT) em torno de ':
        'INMP441 - spectrum (FFT) around ',
    'OPT101 - espectro do ADC (FFT) em torno de ':
        'OPT101 - ADC spectrum (FFT) around ',
    ' contagens do ADC<br>':
        ' ADC counts<br>',
    ' Hz perto do DC nesta resolução (desligue Espectro completo)':
        ' Hz near DC at this resolution (turn off Full spectrum)',
    ' Hz fora da faixa da FFT':
        ' Hz outside the FFT range',
    'sinal muito baixo em ':
        'signal too low at ',
    ' Hz (fixo)<br>A = ':
        ' Hz (fixed)<br>A = ',
    'SNR pico/piso = ':
        'Peak/floor SNR = ',
    '<div style="text-align:center;color:#d00000;"><span style="font-size:18pt;font-weight:bold;">Pico em f0 não encontrado</span><br><span style="font-size:11pt;">':
        '<div style="text-align:center;color:#d00000;"><span style="font-size:18pt;font-weight:bold;">Peak at f0 not found</span><br><span style="font-size:11pt;">',
    'INMP441 - Lock-In (X e Y)':
        'INMP441 - Lock-In (X and Y)',
    'X, Y (escala completa 24 bits)':
        'X, Y (24-bit full scale)',
    'Auto-fase: sem dados do lock-in ainda':
        'Auto-phase: no lock-in data yet',
    'Ruído/SNR: acumulando ':
        'Noise/SNR: accumulating ',
    ' s de dados (':
        ' s of data (',
    ' <span style="color:#b36b00;">(janela &lt; 10τ: estimativa imprecisa)</span>':
        ' <span style="color:#b36b00;">(window &lt; 10τ: imprecise estimate)</span>',
    '<b>Sinal</b> |⟨Z⟩| = ':
        '<b>Signal</b> |⟨Z⟩| = ',
    ' FS &nbsp; <b>Ruído</b> σ(X,Y) = ':
        ' FS &nbsp; <b>Noise</b> σ(X,Y) = ',
    ' dB &nbsp; <b>Densidade</b> ≈ ':
        ' dB &nbsp; <b>Density</b> ≈ ',
    'Status INMP441 (Simulado) | Taxa: ':
        'INMP441 status (Simulated) | Rate: ',
    ' amostras/s | 24 bits':
        ' samples/s | 24 bits',
    'Status INMP441: Aguardando conexão com o STM32 (I2S2, ':
        'INMP441 status: Waiting for the STM32 connection (I2S2, ',
    ' kHz, PCM 24 bits)':
        ' kHz, 24-bit PCM)',
    'Status INMP441: Nenhum pacote recebido; verifique a inicialização I2S e fios PB13/PB12/PB15':
        'INMP441 status: No packet received; check the I2S initialization and the PB13/PB12/PB15 wires',
    'Status INMP441: Aguardando pacotes I2S...':
        'INMP441 status: Waiting for I2S packets...',
    'Status INMP441: Conectado | Taxa de dados: ':
        'INMP441 status: Connected | Data rate: ',
    ' | ⚠ SINAL BAIXO: SNR = ':
        ' | ⚠ LOW SIGNAL: SNR = ',
    ' dB (limiar ':
        ' dB (threshold ',
    'PLL do OPT101 sem travar: frequência ':
        'OPT101 PLL not locked: frequency ',
    ' Hz reenviada ao STM32.':
        ' Hz resent to the STM32.',
    'PLL sem travar: F':
        'PLL not locked: F',
    ' reenviado':
        ' resent',
    'reduza a frequência':
        'lower the frequency',
    'x ou menor':
        'x or lower',
    'Modulação acima do limite para OSR ':
        'Modulation above the limit for OSR ',
    'x (seguro até ':
        'x (safe up to ',
    'Modulação perto do limite para OSR ':
        'Modulation near the limit for OSR ',
    'Acima de 1 kHz use PWM 100 % (a portadora de 5 kHz tem poucos ciclos por meio período)':
        'Above 1 kHz use PWM 100 % (the 5 kHz carrier has few cycles per half-period)',
    'Status: STM32 NÃO conectado - tentando reconectar automaticamente...':
        'Status: STM32 NOT connected - trying to reconnect automatically...',
    'Modo Valor Médio: ':
        'Average mode: ',
    ' pulsos | Ciclo atual: ':
        ' pulses | Current cycle: ',
    '<b>[SATURAÇÃO DO ADC]</b>':
        '<b>[ADC SATURATION]</b>',
    '[Sinal OK]':
        '[Signal OK]',
    'Freq Real (PLL): ':
        'Real freq (PLL): ',
    '<b>PLL destravado</b>':
        '<b>PLL unlocked</b>',
    " | <span style='color:#d00000;'>Perdas USB: ":
        " | <span style='color:#d00000;'>USB losses: ",
    'Falha ao abrir a porta serial':
        'Failed to open the serial port',
    'A porta foi encontrada, mas não pôde ser aberta:\n':
        'The port was found, but could not be opened:\n',
    '\n\nFeche outros programas que usem a porta (monitor serial, outra instância deste script) e reconecte o USB. A interface tentará reconectar sozinha.':
        '\n\nClose other programs using the port (serial monitor, another instance of this script) and reconnect the USB. The interface will try to reconnect on its own.',
    'Preferências ignoradas (':
        'Preferences ignored (',
    'Medida em curso: o Windows não vai suspender por inatividade até ela terminar (a tela ainda pode apagar; não feche a tampa do notebook).':
        'Measurement running: Windows will not sleep from inactivity until it ends (the screen may still turn off; do not close the laptop lid).',
    'Preferências não salvas (':
        'Preferences not saved (',
    'ar\n≥ 2–3 mm':
        'air\n≥ 2–3 mm',
    'fase':
        'phase',
    'Varredura OPT101 em ':
        'OPT101 sweep in ',
    'Varredura INMP441 em ':
        'INMP441 sweep in ',
    'ponto ':
        'point ',
    'restante ':
        'remaining ',
    'Faixa confiável':
        'Reliable range',
    # Calibração por duas amostras (2.2.0)
    'Calibração do microfone (duas amostras de materiais diferentes)': 'Microphone calibration (two samples of different materials)',
    'Amostra A:': 'Sample A:',
    'Amostra B:': 'Sample B:',
    'espessura:': 'thickness:',
    '▶ Medir A': '▶ Measure A',
    '▶ Medir B': '▶ Measure B',
    'Usar a atual': 'Use current',
    'Gerar calibração': 'Generate calibration',
    'medindo…': 'measuring…',
    'Alumínio': 'Aluminium',
    'Inox (304/316)': 'Stainless steel (304/316)',
    'Titânio': 'Titanium',
    'Níquel': 'Nickel',
    'Latão': 'Brass',
    'Grafite': 'Graphite',
    'Folha de Al 12 µm': 'Al foil 12 µm',
    'Folha de Al 25 µm': 'Al foil 25 µm',
    'Folha de Cu 35 µm': 'Cu foil 35 µm',
    'Curva esperada nas duas:': 'Expected curve for both:',
    '✓ par indicado: ': '✓ recommended pair: ',
    '✗ par não indicado: ': '✗ pair not recommended: ',
    '✓ Calibração verificada': '✓ Calibration verified',
    '⚠ Não verificada': '⚠ Not verified',
    'razão A/B constante de ': 'A/B ratio constant from ',
    ' pontos (': ' points (',
    # Modulação óptica (2.3.0)
    'Modulação eletrônica (STM32)': 'Electronic modulation (STM32)',
    'Modulação óptica (chopper)': 'Optical modulation (chopper)',
    'Eletrônica: o STM32 modula o laser (PWM em PA8) na frequência escolhida e dá a referência dos lock-ins.\nÓptica: a luz é modulada por fora (chopper, ventilador) e a fonte é alimentada por fora; o SOI acha a\nfrequência no sinal do OPT101 e usa a fase dele como referência dos dois lock-ins (OPT101 e INMP441).\nO OPT101 precisa ver a luz já modulada. No modo óptico o STM32 fica com PWM 0 e modula só um "farol"\nde 1 Hz no bit de referência, que alinha o OPT101 ao microfone (não ligue nada em PA8).\nVale para as três abas; na aba Fotoacústica a varredura em frequência vira manual (você muda o chopper).': 'Electronic: the STM32 modulates the laser (PWM on PA8) at the chosen frequency and gives the lock-in reference.\nOptical: the light is modulated outside (chopper, fan) and the source is powered separately; SOI finds the\nfrequency in the OPT101 signal and uses its phase as the reference of both lock-ins (OPT101 and INMP441).\nThe OPT101 must see the light after modulation. In optical mode the STM32 stays at PWM 0 and only modulates a\n1 Hz "beacon" on the reference bit, which aligns the OPT101 with the microphone (connect nothing to PA8).\nApplies to all three tabs; in the Photoacoustics tab the frequency sweep becomes manual (you change the chopper).',
    'Busca da modulação óptica:': 'Optical modulation search:',
    'Faixa em que a frequência do chopper é procurada na FFT do OPT101 (o maior pico).\nCom um ventilador de pás desiguais aparece também a frequência de rotação (f/nº de pás):\nestreite a faixa em volta da frequência das pás se a busca travar na errada.': 'Range where the chopper frequency is searched in the OPT101 FFT (largest peak).\nA fan with uneven blades also shows the rotation frequency (f/number of blades):\nnarrow the range around the blade frequency if the search locks on the wrong one.',
    'Procurar de novo': 'Search again',
    'Esquece a frequência atual e procura de novo na FFT do OPT101.': 'Forgets the current frequency and searches the OPT101 FFT again.',
    'Termine ou cancele a varredura antes de trocar a modulação.': 'Finish or cancel the sweep before changing the modulation.',
    'Modulação óptica: procurando a frequência no sinal do OPT101. O STM32 fica com PWM 0 (farol de 1 Hz só no bit de referência).': 'Optical modulation: searching for the frequency in the OPT101 signal. The STM32 stays at PWM 0 (1 Hz beacon on the reference bit only).',
    'Simulação do modo óptico: frequência nominal do chopper simulado (o "botão" do ventilador).': 'Optical mode simulation: nominal frequency of the simulated chopper (the fan "knob").',
    'Modo óptico: frequência detectada no OPT101.': 'Optical mode: frequency detected in the OPT101.',
    'Frequência da modulação do laser (STM32).': 'Laser modulation frequency (STM32).',
    'Use a aba Fotoacústica (varredura manual) na modulação óptica.': 'Use the Photoacoustics tab (manual sweep) with optical modulation.',
    'Óptica: STM32 não conectado': 'Optical: STM32 not connected',
    '● travado': '● locked',
    'travado': 'locked',
    ' | microfone: aguardando o farol do STM32': ' | microphone: waiting for the STM32 beacon',
    'Frequência detectada no OPT101 (média do último segundo), desvio padrão dela e\noscilação rms da fase da luz em relação ao PLL. O INMP441 usa a mesma referência depois\nque o farol do STM32 alinha os dois fluxos (alguns segundos depois de conectar).': 'Frequency detected in the OPT101 (mean of the last second), its standard deviation and\nrms phase wander of the light relative to the PLL. The INMP441 uses the same reference once\nthe STM32 beacon aligns both streams (a few seconds after connecting).',
    'procurando a frequência no sinal do OPT101': 'searching for the frequency in the OPT101 signal',
    'faixa de busca fora da taxa de amostragem (reduza o OSR)': 'search range beyond the sampling rate (lower the OSR)',
    'sem pico claro na faixa ': 'no clear peak in the range ',
    ' (a luz está modulada? o OPT101 vê o feixe?)': ' (is the light modulated? does the OPT101 see the beam?)',
    'frequência encontrada: ': 'frequency found: ',
    '; travando': '; locking',
    'referência perdida; procurando de novo': 'reference lost; searching again',
    'seguindo, mas a fase oscila muito (sinal fraco ou chopper instável)': 'tracking, but the phase wanders a lot (weak signal or unstable chopper)',
    'Ref. óptica: ': 'Optical ref.: ',
    '(travada)': '(locked)',
    '<b>(travando)</b>': '<b>(locking)</b>',
    '<b>Ref. óptica: procurando</b>': '<b>Optical ref.: searching</b>',
    'Varredura em frequência manual (modulação óptica)': 'Manual frequency sweep (optical modulation)',
    'Gravar sozinho quando a frequência estabilizar': 'Record automatically when the frequency settles',
    'Grava um ponto quando o PLL está travado, a frequência fica estável (desvio no\núltimo segundo ≤ "estável") e ela está longe o bastante do último ponto ("passo mínimo").\nDesmarcado: só grava com "Gravar ponto".': 'Records a point when the PLL is locked, the frequency is stable (deviation in the\nlast second ≤ "stable") and far enough from the last point ("minimum step").\nUnchecked: records only with "Record point".',
    'Passo mínimo:': 'Minimum step:',
    'Distância mínima (em %) entre a frequência de um ponto novo e a do último gravado.': 'Minimum distance (in %) between the frequency of a new point and the last recorded one.',
    'estável:': 'stable:',
    'Desvio padrão máximo da frequência (último segundo, em % dela) para considerá-la estável.\nDurante a espera e a medida do ponto, ela pode mudar no máximo 2× isso (mínimo 1 %).': 'Maximum standard deviation of the frequency (last second, in % of it) to consider it stable.\nDuring the wait and the measurement of a point it may change at most 2× this (minimum 1 %).',
    'τ dos dois lock-ins durante a varredura manual (restaurado no fim). Cada ponto espera\n9τ depois que a frequência estabiliza e faz a média por 1τ.': 'τ of both lock-ins during the manual sweep (restored at the end). Each point waits\n9τ after the frequency settles and averages for 1τ.',
    '▶ Iniciar': '▶ Start',
    '⏹ Concluir': '⏹ Finish',
    'Começa uma varredura manual. Mude a frequência do chopper aos poucos; cada ponto\nespera 9τ e mede por 1τ. "Concluir" salva o CSV (DUPLO_freq_…_optica_…).': 'Starts a manual sweep. Change the chopper frequency gradually; each point\nwaits 9τ and measures for 1τ. "Finish" saves the CSV (DUPLO_freq_…_optica_…).',
    'Gravar ponto': 'Record point',
    'Mede um ponto na frequência atual agora, mesmo perto do último.': 'Measures a point at the current frequency now, even close to the last one.',
    'Varredura manual: ajuste o chopper; o ponto é gravado quando a frequência estabilizar.': 'Manual sweep: adjust the chopper; a point is recorded when the frequency settles.',
    'Já há um ponto sendo medido.': 'A point is already being measured.',
    'Ponto em andamento descartado.': 'Point in progress discarded.',
    'Varredura manual concluída sem pontos.': 'Manual sweep finished with no points.',
    ' pontos | esperando o PLL travar': ' points | waiting for the PLL to lock',
    ' pontos | f = ': ' points | f = ',
    'estável': 'stable',
    'variando': 'changing',
    ' | último: ': ' | last: ',
    'A frequência mudou (ou o PLL destravou) durante o ponto: descartado; esperando estabilizar.': 'The frequency changed (or the PLL unlocked) during the point: discarded; waiting for it to settle.',
    ': estabilizando (': ': settling (',
    ': medindo (': ': measuring (',
    'Varredura manual: sem dados do OPT101 ou do INMP441 (o microfone já está alinhado?).': 'Manual sweep: no OPT101 or INMP441 data (is the microphone aligned yet?).',
    'Ponto gravado: ': 'Point recorded: ',
    ' pontos).': ' points).',
    'Modulação óptica: use a varredura manual (o STM32 não muda a frequência do chopper).': 'Optical modulation: use the manual sweep (the STM32 does not change the chopper frequency).',
    'Modulação óptica: meça os pontos da ressonância na varredura manual.': 'Optical modulation: measure the resonance points in the manual sweep.',
    'Varra o chopper pela faixa da calibração e clique em Concluir (amostra ': 'Sweep the chopper over the calibration range and click Finish (sample ',
    'Fotoacústica, varredura manual: ': 'Photoacoustics, manual sweep: ',
    ' pontos': ' points',
    'Modulação óptica: a referência é o próprio OPT101 (a fase dele fica perto de −90° por construção; S e Δφ valem como na eletrônica).': 'Optical modulation: the reference is the OPT101 itself (its phase stays near −90° by construction; S and Δφ are valid as with electronic modulation).',
    'Sinal bruto do ADC (PA0, <span style="color:#000;">preto</span>) e referência do PLL óptico (<span style="color:#009600;">verde tracejado</span>, cos θ ≥ 0)': 'Raw ADC signal (PA0, <span style="color:#000;">black</span>) and optical PLL reference (<span style="color:#009600;">dashed green</span>, cos θ ≥ 0)',
    'Eletrônica': 'Electronic',
    'Óptica': 'Optical',
    '○ procurando': '○ searching',
    ' rms: ': ' rms: ',
    '\nMicrofone: aguardando o farol do STM32 (alinhamento com o OPT101).': '\nMicrophone: waiting for the STM32 beacon (alignment with the OPT101).',
    '\n\nFrequência detectada no OPT101 (média do último segundo), desvio padrão dela e\noscilação rms da fase da luz em relação ao PLL (● travado). O INMP441 usa a mesma referência\ndepois que o farol do STM32 alinha os dois fluxos (alguns segundos depois de conectar).': '\n\nFrequency detected in the OPT101 (mean of the last second), its standard deviation and\nrms phase wander of the light relative to the PLL (● locked). The INMP441 uses the same reference\nonce the STM32 beacon aligns both streams (a few seconds after connecting).',
    ', fase ±': ', phase ±',
    # τ adaptativo (2.3.0)
    'Último (': 'Last (',
    'alvo ': 'target ',
    'Agora (': 'Now (',
    'Fotoacústica: escolha uma varredura (Varredura ▸ ou Calibração ▸).': 'Photoacoustics: choose a sweep (Sweep ▸ or Calibration ▸).',
    'Flutuação de S = R_INMP441/R_OPT101 e de Δφ durante a medida de cada ponto: desvio-padrão\n(ou, se maior, a diferença entre a 1ª e a 2ª metade). Com τ adaptativo, é o que define o τ.\nVerde: dentro da Precisão; amarelo: até 2×; vermelho: acima.': 'Fluctuation of S = R_INMP441/R_OPT101 and of Δφ during the measurement of each point: standard deviation\n(or, if larger, the difference between the 1st and 2nd half). With adaptive τ, this is what sets τ.\nGreen: within the Precision; yellow: up to 2×; red: above.',
    'Último ponto (': 'Last point (',
    'Flutuação agora (': 'Fluctuation now (',
    '(alvo ': '(target ',
    'Flutuação de S = R_INMP441/R_OPT101 e de Δφ durante a medida de cada ponto: desvio-padrão\n(ou, se maior, a diferença entre a 1ª e a 2ª metade). Com τ adaptativo, é o que define o τ.': 'Fluctuation of S = R_INMP441/R_OPT101 and of Δφ during the measurement of each point: standard deviation\n(or, if larger, the difference between the 1st and 2nd half). With adaptive τ, this is what sets τ.',
    'τ adaptativo': 'Adaptive τ',
    'Ligado (padrão): o campo do quadro vira "τ max" (padrão 1 s): a varredura começa nele e o τ muda ao longo\ndela sem passar desse valor, exceto em baixa frequência: o τ nunca fica abaixo de ~3 períodos, então abaixo\nde ~3 Hz ele passa do τ max (3 s em 1 Hz).\nEm cada ponto o SOI mede a flutuação da saída dos lock-ins (desvio-padrão de S e de Δφ durante\na medida e a diferença entre a 1ª e a 2ª metade). Bem abaixo da Precisão, o τ do ponto seguinte diminui (a\nflutuação cai com 1/√τ), até ~3 períodos (mínimo 100 ms); acima de 2× a Precisão, o ponto é refeito com τ\nmaior (até o τ max). Cada ponto espera 7τ e faz a média por max(0.5 s, 2τ). Em alta frequência, com\nsinal limpo, o τ cai para ~0,1 s e o ponto leva ~2 s.\nDesligado: o campo volta a ser "τ", fixo na varredura toda; espera 9τ e média por 1τ (como antes).': 'On (default): the field of the box becomes "τ max" (default 1 s): the sweep starts there and τ changes along\nit without exceeding this value, except at low frequency: τ never goes below ~3 periods, so below\n~3 Hz it exceeds τ max (3 s at 1 Hz).\nAt each point SOI measures the fluctuation of the lock-in output (standard deviation of S and Δφ during\nthe measurement and the difference between the 1st and 2nd half). Well below the Precision, the τ of the next point decreases (the\nfluctuation falls as 1/√τ), down to ~3 periods (minimum 100 ms); above 2× the Precision, the point is measured again with a larger τ\n(up to τ max). Each point waits 7τ and averages for max(0.5 s, 2τ). At high frequency, with a\nclean signal, τ drops to ~0.1 s and a point takes ~2 s.\nOff: the field is "τ" again, fixed for the whole sweep; 9τ wait and 1τ average (as before).',
    'Flutuação aceitável da saída em cada ponto: S em %, Δφ na mesma fração em radianos\n(2 % = 1,15°; padrão 2 %). Menor = τ maior e varredura mais lenta.': 'Acceptable output fluctuation at each point: S in %, Δφ the same fraction in radians\n(2 % = 1.15°; default 2 %). Smaller = larger τ and slower sweep.',
    'τ max da varredura (τ adaptativo ligado): a varredura começa nele e o τ muda conforme a flutuação,\nsem passar desse valor (abaixo de 40 Hz, com "só f > 40 Hz", é o τ usado).\nÉ o mesmo τ do INMP441: mudar aqui muda lá e vice-versa.': 'τ max of the sweep (adaptive τ on): the sweep starts at it and τ changes according to the fluctuation,\nnever above this value (below 40 Hz, with "only f > 40 Hz", it is the τ used).\nIt is the same τ as the INMP441: changing it here changes it there and vice versa.',
    ' | último ponto: τ = ': ' | last point: τ = ',
    ': refazendo com τ maior</span>': ': measuring again with a larger τ</span>',
    'flutuação S ': 'fluctuation S ',
    ' pontos. τ adaptativo: do τ mínimo em todos os pontos ao τ max em todos.': ' points. Adaptive τ: from the minimum τ at every point to τ max at every point.',
    'Precisão:': 'Precision:',
    # Sinal x f / Sinal x PWM / Sinal x t (2.3.0)
    'Sinal x f (Hz)': 'Signal vs f (Hz)',
    'Sinal x PWM (%)': 'Signal vs PWM (%)',
    'Sinal x t (s)': 'Signal vs t (s)',
    'Sinal x f (Hz) ': 'Signal vs f (Hz) ',
    'Sinal x PWM (%) ': 'Signal vs PWM (%) ',
    'Sinal x t (s) ': 'Signal vs t (s) ',
    'Sinal x f (Hz) ▸': 'Signal vs f (Hz) ▸',
    'Sinal x PWM (%) ▸': 'Signal vs PWM (%) ▸',
    'Sinal x t (s) ▸': 'Signal vs t (s) ▸',
    'Fotoacústica: escolha uma medida (Sinal x f, Calibração, Sinal x PWM ou Sinal x t).':
        'Photoacoustics: choose a measurement (Signal vs f, Calibration, Signal vs PWM or Signal vs t).',
    'Varredura em frequência (calibrar e medir) e Refinar ressonância.':
        'Frequency sweep (calibrate and measure) and Refine resonance.',
    'Varredura casada em PWM: S e o OPT101 em função da potência do laser (linearidade).':
        'Matched PWM sweep: S and the OPT101 as a function of laser power (linearity).',
    'Monitora S, Δφ, OPT101 e microfone ao longo do tempo, com frequência e PWM fixos\n(deriva térmica, aquecimento da amostra/célula, estabilidade do laser).':
        'Monitors S, Δφ, OPT101 and microphone over time at fixed frequency and PWM\n(thermal drift, sample/cell heating, laser stability).',
    'Frequência:': 'Frequency:',
    'Ponto a cada:': 'Point every:',
    'Duração:': 'Duration:',
    '▶ Iniciar': '▶ Start',
    '⏹ Parar': '⏹ Stop',
    'Decorrido: ': 'Elapsed: ',
    'Restante: ': 'Remaining: ',
    'Sinal x t: ': 'Signal vs t: ',
    ' ponto(s)': ' point(s)',
    ' | último: S = ': ' | last: S = ',
    'Sinal x t concluído sem pontos.': 'Signal vs t finished without points.',
    'Sinal x t usa a modulação eletrônica (o STM32 fixa a frequência).': 'Signal vs t uses electronic modulation (the STM32 sets the frequency).',
    'Termine ou cancele a medida em andamento antes.': 'Finish or cancel the running measurement first.',
    'Sinal fotoacústico normalizado × tempo (INMP441 R / OPT101 R)': 'Normalized photoacoustic signal vs time (INMP441 R / OPT101 R)',
    'Diferença de fase INMP441 − OPT101 × tempo': 'Phase difference INMP441 − OPT101 vs time',
    'Tempo (s)': 'Time (s)',
    '<b>Sinal x t:</b> S variou ': '<b>Signal vs t:</b> S changed ',
    ' e Δφ ': ' and Δφ ',
    ' entre o início e o fim ': ' between start and end ',
    ' Deriva de S no último terço: ': ' Drift of S in the last third: ',
    ' Ajuste S(t) = A + B·e<sup>−t/T</sup>: T = ': ' Fit S(t) = A + B·e<sup>−t/T</sup>: T = ',
    ', S final estimado ': ', estimated final S ',
    ' no início).': ' at the start).',
    'τ dos dois lock-ins durante a medida (restaurado no fim). Use τ menor que o intervalo\nentre pontos para os pontos serem independentes.':
        'τ of both lock-ins during the measurement (restored at the end). Use τ shorter than the interval\nbetween points so that the points are independent.',
    'Cada ponto é a média (e o desvio-padrão, nas barras de erro) dos lock-ins neste intervalo.':
        'Each point is the mean (and the standard deviation, in the error bars) of the lock-ins over this interval.',
    'Duração da medida; 0 = até clicar em Parar. O CSV e o PNG são gravados no fim.':
        'Measurement duration; 0 = until you click Stop. The CSV and PNG are saved at the end.',
    'O laser começa a modular na frequência e no PWM escolhidos ao clicar em Iniciar. Os primeiros 7τ\n(assentamento dos lock-ins) são descartados; o tempo é contado desde o início (o aquecimento aparece).':
        'The laser starts modulating at the chosen frequency and PWM when you click Start. The first 7τ\n(lock-in settling) are discarded; time is counted from the start (heating shows up).',
    ' | lock-ins assentando (': ' | lock-ins settling (',
    'Barras de erro (±1 DP): ': 'Error bars (±1 SD): ',
    ' = calibração, <b>cinza</b> = esta medida.': ' = calibration, <b>gray</b> = this measurement.',
    'verde': 'green',
    # Baixa frequência (2.3.0)
    'só f > 40 Hz': 'only f > 40 Hz',
    'alto SNR em f < 40 Hz': 'high SNR at f < 40 Hz',
    'Varredura abaixo de 40 Hz': 'Sweep below 40 Hz',
    'Ligado (padrão): o τ adaptativo só vale acima de 40 Hz. Abaixo, o τ é pré-definido\n(o τ max do quadro; espera 7τ e média por 2τ), e acima de 40 Hz o\nadaptativo recomeça de 1 s. Motivo: abaixo de ~40 Hz o ruído é acústico, do\nambiente, lento; a flutuação medida no ponto subestima o erro e o τ adaptativo não converge.\nDesligado: τ adaptativo em todas as frequências.': 'On (default): adaptive τ only above 40 Hz. Below, τ is preset\n(the τ max of the box; wait 7τ and average 2τ), and above 40 Hz the\nadaptive τ restarts from 1 s. Reason: below ~40 Hz the noise is acoustic, from the\nroom, and slow; the fluctuation measured in the point underestimates the error and adaptive τ does not converge.\nOff: adaptive τ at all frequencies.',
    'Abaixo de 40 Hz o ruído acústico do ambiente é alto: cada ponto tem alguns % de\nincerteza (até ~10 % em 5–10 Hz com amostra de pouco sinal, como o alumínio). Use uma amostra\nque dê bastante sinal (ex.: inox) ou comece a varredura acima desse limite.': "Below 40 Hz the room's acoustic noise is high: each point has a few % of\nuncertainty (up to ~10 % at 5–10 Hz with a low-signal sample such as aluminium). Use a sample\nthat gives plenty of signal (e.g. stainless steel) or start the sweep above this limit.",
    'Aguardar warm-up': 'Wait for warm-up',
    'Permitir médias': 'Allow averaging',
    ' aviso(s) da medida (passe o mouse)': ' measurement warning(s) (hover to read)',
    'Mostrar barra de erro da calibração': 'Show calibration error bars',
    'Região não calibrada em vermelho': 'Uncalibrated region in red',
    'Barras verdes (±1 DP da calibração aplicada) atrás das barras cinza da medida.': 'Green bars (±1 SD of the applied calibration) behind the grey measurement bars.',
    'Fundo avermelhado nos gráficos de S e Δφ fora da faixa da calibração aplicada, e os\npontos dessa região em vermelho. Desligado: os pontos aparecem vazados, na cor normal.\nNos dois casos eles usam a correção da borda e ficam fora dos ajustes.': 'Reddish background in the S and Δφ plots outside the range of the applied calibration, and the\npoints in that region in red. Off: the points appear hollow, in the normal colour.\nIn both cases they use the edge correction and are left out of the fits.',
    '⚠ Calibração não aplicada ("Usar" desmarcado na linha de cima): os modelos só fazem sentido com o sinal calibrado. O ajuste é feito assim mesmo, sobre o sinal bruto.': '⚠ Calibration not applied ("Use" unchecked in the top row): the models only make sense with the calibrated signal. The fit is done anyway, on the raw signal.',
    '⚠ Calibração não aplicada (sinal sem normalizar pelo OPT101): os modelos só fazem sentido com o sinal calibrado. O ajuste é feito assim mesmo, sobre o sinal bruto.': '⚠ Calibration not applied (signal not normalized by the OPT101): the models only make sense with the calibrated signal. The fit is done anyway, on the raw signal.',
    'Com o τ adaptativo no τ max do quadro e a flutuação ainda acima da Precisão, em vez de subir o τ\no ponto faz mais medidas seguidas com o mesmo τ (até o número indicado) e grava a média de todas.\nAbaixo de 40 Hz (τ pré-definido) cada ponto faz sempre esse número de medidas.\nMotivo: acima de alguns segundos o que sobra é deriva lenta, que um τ maior não remove; médias de\nmedidas independentes reduzem o ruído (~1/√N) sem esperar o assentamento de um τ longo.': 'With adaptive τ at the τ max of the box and the fluctuation still above Precision, instead of raising τ\nthe point takes more consecutive measurements with the same τ (up to the number shown) and records their mean.\nBelow 40 Hz (preset τ) every point always takes this number of measurements.\nReason: beyond a few seconds what remains is slow drift, which a longer τ does not remove; averaging\nindependent measurements reduces noise (~1/√N) without waiting for a long τ to settle.',
    'Número máximo de medidas (com o mesmo τ) somadas num ponto.': 'Maximum number of measurements (same τ) averaged in one point.',
    'Warm-up cancelado pelo usuário.': 'Warm-up cancelled by the user.',
    'Aguarde o fim do warm-up em andamento (ou cancele-o).': 'Wait for the current warm-up to finish (or cancel it).',
    'Antes do 1º ponto, liga o laser (no PWM da medida) e espera o tempo indicado: depois que o laser\nliga, o sinal fotoacústico cai alguns % até a amostra e a célula aquecerem (campanha de 16-17/11:\n−14 % com constante de ~4,4 min a 10 Hz). Clicar no botão durante a espera cancela.': 'Before the first point, turns the laser on (at the measurement PWM) and waits for the given time: after the laser\nturns on, the photoacoustic signal drops a few % until the sample and the cell warm up (16-17 Nov campaign:\n−14 % with a ~4.4 min time constant at 10 Hz). Clicking the button while waiting cancels.',
    # Quadros de ajuste (2.3.0)
    'Ajuste': 'Fit',
    'Polinômio:': 'Polynomial:',
    'Grau 1 (reta)': 'Degree 1 (line)',
    'Grau 2': 'Degree 2',
    'Grau 3': 'Degree 3',
    'Os dois': 'Both',
    ' pontos insuficientes para grau ': ' not enough points for degree ',
    '; desvio máximo ': '; max deviation ',
    ' % do maior valor': ' % of the largest value',
    'INMP441 × OPT101: linearidade do fotoacústico com a luz (gráfico da esquerda).\nOPT101 × PWM: resposta do laser ao PWM (gráfico da direita).':
        'INMP441 × OPT101: linearity of the photoacoustic signal with light (left plot).\nOPT101 × PWM: laser response to PWM (right plot).',
    # Configurações (2.3.0)
    'Tensão no PA0 (V)': 'Voltage at PA0 (V)',
    'Max OPT101 output': 'Max OPT101 output',
    'Escala do osciloscópio fixa de 0 a 3,3 V': 'Oscilloscope scale fixed from 0 to 3.3 V',
    'Marcado: o eixo do osciloscópio do OPT101 vai sempre de 0 a 3,3 V (toda a faixa do ADC).\nDesmarcado (padrão): o eixo acompanha o sinal e a linha "Max OPT101 output"\nsó entra na vista quando o pico passa de 80 % do teto.': 'Checked: the OPT101 oscilloscope axis always goes from 0 to 3.3 V (the whole ADC range).\nUnchecked (default): the axis follows the signal and the "Max OPT101 output" line\nonly comes into view when the peak passes 80 % of the ceiling.',
    'OPT101 alimentado com 3,3 V: teto do sinal em 2,0 V (saturação do OPT101).': 'OPT101 powered with 3.3 V: signal ceiling at 2.0 V (OPT101 saturation).',
    'OPT101 alimentado com 5 V: teto do sinal em 3,3 V (limite do ADC).': 'OPT101 powered with 5 V: signal ceiling at 3.3 V (ADC limit).',
    '[Sinal baixo: nível médio &lt; 5 % do teto]': '[Low signal: mean level &lt; 5 % of the ceiling]',
    'A saída do OPT101 vai de ~7,5 mV até V<sub>s</sub> − 1,3 V ≈ <b>2,0 V</b>: nunca passa do limite do ADC do STM32 (3,3 V), então não precisa de proteção. Usa ~60 % da faixa do ADC. Linha "Max OPT101 output" em 2,0 V.': 'The OPT101 output goes from ~7.5 mV to V<sub>s</sub> − 1.3 V ≈ <b>2.0 V</b>: it never exceeds the STM32 ADC limit (3.3 V), so no protection is needed. Uses ~60 % of the ADC range. "Max OPT101 output" line at 2.0 V.',
    'A saída chega a ≈ <b>3,7 V</b>, acima do limite do ADC. Ajuste o ganho (resistor de realimentação) ou a luz para o pico ficar abaixo de ~2,9 V (vermelho a partir de 90 % = 3,0 V): usa quase toda a faixa do ADC. Linha "Max OPT101 output" em 3,3 V (limite do ADC, antes do OPT101 saturar).': 'The output reaches ≈ <b>3.7 V</b>, above the ADC limit. Adjust the gain (feedback resistor) or the light so the peak stays below ~2.9 V (red from 90 % = 3.0 V): uses almost the whole ADC range. "Max OPT101 output" line at 3.3 V (ADC limit, before the OPT101 saturates).',
    'Pico: ': 'Peak: ',
    '<b>[SATURAÇÃO DO OPT101]</b>': '<b>[OPT101 SATURATION]</b>',
    '<b>[Perto da saturação do OPT101]</b>': '<b>[Near OPT101 saturation]</b>',
    '<b>[Perto do limite do ADC]</b>': '<b>[Near the ADC limit]</b>',
    '⚙ Configurações': '⚙ Settings',
    'Trigger dos lock-ins (eletrônico pelo STM32 ou óptico pelo OPT101), alimentação do\nOPT101 (3,3 V ou 5 V), modo leve e outras opções.': 'Lock-in trigger (electronic from the STM32 or optical from the OPT101), OPT101\nsupply (3.3 V or 5 V), light mode and other options.',
    'Configurações': 'Settings',
    'Desempenho': 'Performance',
    'Modo leve (para computadores lentos)': 'Light mode (for slow computers)',
    'Desenha a tela 10 vezes por segundo (em vez de 25), com menos pontos no osciloscópio, e não processa o INMP441 enquanto você não está na aba dele nem em medida ou na Fotoacústica (ao voltar, o lock-in dele recomeça e leva ~3τ para estabilizar). Os dados medidos e salvos são os mesmos. Use se a interface engasgar ou houver perdas de USB.': 'Redraws the screen 10 times per second (instead of 25), with fewer points on the oscilloscope, and does not process the INMP441 unless you are on its tab or in a measurement or Photoacoustics (when you come back, its lock-in restarts and takes ~3τ to settle). Measured and saved data are the same. Use it if the interface stutters or USB losses appear.',
    'Trigger (referência dos lock-ins)': 'Trigger (lock-in reference)',
    'Eletrônico (STM32)': 'Electronic (STM32)',
    'Óptico (OPT101, chopper)': 'Optical (OPT101, chopper)',
    'Alimentação do OPT101': 'OPT101 supply',
    '3,3 V (padrão)': '3.3 V (default)',
    '⚠ Com 5 V o PA0 <b>precisa de proteção</b>: resistor de 1 kΩ em série entre a saída do OPT101 e o PA0 e diodo Schottky BAT54 do PA0 para os 3,3 V. Sem isso o STM32 pode queimar.': '⚠ With 5 V, PA0 <b>needs protection</b>: a 1 kΩ resistor in series between the OPT101 output and PA0, and a BAT54 Schottky diode from PA0 to 3.3 V. Without it the STM32 can burn out.',
    'Experimento': 'Experiment',
    'O STM32 modula o laser pelo PWM em PA8 na frequência do campo <b>Freq</b>, e o instante de cada borda vai junto com as amostras. É o modo normal, com o laser ligado ao driver do SOI.': 'The STM32 modulates the laser with the PWM on PA8 at the frequency in the <b>Freq</b> field, and the time of each edge travels with the samples. This is the normal mode, with the laser on the SOI driver.',
    'A luz é modulada fora do SOI (chopper, ventilador) e a fonte tem alimentação própria. O SOI acha a frequência no sinal do OPT101, que precisa ver a luz <b>já modulada</b>, e usa a fase dele como referência do OPT101 e do microfone. O STM32 fica com PWM 0 e só gera um "farol" de 1 Hz no bit de referência, que alinha o microfone ao OPT101: <b>não ligue nada em PA8</b>. A faixa de busca da frequência fica na aba OPT101; na aba Fotoacústica a varredura em frequência vira manual (você muda o chopper).': 'The light is modulated outside SOI (chopper, fan) and the source has its own supply. SOI finds the frequency in the OPT101 signal, which must see the light <b>after modulation</b>, and uses its phase as the reference for the OPT101 and the microphone. The STM32 stays at PWM 0 and only makes a 1 Hz "beacon" on the reference bit, which aligns the microphone with the OPT101: <b>connect nothing to PA8</b>. The frequency search range is in the OPT101 tab; in the Photoacoustics tab the frequency sweep becomes manual (you change the chopper).',
    'ZIP com os arquivos salvos nesta sessão e a calibração em uso.': 'ZIP with the files saved in this session and the calibration in use.',
    '<i>Termine ou cancele a varredura em andamento para trocar o trigger.</i>': '<i>Finish or cancel the running sweep to change the trigger.</i>',
    'Alimentação de 5 V': '5 V supply',
    'Com o OPT101 em 5 V a saída pode chegar a ~3,7 V, acima do limite do ADC do STM32 (3,3 V).\n\nA proteção do PA0 está instalada? (1 kΩ em série + diodo Schottky BAT54 do PA0 para 3,3 V)': 'With the OPT101 at 5 V the output can reach ~3.7 V, above the STM32 ADC limit (3.3 V).\n\nIs the PA0 protection installed? (1 kΩ in series + BAT54 Schottky diode from PA0 to 3.3 V)',
    # Medidas em Série (2.4.0)
    'Medidas em Série': 'Measurement Series',
    'Monte a série abaixo (ou abra um arquivo) e clique em Iniciar série.': 'Build the series below (or open a file) and click Start series.',
    'Abrir série...': 'Open series...',
    'Salvar como...': 'Save as...',
    'Nova': 'New',
    'Abrir série': 'Open series',
    'Salvar série': 'Save series',
    'Abre um arquivo .serie.txt (também a cópia gravada na pasta de uma série já rodada,\npara repetir a mesma medida).': 'Opens a .serie.txt file (also the copy saved in the folder of a series already run,\nto repeat the same measurement).',
    'Nome base:': 'Base name:',
    '= Amostra': '= Sample',
    'Início do nome dos arquivos: Nome base + "_" + nome da etapa.\nVazio = o nome da Amostra da barra de cima.': 'Start of the file names: Base name + "_" + step name.\nEmpty = the Sample name in the top bar.',
    'Começar às': 'Start at',
    'A série espera (com o laser parado) até este horário.\nSe o horário já passou hoje, começa amanhã.': 'The series waits (laser stopped) until this time.\nIf the time has already passed today, it starts tomorrow.',
    'hoje': 'today',
    'amanhã': 'tomorrow',
    'Repetir a série:': 'Repeat series:',
    'Roda a série inteira N vezes (arquivos com _ciclo1, _ciclo2, ...).': 'Runs the whole series N times (files with _ciclo1, _ciclo2, ...).',
    'Laser parado no fim': 'Laser stopped at the end',
    'No fim da série (ou ao parar), PWM 0.': 'At the end of the series (or when stopped), PWM 0.',
    'Nome da etapa': 'Step name',
    'Tipo': 'Type',
    'τ / Médias': 'τ / Averages',
    'Pontos / Intervalo': 'Points / Interval',
    'Repetir': 'Repeat',
    'Duração': 'Duration',
    'Estado': 'Status',
    '+ Varredura f': '+ Sweep f',
    '+ Sinal x t': '+ Signal vs t',
    '+ Pausa (laser parado)': '+ Pause (laser stopped)',
    '+ Aviso (espera o operador)': '+ Notice (waits for the operator)',
    'Duplicar': 'Duplicate',
    'Remover': 'Remove',
    'Varredura f': 'Sweep f',
    'Sinal x t': 'Signal vs t',
    'Pausa': 'Pause',
    'Aviso': 'Notice',
    'Etapa': 'Step',
    'Medida em andamento': 'Measurement in progress',
    '▶ Iniciar série': '▶ Start series',
    '⏸ Pausar após esta etapa': '⏸ Pause after this step',
    '▶ Continuar': '▶ Continue',
    '⏭ Pular etapa': '⏭ Skip step',
    '■ Parar (salva o já medido)': '■ Stop (saves what was measured)',
    'Encerra a etapa atual (salva o que já foi medido) e segue para a próxima.': 'Ends the current step (saves what was measured) and goes to the next one.',
    'Nome da etapa: entra no nome dos arquivos (Nome base + "_" + nome).': 'Step name: goes into the file names (Base name + "_" + name).',
    'Repetir:': 'Repeat:',
    'Repete esta etapa N vezes seguidas (arquivos com _rep1, _rep2, ...).': 'Repeats this step N times in a row (files with _rep1, _rep2, ...).',
    'f inicial:': 'start f:',
    'f final:': 'end f:',
    'Pontos (log):': 'Points (log):',
    'τ max:': 'τ max:',
    'Desliga o τ adaptativo: espera 9τ e faz a média por 1τ em cada ponto.\nCom o τ adaptativo, o τ do campo é o τ max.': 'Turns adaptive τ off: waits 9τ and averages for 1τ at each point.\nWith adaptive τ, the τ in the field is τ max.',
    'Warm-up:': 'Warm-up:',
    'Médias:': 'Averages:',
    'Antes da varredura, laser ligado (no PWM da etapa) por este tempo. 0 = sem warm-up.': 'Before the sweep, laser on (at the step PWM) for this time. 0 = no warm-up.',
    '"Permitir médias" do τ adaptativo: até N medidas por ponto (1 = desligado).': '"Allow averages" of adaptive τ: up to N measurements per point (1 = off).',
    'τ adaptativo também abaixo de 40 Hz': 'adaptive τ also below 40 Hz',
    'Laser parado (PWM 0) ao terminar a etapa': 'Laser stopped (PWM 0) when the step ends',
    'Frequências:': 'Frequencies:',
    'Uma frequência ou uma lista separada por ";" (ex.: 37; 113; 487): uma medida por\nfrequência. Use {f} no nome para a frequência entrar no nome do arquivo.': 'One frequency or a list separated by ";" (e.g. 37; 113; 487): one measurement per\nfrequency. Use {f} in the name to put the frequency in the file name.',
    'Antes da medida, laser ligado (na frequência e no PWM da etapa) por este tempo,\nsem gravar. 0 = a medida começa já (o aquecimento aparece no Sinal x t).': 'Before the measurement, laser on (at the step frequency and PWM) for this time,\nnot recorded. 0 = the measurement starts at once (the warm-up shows in Signal vs t).',
    'Laser parado (PWM 0), sem gravar: para a amostra esfriar. Para medir o fundo, use Sinal x t com PWM 0.': 'Laser stopped (PWM 0), not recorded: lets the sample cool down. To measure the background, use Signal vs t with PWM 0.',
    'Texto:': 'Text:',
    'A série para neste ponto, mostra o texto e espera o clique em Continuar (ex.: trocar a amostra). O laser fica como estava.': 'The series stops here, shows the text and waits for a click on Continue (e.g. to change the sample). The laser stays as it was.',
    '(série nova, não salva)': '(new series, not saved)',
    'espera': 'waits',
    'Desmarcada: a etapa fica na série, mas não roda.': 'Unchecked: the step stays in the series but does not run.',
    'em andamento': 'running',
    'esperando Continuar': 'waiting for Continue',
    'concluída': 'done',
    'na fila': 'queued',
    'pulada': 'skipped',
    'parada': 'stopped',
    'falhou': 'failed',
    'medidas/etapas · tempo estimado:': 'measurements/steps · estimated time:',
    'aviso(s) que esperam o operador': 'notice(s) waiting for the operator',
    '☑ = etapa incluída': '☑ = step included',
    'Pasta:': 'Folder:',
    'Aguardando o início às': 'Waiting to start at',
    'faltam': 'remaining',
    'laser parado': 'laser stopped',
    'medidas': 'measurements',
    'fim previsto às': 'expected end at',
    'Medida': 'Measurement',
    'clique em Continuar': 'click Continue',
    'Série pausada': 'Series paused',
    'próxima': 'next',
    'Clique em Continuar': 'Click Continue',
    'assentando': 'settling',
    'restante': 'remaining',
    'Série': 'Series',
    'decorridos': 'elapsed',
    'restantes': 'remaining',
    'Série concluída.': 'Series finished.',
    'Série parada pelo usuário.': 'Series stopped by the user.',
    'medidas concluídas em': 'measurements done in',
    'A série atual tem mudanças não salvas. Descartar?': 'The current series has unsaved changes. Discard?',
    'Série salva:': 'Series saved:',
    'Adicione etapas antes de iniciar.': 'Add steps before starting.',
    'A série não tem etapas marcadas.': 'The series has no checked steps.',
    'Termine ou cancele a medida em andamento antes de iniciar a série.': 'Finish or cancel the running measurement before starting the series.',
    'Medidas em série usam a modulação eletrônica: mude o trigger em Configurações.': 'Measurement series use electronic modulation: change the trigger in Settings.',
    'Medidas em série precisam do OPT101 no Modo Lock-In.': 'Measurement series need the OPT101 in Lock-In Mode.',
    'Não foi possível criar a pasta da série:': 'Could not create the series folder:',
    'Medidas em série:': 'Measurement series:',
    'Frequências: números separados por ";" (ex.: 37; 113; 487).': 'Frequencies: numbers separated by ";" (e.g. 37; 113; 487).',
    'Uma medida em série está em andamento. Parar a série (salvando o que já foi medido) e fechar?': 'A measurement series is running. Stop the series (saving what was measured) and close?',
    'Transiente': 'Transient',
    '+ Transiente (OPT101)': '+ Transient (OPT101)',
    'PWM (%):': 'PWM (%):',
    'Pulsos (média):': 'Pulses (average):',
    'Uma média a cada:': 'One average every:',
    'Ajuste:': 'Fit:',
    'sem ajuste': 'no fit',
    'Guardar os transientes individuais': 'Keep the individual transients',
    'contínuo': 'continuous',
    'média': 'average',
    'pulsos': 'pulses',
    'a cada': 'every',
    'médias de': 'averages of',
    'pulsos por medida': 'pulses per measurement',
    'cada média leva': 'each average takes',
    'no laser de': 'with the laser at',
    'Médias seguidas por': 'Back-to-back averages for',
    'a média é mais longa que o intervalo: as médias ficam seguidas': 'the average is longer than the interval: averages run back to back',
    'Pulsos somados em cada média (como "Pulsos" no modo Valor Médio da aba OPT101).': 'Pulses summed in each average (like "Pulses" in the OPT101 tab Mean Value mode).',
    'Uma média começa a cada intervalo (ex.: 64 pulsos a cada 60 s).\n0 = uma média atrás da outra. Se a média demorar mais que o intervalo, a próxima\ncomeça logo depois dela.': 'An average starts every interval (e.g. 64 pulses every 60 s).\n0 = averages back to back. If an average takes longer than the interval, the next one\nstarts right after it.',
    'Tempo total do acompanhamento.': 'Total monitoring time.',
    'Ajuste exponencial de cada média no laser ligado (t de 0 a meio período);\nτ, amplitude e R² vão para o arquivo _medias.csv.': 'Exponential fit of each average while the laser is on (t from 0 to half a period);\nτ, amplitude and R² go to the _medias.csv file.',
    'Grava também os N pulsos de cada média (pasta <arquivo>_individuais, um CSV por média).': 'Also saves the N pulses of each average (folder <file>_individuais, one CSV per average).',
    'Antes do acompanhamento, laser ligado (na frequência e no PWM) por este tempo, sem gravar.': 'Before monitoring, laser on (at the frequency and PWM) for this time, not recorded.',
    'Um PWM ou uma lista separada por ";" (ex.: 25; 50; 100): uma medida por potência.\nUse {pwm} no nome para o PWM entrar no nome do arquivo.': 'One PWM or a list separated by ";" (e.g. 25; 50; 100): one measurement per power.\nUse {pwm} in the name to put the PWM in the file name.',
    'Uma frequência ou uma lista separada por ";": uma medida por frequência ({f} no nome).': 'One frequency or a list separated by ";": one measurement per frequency ({f} in the name).',
    'PWM: números de 0 a 100 separados por ";" (ex.: 25; 50; 100).': 'PWM: numbers from 0 to 100 separated by ";" (e.g. 25; 50; 100).',
    'Transientes salvos:': 'Transients saved:',
    '＋ Configurar nova medida...': '＋ Configure new measurement...',
    'Editar...': 'Edit...',
    'Abre a janela de configuração: sensor, o que variar, tempo, repetições e médias.\nA medida entra depois da linha selecionada.': 'Opens the configuration window: sensor, what to vary, time, repetitions and averages.\nThe measurement goes after the selected row.',
    'Abre a medida selecionada na janela de configuração (ou dê um duplo clique na linha).': 'Opens the selected measurement in the configuration window (or double-click the row).',
    'Medida selecionada': 'Selected measurement',
    'Configurar medida': 'Configure measurement',
    'Configurar nova medida': 'Configure new measurement',
    'Editar medida': 'Edit measurement',
    'Sensor:': 'Sensor:',
    'Variar:': 'Vary:',
    'Parâmetros': 'Parameters',
    'Fotoacústica (OPT101 + INMP441)': 'Photoacoustics (OPT101 + INMP441)',
    'Frequência: varredura em f': 'Frequency: f sweep',
    'Tempo: Sinal x t (acompanhamento do sinal)': 'Time: Signal vs t (signal monitoring)',
    'PWM: varredura em potência (em breve)': 'PWM: power sweep (coming soon)',
    'Tempo: transientes (médias de pulsos)': 'Time: transients (pulse averages)',
    'Frequência: varredura (em breve)': 'Frequency: sweep (coming soon)',
    'PWM: varredura (em breve)': 'PWM: sweep (coming soon)',
    'Pausa / aviso': 'Pause / notice',
    'Pausa com o laser parado': 'Pause with the laser stopped',
    'Aviso: espera o operador': 'Notice: waits for the operator',
    'Varredura em frequência de fotoacústica: S = R_INMP441 / R_OPT101 e Δφ em cada frequência.': 'Photoacoustic frequency sweep: S = R_INMP441 / R_OPT101 and Δφ at each frequency.',
    'Acompanha S e Δφ no tempo com frequência e PWM fixos. Listas de frequências e de PWM: uma medida por combinação.': 'Follows S and Δφ in time at fixed frequency and PWM. Frequency and PWM lists: one measurement per combination.',
    'Modo Valor Médio do OPT101: uma média de N pulsos a cada intervalo, durante o tempo total. Listas de frequências e de PWM: uma medida por combinação.': 'OPT101 Mean Value mode: one average of N pulses every interval, for the total time. Frequency and PWM lists: one measurement per combination.',
    'Laser parado (PWM 0) pelo tempo escolhido, sem gravar.': 'Laser stopped (PWM 0) for the chosen time, not recorded.',
    'A série para, mostra o texto e espera o clique em Continuar.': 'The series stops, shows the text and waits for a click on Continue.',
    'Clique numa linha para ver os detalhes; duplo clique ou "Editar..." para mudar.': 'Click a row to see the details; double-click or "Edit..." to change it.',
    'INMP441 × PWM': 'INMP441 × PWM',
    'INMP441 × f': 'INMP441 × f',
    'OPT101 × PWM': 'OPT101 × PWM',
    'OPT101 × f': 'OPT101 × f',
    'Fotoacústica × PWM': 'Photoacoustics × PWM',
    'Frequência: varredura em f (lock-in)': 'Frequency: f sweep (lock-in)',
    'PWM: varredura em potência (lock-in)': 'PWM: power sweep (lock-in)',
    'PWM: varredura em potência': 'PWM: power sweep',
    '0 = média no tempo com os filtros atuais dos lock-ins.': '0 = time average with the current lock-in filters.',
    'Antes da varredura, laser ligado por este tempo, sem gravar': 'Before the sweep, laser on for this time, not recorded',
    'Passo linear, como no quadro "Sinal x PWM" de fotoacústica.': 'Linear step, as in the Photoacoustics "Signal x PWM" panel.',
    'Passo linear, como no quadro de varredura da aba. Os filtros (τ) são os que estiverem nos lock-ins da aba.': "Linear step, as in the tab's sweep panel. The filters (τ) are those set in the tab's lock-ins.",
    'Varredura em PWM da aba INMP441 (lock-in do microfone), frequência fixa.': 'PWM sweep of the INMP441 tab (microphone lock-in), fixed frequency.',
    'Varredura em PWM da aba OPT101 (lock-in do OPT101), frequência fixa.': 'PWM sweep of the OPT101 tab (OPT101 lock-in), fixed frequency.',
    'Varredura em PWM de fotoacústica (S e Δφ em cada PWM), frequência fixa. τ > 0 = integração longa.': 'Photoacoustic PWM sweep (S and Δφ at each PWM), fixed frequency. τ > 0 = long integration.',
    'Varredura em frequência da aba INMP441 (lock-in do microfone), passo linear, PWM fixo.': 'Frequency sweep of the INMP441 tab (microphone lock-in), linear step, fixed PWM.',
    'Varredura em frequência da aba OPT101 (lock-in do OPT101), passo linear, PWM fixo.': 'Frequency sweep of the OPT101 tab (OPT101 lock-in), linear step, fixed PWM.',
    '--passo precisa ser maior que 0': '--passo must be greater than 0',
    'τ dos filtros': 'filter τ',
    'Nome:': 'Name:',
    'medida(s) concluída(s) no gráfico': 'completed measurement(s) on the plot',
    'Tempo (ms)': 'Time (ms)',
    'Tempo (µs)': 'Time (µs)',
    'Tempo antes do instante atual (µs)': 'Time before the current instant (µs)',
    'Tempo desde o início do pulso (ms)': 'Time since the pulse start (ms)',
    'Tempo desde o início do pulso (µs)': 'Time since the pulse start (µs)',
    'PWM (%)': 'PWM (%)',
    'Tempo (min)': 'Time (min)',
    'Repetições: a varredura é feita N vezes seguidas (laser ligado entre elas; warm-up só antes da 1ª).\nCada repetição grava o CSV normal (_rep1, _rep2...) e no fim um CSV _mediana com a mediana ponto a ponto\ne a incerteza u = 1,25·DP/√N (colunas Incerteza_S_Pct e Incerteza_Fase_Graus). 1 = uma varredura só.\nEntre 40 e 200 Hz os erros são pontos isolados (sons do ambiente de alguns segundos), em frequências\ndiferentes a cada varredura: a mediana os descarta, e um τ maior não (campanha de ruído de 18/11).': 'Repetitions: the sweep runs N times in a row (laser on between them; warm-up only before the 1st).\nEach repetition saves the usual CSV (_rep1, _rep2...) and at the end a _mediana CSV with the point-by-point median\nand the uncertainty u = 1.25·SD/√N (columns Incerteza_S_Pct and Incerteza_Fase_Graus). 1 = a single sweep.\nBetween 40 and 200 Hz the errors are isolated points (room sounds lasting a few seconds), at different\nfrequencies in each sweep: the median rejects them, a longer τ does not (noise campaign, 2026-11-18).',
    'Acima de τ ≈ 4 s o S para de melhorar: o desvio de Allan para de cair após ~1 min de média\nem 113 Hz e ~3–4 min em 37 Hz (a deriva do aquecimento da célula passa a dominar). O tempo rende mais\nem repetições (mediana) do que em τ.': 'Above τ ≈ 4 s S stops improving: the Allan deviation stops falling after ~1 min of averaging\nat 113 Hz and ~3–4 min at 37 Hz (the cell warm-up drift takes over). Time is better spent on\nrepetitions (median) than on τ.',
    'Pontos a até 3 Hz de um múltiplo de 60 Hz pegam o fundo da rede (o OPT101 mostra\nfundo em 300 Hz; em 18/11 o ponto de 121,2 Hz batia com 120 Hz). Ligada (padrão): esses pontos vão para\nk·60 ± 4 Hz, do lado em que estavam, e ficam listados no cabeçalho do CSV.': 'Points within 3 Hz of a multiple of 60 Hz pick up the mains background (the OPT101 shows\nbackground at 300 Hz; on 2026-11-18 the 121.2 Hz point beat with 120 Hz). On (default): these points move to\nk·60 ± 4 Hz, on the side they were, and are listed in the CSV header.',
    'Nesta varredura nenhum ponto cai perto da rede.': 'No point of this sweep is close to the mains.',
    'Nesta varredura:': 'In this sweep:',
    'Repetições da varredura combinadas pela mediana ponto a ponto (CSV _mediana com a incerteza u).\n1 = uma varredura só. Diferente de "Repetir", que faz medidas separadas.': 'Sweep repetitions combined by the point-by-point median (_mediana CSV with the uncertainty u).\n1 = a single sweep. Different from "Repeat", which makes separate measurements.',
    'Troca as frequências perto da rede pelas sugeridas (k·60 ± 5 Hz).': 'Replaces the frequencies close to the mains by the suggested ones (k·60 ± 5 Hz).',
    'Troca pela frequência sugerida (k·60 ± 5 Hz).': 'Replaces it by the suggested frequency (k·60 ± 5 Hz).',
    'Repetições:': 'Repetitions:',
    'Repetições (mediana):': 'Repetitions (median):',
    'Evitar múltiplos de 60 Hz': 'Avoid multiples of 60 Hz',
    'Deslocar': 'Shift',
    'τ > 4 s não melhora: use repetições': 'τ > 4 s does not help: use repetitions',
    'perto de múltiplos de 60 Hz:': 'close to multiples of 60 Hz:',
    'está perto de': 'is close to',
    '(rede): use': '(mains): use',
    'Repetição': 'Repetition',
    'τ fixo: 4 s abaixo de 40 Hz (espera 7τ, média 3τ). τ > 4 s não melhora: use repetições.': 'Fixed τ: 4 s below 40 Hz (wait 7τ, average 3τ). τ > 4 s does not help: use repetitions.',
    '× med': '× med',
    'Descartar ruído do ambiente': 'Discard room noise',
    'Mostrar "Descartar trechos com som da sala" na varredura em frequência': 'Show "Discard stretches with room sounds" in the frequency sweep',
    'A cada 1 s o SOI compara o sinal do microfone nas frequências vizinhas (f ± 7 %) com o sinal em f; o segundo em que um som da sala sobe as vizinhas sai da média, e o ponto é refeito se mais de 30 % for descartado. Com τ = 1 s não trouxe ganho (testes de 18–19/11); pode valer com τ maior. Desligada, a caixa some da interface e o descarte fica desligado.': 'Every 1 s the SOI compares the microphone signal at the neighbouring frequencies (f ± 7 %) with the signal at f; the second in which a room sound raises the neighbours leaves the average, and the point is redone if more than 30 % is discarded. With τ = 1 s it brought no gain (tests of 2026-11-18/19); it may help with a longer τ. Off, the box disappears from the interface and the discard stays off.',
    'Varreduras': 'Sweeps',
    'Descartar trechos com som da sala': 'Discard stretches with room sounds',
    'A cada 1 s o SOI compara o sinal do INMP441 nas frequências vizinhas (f ± 7 %) com o sinal em f\n(q = vizinhas / f). Um som da sala (porta, voz, carro) sobe as vizinhas junto com o sinal: o segundo em que q\npassa de 2 × o q típico do ponto sai da média e, com mais de 30 % descartado, o ponto é medido\nde novo (até 2×). Campanha de 18/11 (tarde): o desvio caiu de 27 para 15 % em 37 Hz e de 14 para 7 % em\n113 Hz; acima de ~500 Hz quase nada é descartado. À noite (19/11) não ajudou. O CSV ganha as colunas\nRuido_vizinhas_q, Descartado_Pct e Refeito_ruido.': 'Every 1 s the SOI compares the INMP441 signal at the neighbouring frequencies (f ± 7 %) with the signal at f\n(q = neighbours / f). A room sound (door, voice, car) raises the neighbours together with the signal: the second in which q\nexceeds 2 × the typical q of the point leaves the average and, with more than 30 % discarded, the point is measured\nagain (up to 2×). Campaign of 2026-11-18 (afternoon): the deviation fell from 27 to 15 % at 37 Hz and from 14 to 7 % at\n113 Hz; above ~500 Hz almost nothing is discarded. At night (2026-11-19) it did not help. The CSV gets the columns\nRuido_vizinhas_q, Descartado_Pct and Refeito_ruido.',
    'Detectar ruídos de fundo (INMP441)': 'Detect background noise (INMP441)',
    'Detectar ruídos de fundo...': 'Detect background noise...',
    'Grava alguns segundos do INMP441 com o laser parado (PWM 0) e procura frequências com sinal acima do fundo, e as que se repetem nos harmônicos (ex.: ventoinha do laser em ~170 Hz). Rápido: uma gravação. Comparativo (como a calibração com duas amostras): grave sem a fonte de ruído e depois com ela; ficam os tons que sobem com a fonte. Os escolhidos vão para o campo "Evitar (Hz)" das varreduras.': 'Records a few seconds of the INMP441 with the laser stopped (PWM 0) and looks for frequencies with signal above the background, and for those that repeat in harmonics (e.g. the laser fan at ~170 Hz). Quick: one recording. Comparative (like the two-sample calibration): record without the noise source and then with it; the tones that rise with the source remain. The chosen ones go to the "Avoid (Hz)" field of the sweeps.',
    'Limiar:': 'Threshold:',
    'Tom = PSD acima do fundo (mediana móvel do espectro, ±20 Hz) por mais que isto.': 'Tone = PSD above the background (running median of the spectrum, ±20 Hz) by more than this.',
    'Comparativo: com a fonte ≥': 'Comparative: with the source ≥',
    '▶ Detectar (rápido)': '▶ Detect (quick)',
    '1. Gravar sem a fonte': '1. Record without the source',
    '2. Gravar com a fonte': '2. Record with the source',
    'sem a fonte': 'without the source',
    'espectro': 'spectrum',
    'fundo': 'background',
    'tons': 'tones',
    'Acima do fundo (dB)': 'Above background (dB)',
    'Série f0 (Hz)': 'Series f0 (Hz)',
    'Série inteira (k·f0, k ≤ 10)': 'Whole series (k·f0, k ≤ 10)',
    'Num tom que faz parte de uma série harmônica, envia todos os múltiplos k·f0 (k = 1 a 10, até 5 kHz), não só o tom escolhido.': 'For a tone that belongs to a harmonic series, sends all the multiples k·f0 (k = 1 to 10, up to 5 kHz), not just the chosen tone.',
    'Enviar para Evitar (Hz)': 'Send to Avoid (Hz)',
    'Acrescenta as frequências das linhas selecionadas (todas, se nenhuma estiver selecionada; a rede fica de fora) ao campo "Evitar (Hz)" da varredura em\nfrequência de fotoacústica. Pontos a até ±2 % delas (mínimo 3 Hz) saem da janela.': 'Adds the frequencies of the selected rows (all of them if none is selected; the mains is left out) to the "Avoid (Hz)" field of the Photoacoustics\nfrequency sweep. Points within ±2 % of them (at least 3 Hz) leave the window.',
    'Fechar': 'Close',
    'Gravação cancelada.': 'Recording cancelled.',
    'Sem áudio do INMP441: conecte o SOI ou ligue "Simular amostragem".': 'No INMP441 audio: connect the SOI or turn on "Simulate sampling".',
    'Há uma varredura ou warm-up em andamento: espere terminar.': 'A sweep or warm-up is running: wait for it to end.',
    'Parando o laser (PWM 0)...': 'Stopping the laser (PWM 0)...',
    'Gravando…': 'Recording…',
    'O áudio do INMP441 não chegou (placa conectada?).': 'The INMP441 audio did not arrive (is the board connected?).',
    'Gravado sem a fonte. Ligue a fonte de ruído e clique em "2. Gravar com a fonte".': 'Recorded without the source. Turn the noise source on and click "2. Record with the source".',
    'Salvo:': 'Saved:',
    'tom(ns) acima do fundo:': 'tone(s) above the background:',
    'Nenhum tom acima do fundo.': 'No tone above the background.',
    'rede (60 Hz)': 'mains (60 Hz)',
    'PWM fora de 100%': 'PWM not at 100%',
    'Modo Chopper: laser a 100 % (pode mudar para 0 ou 10 % no alinhamento); a frequência de excitação controla a ventoinha (f = pás × rpm / 60) e o OPT101 confere a frequência real.': 'Chopper mode: laser at 100 % (you can switch to 0 or 10 % for alignment); the excitation frequency controls the fan (f = blades × rpm / 60) and the OPT101 checks the real frequency.',
    'rotação desconhecida': 'unknown speed',
    'Varredura no modo Chopper': 'Sweep in Chopper mode',
    'Sem resposta em 30 s: pula o ponto e ajusta a faixa.': 'No answer in 30 s: skips the point and adjusts the range.',
    'Pular e ajustar a faixa': 'Skip and adjust the range',
    'Pular só o ponto': 'Skip the point only',
    'Medir assim': 'Measure anyway',
    'Parar e recalibrar': 'Stop and recalibrate',
    'A ventoinha não chegou perto de %g Hz em %.0f s (chegou a %s). A faixa calibrada pode ter mudado com a ventoinha aquecida.': 'The fan did not get close to %g Hz in %.0f s (it reached %s). The calibrated range may have changed as the fan warmed up.',
    'Faixa da ventoinha reduzida para %.1f a %.1f Hz só nesta varredura (a ventoinha não chegou a %g Hz).': 'Fan range adjusted to %.1f to %.1f Hz (the fan did not reach %g Hz).',
    'Ponto de %g Hz pulado: a ventoinha não chegou a ele.': 'Point at %g Hz skipped: the fan did not reach it.',
    'Modo Chopper: ponto de %g Hz pulado (a ventoinha não chegou a ele em %.0f s).': 'Chopper mode: point at %g Hz skipped (the fan did not reach it in %.0f s).',
    'Modo Chopper: ponto de %g Hz com o sinal do OPT101 em %.1f %% do de referência: a frequência medida pode não ser confiável.': 'Chopper mode: point at %g Hz with the OPT101 signal at %.1f %% of the reference: the measured frequency may not be reliable.',
    '⚠ Sinal do OPT101 muito fraco (%.1f %% do de referência) em %g Hz: a medida da frequência pode ficar comprometida. Confira o feixe e o alinhamento.': '⚠ OPT101 signal very weak (%.1f %% of the reference) at %g Hz: the frequency measurement may be compromised. Check the beam and alignment.',
    'Sinal do OPT101 muito fraco (%.1f %% do de referência): a frequência lida pode não ser confiável. Confira o feixe e o alinhamento.': 'OPT101 signal very weak (%.1f %% of the reference): the frequency reading may not be reliable. Check the beam and alignment.',
    'STM32': 'STM32',
    'STM32 não conectado.': 'STM32 not connected.',
    '(modo simulado)': '(simulated mode)',
    'STM32 conectado em %s. Lendo a versão do firmware…': 'STM32 connected on %s. Reading the firmware version…',
    'STM32 conectado em %s. Firmware: versão desconhecida (anterior à 2.7.1, não informa a versão); modelo não informado.': 'STM32 connected on %s. Firmware: unknown version (older than 2.7.1, does not report it); model not reported.',
    'Firmware <b>%s</b> · <b>%s</b> (flash %d KB, rev. 0x%04X) · porta %s': 'Firmware <b>%s</b> · <b>%s</b> (flash %d KB, rev. 0x%04X) · port %s',
    'Número de série do chip': 'Chip serial number',
    'Versão do firmware e modelo do STM32 em execução (lidos do próprio chip: DBGMCU IDCODE, tamanho da\nflash e número de série de 96 bits). Firmware anterior à 2.7.1 não informa a versão.': 'Firmware version and STM32 model running (read from the chip itself: DBGMCU IDCODE, flash size\nand 96-bit serial number). Firmware older than 2.7.1 does not report its version.',
    'Calibrando: marcha lenta (duty 0 %)…': 'Calibrating: idle speed (duty 0 %)…',
    'Marcha lenta: %.1f Hz.': 'Idle: %.1f Hz.',
    'Laser desligado (PWM 0): o OPT101 não vê luz modulada e não trava, e o microfone usa a fase do OPT101 como referência. A varredura não mediria nada.': 'Laser off (PWM 0): the OPT101 sees no modulated light and does not lock, and the microphone uses the OPT101 phase as its reference. The sweep would measure nothing.',
    'série': 'series',
    'série (fundamental)': 'series (fundamental)',
    'tom': 'tone',
    'nenhum': 'none',
    'Nada para enviar (a rede já é evitada pela caixa "Evitar múltiplos de 60 Hz").': 'Nothing to send (the mains is already avoided by the "Avoid multiples of 60 Hz" box).',
    'Evitar (Hz) agora:': 'Avoid (Hz) now:',
    'Essas frequências já estavam no campo Evitar (Hz).': 'These frequencies were already in the Avoid (Hz) field.',
    'Abre uma janela que grava alguns segundos do INMP441 com o laser parado e procura frequências com sinal\nacima do fundo e séries harmônicas (ex.: ventoinha do laser em ~170 Hz). Rápido ou comparativo (sem e com\na fonte de ruído). Os tons escolhidos vão para o campo "Evitar (Hz)" das varreduras de fotoacústica.': 'Opens a window that records a few seconds of the INMP441 with the laser stopped and looks for frequencies with\nsignal above the background and harmonic series (e.g. the laser fan at ~170 Hz). Quick or comparative (without\nand with the noise source). The chosen tones go to the "Avoid (Hz)" field of the photoacoustic sweeps.',
    'Detectar ruídos no warm-up': 'Detect noise during warm-up',
    'Marcada (padrão), a varredura exclui os ruídos detectados (faixa de ±2 %, mínimo ±3 Hz, em volta de cada\num), sem mudar o campo Faixas excluídas (Hz):\n- os da última detecção feita na janela "Detectar ruídos de fundo" (valem até a próxima detecção\n  ou até fechar a interface; não precisa clicar em "Enviar");\n- com "Aguardar warm-up", os do áudio do INMP441 durante a espera (os últimos 3 min, no máximo),\n  ignorando a frequência do laser e os harmônicos dela (±0,15 Hz); valem nessa varredura e nas repetições.\nTons de uma série harmônica entram com a série inteira (k·f0, k ≤ 10). A rede (60 Hz e múltiplos) entra\npelo que a detecção achou no INMP441 e no OPT101; sem detecção, todos os múltiplos de 60 Hz são excluídos.\nVão para o cabeçalho do CSV ("# Ruidos detectados = ..."). Desmarcada: nenhuma detecção é usada.': 'Ticked (default), the sweep excludes the detected noise (a band of ±2 %, at least ±3 Hz, around each\none), without changing the Excluded bands (Hz) field:\n- the noise from the last detection in the "Detect background noise" window (valid until the next detection\n  or until the interface is closed; no need to click "Send");\n- with "Wait for warm-up", the noise in the INMP441 audio during the wait (the last 3 min at most),\n  ignoring the laser frequency and its harmonics (±0.15 Hz); valid in that sweep and its repetitions.\nTones of a harmonic series enter with the whole series (k·f0, k ≤ 10). The mains (60 Hz and multiples) enters\nwith what the detection found in the INMP441 and in the OPT101; without detection, every multiple of 60 Hz is excluded.\nThey go to the CSV header ("# Ruidos detectados = ..."). Unticked: no detection is used.',
    'Frequências de fontes de ruído conhecidas (ex.: ventoinha do laser em ~170 Hz), separadas por ";", que\nficam sempre excluídas (o campo é salvo). Em volta de cada uma, ±2 % da frequência (mínimo ±3 Hz), nenhum\nponto é medido: um ponto que cairia nessa faixa vai para 1 Hz além da borda, do lado em que estava (a faixa\ncresce com a frequência: o harmônico k de uma fonte que varia δ varia k·δ), e fica listado no cabeçalho\ndo CSV. Os ruídos detectados (caixa ao lado) somam-se a estas sem mudar o campo. Vazio = nenhuma.\nRede: os múltiplos de 60 Hz achados pela detecção (INMP441 ou OPT101) são excluídos; sem nenhuma\ndetecção em uso, todos os múltiplos de 60 Hz são excluídos (k·60 ± 3 Hz), por segurança.': 'Frequencies of known noise sources (e.g. the laser fan at ~170 Hz), separated by ";", that are always\nexcluded (the field is saved). Around each one, ±2 % of the frequency (at least ±3 Hz), no point is\nmeasured: a point that would fall in that band moves 1 Hz beyond the edge, on the side it was on (the band\ngrows with frequency: harmonic k of a source that drifts by δ drifts by k·δ), and is listed in the CSV\nheader. The detected noise (box beside it) adds to these without changing the field. Empty = none.\nMains: the multiples of 60 Hz found by the detection (INMP441 or OPT101) are excluded; with no\ndetection in use, every multiple of 60 Hz is excluded (k·60 ± 3 Hz), for safety.',
    'Abre uma janela que grava alguns segundos do INMP441 e do OPT101 com o laser parado e procura frequências\ncom sinal acima do fundo e séries harmônicas (ex.: ventoinha do laser em ~170 Hz; no OPT101, a rede).\nRápido ou comparativo (sem e com a fonte de ruído). Os tons encontrados são excluídos das próximas\nvarreduras de fotoacústica (caixa "Excluir ruídos detectados").': 'Opens a window that records a few seconds of the INMP441 and the OPT101 with the laser stopped and looks for\nfrequencies with signal above the background and harmonic series (e.g. the laser fan at ~170 Hz; in the OPT101, the mains).\nQuick or comparative (without and with the noise source). The tones found are excluded from the next\nphotoacoustic sweeps ("Exclude detected noise" box).',
    'Grava alguns segundos do INMP441 e do OPT101 com o laser parado (PWM 0) e procura frequências com sinal acima do fundo, e as que se repetem nos harmônicos (ex.: ventoinha do laser em ~170 Hz); no OPT101, só os tons da rede (60 Hz e múltiplos). Rápido: uma gravação. Comparativo (como a calibração com duas amostras): grave sem a fonte de ruído e depois com ela; ficam os tons que sobem com a fonte. Os tons encontrados são excluídos das próximas varreduras de fotoacústica (caixa "Excluir ruídos detectados").': 'Records a few seconds of the INMP441 and the OPT101 with the laser stopped (PWM 0) and looks for frequencies with signal above the background, and those that repeat in the harmonics (e.g. the laser fan at ~170 Hz); in the OPT101, only the mains tones (60 Hz and multiples). Quick: one recording. Comparative (like the calibration with two samples): record without the noise source and then with it; the tones that rise with the source remain. The tones found are excluded from the next photoacoustic sweeps ("Exclude detected noise" box).',
    'Os tons desta detecção já são excluídos das próximas varreduras de fotoacústica, sem clicar aqui (caixa "Excluir ruídos detectados",\nmarcada por padrão; valem até a próxima detecção ou até fechar a interface).\nEste botão grava as frequências das linhas selecionadas (todas, se nenhuma estiver selecionada)\nno campo "Faixas excluídas (Hz)", que fica salvo e vale sempre. Nenhum ponto é medido a até ±2 % delas (mínimo 3 Hz).': 'The tones of this detection are already excluded from the next photoacoustic sweeps, without clicking here ("Exclude detected noise" box,\nticked by default; valid until the next detection or until the interface is closed).\nThis button writes the frequencies of the selected rows (all of them if none is selected)\nto the "Excluded bands (Hz)" field, which is saved and always applies. No point is measured within ±2 % of them (at least 3 Hz).',
    'Excluir ruídos detectados': 'Exclude detected noise',
    'faixas': 'bands',
    'Última detecção': 'Last detection',
    'Excluídas:': 'Excluded:',
    'Faixas excluídas (Hz):': 'Excluded bands (Hz):',
    'Faixas excluídas (Hz) agora:': 'Excluded bands (Hz) now:',
    'Essas frequências já estavam no campo Faixas excluídas (Hz).': 'These frequencies were already in the Excluded bands (Hz) field.',
    'Gravar em Faixas excluídas (Hz)': 'Write to Excluded bands (Hz)',
    'Nada para gravar.': 'Nothing to write.',
    'faixa(s) excluída(s) das próximas varreduras': 'band(s) excluded from the next sweeps',
    'Excluídas das próximas varreduras (caixa "Excluir ruídos detectados"):': 'Excluded from the next sweeps ("Exclude detected noise" box):',
    'rede (OPT101)': 'mains (OPT101)',
    'rede': 'mains',
    '(+ múltiplos de 60 Hz:': '(+ multiples of 60 Hz:',
    'ponto(s))': 'point(s))',
    'Nenhuma detecção de ruído em uso: os pontos perto de múltiplos de 60 Hz são\ndeslocados por segurança:': 'No noise detection in use: the points near multiples of 60 Hz are\nmoved for safety:',
    'Medida em curso: o Windows não vai suspender nem apagar a tela até ela terminar (não feche a tampa do notebook).': 'Measurement running: Windows will not sleep or turn the screen off until it ends (do not close the laptop lid).',
    'Com "Aguardar warm-up", o SOI analisa o áudio do INMP441 durante a espera (os últimos 3 min, no máximo),\ncomo em "Detectar ruídos de fundo" (aba INMP441), ignorando a frequência do laser e os harmônicos dela\n(±0,15 Hz: a frequência do laser é exata no relógio do microfone). Os tons e séries encontrados são\nevitados nessa varredura (e nas repetições), sem mudar o campo Evitar (Hz), e ficam no cabeçalho do CSV\n("# Ruidos detectados = ...").': 'With "Wait for warm-up", the SOI analyses the INMP441 audio during the wait (the last 3 min at most),\nas in "Detect background noise" (INMP441 tab), ignoring the laser frequency and its harmonics\n(±0.15 Hz: the laser frequency is exact in the microphone clock). The tones and series found are\navoided in that sweep (and its repetitions), without changing the Avoid (Hz) field, and go to the CSV header\n("# Ruidos detectados = ...").',
    'Ruídos detectados no warm-up:': 'Noise detected during warm-up:',
    'evitados nesta varredura:': 'avoided in this sweep:',
    'Ordem:': 'Order:',
    'Crescente': 'Ascending',
    'Decrescente': 'Descending',
    'Embaralhada': 'Shuffled',
    'Evitar (Hz):': 'Avoid (Hz):',
    'ex.: 170,7': 'e.g. 170.7',
    'Frequências de fontes de ruído conhecidas (ex.: ventoinha do laser em ~170 Hz), separadas por ";".\nPontos da varredura dentro da janela de uma delas, ±2 % da frequência (mínimo ±3 Hz), vão para 1 Hz além\nda borda, do lado em que estavam (a janela cresce com a frequência: o harmônico k de uma fonte que varia\nδ varia k·δ), e ficam listados no cabeçalho do CSV. Vazio = nenhuma.': 'Frequencies of known noise sources (e.g. the laser fan at ~170 Hz), separated by ";".\nSweep points inside the window of one of them, ±2 % of the frequency (at least ±3 Hz), move 1 Hz beyond\nthe edge, on the side they were on (the window grows with frequency: harmonic k of a source that drifts by\nδ drifts by k·δ), and are listed in the CSV header. Empty = none.',
    'Ordem em que as frequências são medidas. Crescente (padrão desde 26/11: com a célula nova a deriva entre\nvarreduras é ≤ 0,24 %). Com deriva lenta (aquecimento), crescente ou decrescente a transformam numa inclinação\nfalsa na curva; embaralhada usa uma nova ordem aleatória a cada repetição, e a deriva vira ruído que a\nmediana das repetições reduz. A semente fica no cabeçalho do CSV (a ordem pode ser refeita).\nOs CSV continuam em ordem de frequência, com as colunas Ordem_medida (posição em que o ponto foi medido)\ne Hora_ponto (fim do ponto).': 'Order in which the frequencies are measured. Ascending (default since 26/11: with the new cell the drift between\nsweeps is ≤ 0.24 %). With a slow drift (warm-up), ascending or descending turn it into a false slope\nin the curve; shuffled uses a new random order in each repetition, and the drift becomes noise that the\nmedian of the repetitions reduces. The seed goes in the CSV header (the order can be rebuilt).\nThe CSVs stay in frequency order, with the columns Ordem_medida (position in which the point was measured)\nand Hora_ponto (end of the point).',
    'Monitor de ruído pelas vizinhas: a cada 1 s o SOI mede, no INMP441 bruto, q = R nas frequências vizinhas\n(f ± 7 %) / R em f. Um som do ambiente (porta, voz, carro) aparece nas vizinhas junto com o\nsinal: o trecho da média com q > 2 × a mediana de q do ponto é descartado e, com mais de\n30 % descartado, a média do ponto é refeita (até 2×). Campanha de 18/11: o desvio\ncai de 27 para 15 % em 37 Hz e de 14 para 7 % em 113 Hz; acima de ~500 Hz quase nada é descartado.\nO CSV ganha as colunas Ruido_vizinhas_q, Descartado_Pct e Refeito_ruido (q ~ 3× o erro típico do ponto).': "Neighbour-frequency noise monitor: every 1 s the SOI measures, on the raw INMP441, q = R at the neighbouring\nfrequencies (f ± 7 %) / R at f. A room sound (door, voice, car) shows up at the neighbours together with the\nsignal: the part of the average with q > 2 × the point's median q is discarded and, with more than\n30 % discarded, the point's average is redone (up to 2×). Campaign of 2026-11-18: the deviation\ndrops from 27 to 15 % at 37 Hz and from 14 to 7 % at 113 Hz; above ~500 Hz almost nothing is discarded.\nThe CSV gets the columns Ruido_vizinhas_q, Descartado_Pct and Refeito_ruido (q ~ 3× the typical point error).",
}


# 2.5.0: painel lateral (seções), osciloscópio recolhível
EN.update({
    'Osciloscópio': 'Oscilloscope',
    'Lock-In e Valor Médio': 'Lock-In and Average',
    'Escala fixa (0 a 3,3 V)': 'Fixed scale (0 to 3.3 V)',
    'Osciloscópio (sinal bruto do ADC)': 'Oscilloscope (raw ADC signal)',
    'Mostra ou recolhe o osciloscópio (sinal bruto do ADC). A aquisição continua; o aviso de\n'
    'saturação continua na linha de status acima.':
        'Shows or collapses the oscilloscope (raw ADC signal). Acquisition goes on; the\n'
        'saturation warning stays in the status line above.',
    'Espectro do sinal bruto do ADC (ao lado do gráfico do lock-in).':
        'Spectrum of the raw ADC signal (next to the lock-in plot).',
    'Calibração': 'Calibration',
    'Calibração do microfone com duas amostras (A e B) de materiais diferentes.':
        'Microphone calibration with two samples (A and B) of different materials.',
    'Excitação': 'Excitation',
    'Experimento': 'Experiment',
})
EN.update({
    'τ fixo: espera 9τ, média 1τ em toda a faixa. τ > 4 s não melhora: use repetições.':
        'Fixed τ: wait 9τ, average 1τ over the whole range. τ > 4 s does not help: use repetitions.',
    'τ max da varredura (τ adaptativo ligado): a varredura começa nele e o τ muda conforme a flutuação,\nsem passar desse valor.\nÉ o mesmo τ do INMP441: mudar aqui muda lá e vice-versa.':
        'τ max of the sweep (adaptive τ on): the sweep starts at it and τ changes according to the fluctuation,\nnever above this value.\nIt is the same τ as the INMP441: changing it here changes it there and vice versa.',
})
EN.update({
    'Sem áudio do INMP441: conecte o SOI (sem ele, a interface simula).':
        'No INMP441 audio: connect the SOI (without it, the interface simulates).',
})
EN.update({'S calibrado': 'Calibrated S'})


# 2.5.1: varreduras da aba OPT101 no padrão do Modo Duplo
EN.update({
    'Ordem em que as frequências são medidas. Crescente (padrão). Com deriva lenta (aquecimento), crescente ou\ndecrescente a transformam numa inclinação falsa na curva; embaralhada usa uma nova ordem aleatória a cada\nrepetição, e a deriva vira ruído que a mediana das repetições reduz. A semente fica no cabeçalho do CSV.':
        'Order in which the frequencies are measured. Ascending (default). With slow drift (heating), ascending or\ndescending turns it into a false slope in the curve; shuffled uses a new random order at each\nrepetition, and the drift becomes noise that the median of the repetitions reduces. The seed is in the CSV header.',
    'Ligado (padrão): o campo vira "τ max" (padrão 1 s): a varredura começa nele e o τ muda ao longo dela sem\npassar desse valor, exceto em baixa frequência: o τ nunca fica abaixo de ~3 períodos (3 s em 1 Hz).\nEm cada ponto o SOI mede a flutuação de R do OPT101 (desvio-padrão e diferença entre a 1ª e a 2ª metade da\nmédia). Bem abaixo da Precisão, o τ do ponto seguinte diminui (a flutuação cai com 1/√τ), até ~3 períodos\n(mínimo 100 ms); acima de 2× a Precisão, o ponto é refeito com τ maior (até o τ max). Cada ponto espera 7τ e\nfaz a média por max(0.5 s, 2τ).\nDesligado: o campo volta a ser "τ", fixo na varredura toda; espera 9τ e média por 1τ.':
        'On (default): the field becomes "τ max" (default 1 s): the sweep starts at it and τ changes along the sweep without\nexceeding that value, except at low frequency: τ never goes below ~3 periods (3 s at 1 Hz).\nAt each point the SOI measures the fluctuation of the OPT101 R (standard deviation and the difference between the 1st and 2nd half of the\naverage). Well below the Precision, the τ of the next point decreases (fluctuation falls as 1/√τ), down to ~3 periods\n(minimum 100 ms); above 2× the Precision, the point is redone with a larger τ (up to τ max). Each point waits 7τ and\naverages for max(0.5 s, 2τ).\nOff: the field goes back to "τ", fixed for the whole sweep; waits 9τ and averages for 1τ.',
    'Flutuação aceitável de R do OPT101 em cada ponto (padrão 2 %). Menor = τ maior e\nvarredura mais lenta.':
        'Acceptable fluctuation of the OPT101 R at each point (default 2 %). Smaller = larger τ and\nslower sweep.',
    'Repetições: a varredura é feita N vezes seguidas (laser ligado entre elas; warm-up só antes da 1ª).\nCada repetição grava o CSV normal (_rep1, _rep2...) e no fim um CSV _mediana com a mediana ponto a ponto\ne a incerteza u = 1,25·DP/√N. 1 = uma varredura só.':
        'Repetitions: the sweep is run N times in a row (laser on between them; warm-up only before the 1st).\nEach repetition saves the normal CSV (_rep1, _rep2...) and, at the end, a _mediana CSV with the point-by-point median\nand the uncertainty u = 1.25·SD/√N. 1 = a single sweep.',
    'Frequências de fontes de ruído conhecidas (ex.: ventoinha do laser em ~170 Hz), separadas por ";", que\nficam sempre excluídas. Em volta de cada uma, ±2 % da frequência (mínimo ±3 Hz), nenhum ponto é medido: um\nponto que cairia nessa faixa vai para 1 Hz além da borda, e fica listado no cabeçalho do CSV. Os múltiplos\nde 60 Hz também são deslocados (k·60 ± 3 Hz). Vazio = só a rede.':
        'Frequencies of known noise sources (e.g. the laser fan at ~170 Hz), separated by ";", which\nare always excluded. Around each one, ±2 % of the frequency (at least ±3 Hz), no point is measured: a\npoint that would fall in that band goes 1 Hz beyond the edge, and is listed in the CSV header. Multiples\nof 60 Hz are also moved (k·60 ± 3 Hz). Empty = mains only.',
    'Início da varredura em PWM: qualquer valor de 0 a 100 % (padrão 40 %; o laser só emite acima de ~18 %).':
        'Start of the PWM sweep: any value from 0 to 100 % (default 40 %; the laser only emits above ~18 %).',
    'τ do lock-in do OPT101 durante a medida (restaurado no fim). Use τ menor que o intervalo\nentre pontos para os pontos serem independentes.':
        'τ of the OPT101 lock-in during the measurement (restored at the end). Use a τ smaller than the interval\nbetween points so the points are independent.',
    'Cada ponto é a média (e o desvio-padrão, nas barras de erro) do lock-in neste intervalo.':
        'Each point is the average (and the standard deviation, in the error bars) of the lock-in in this interval.',
    'Duração da medida; 0 = até clicar em Parar. O CSV e o PNG são gravados no fim.':
        'Duration of the measurement; 0 = until you click Stop. The CSV and PNG are saved at the end.',
    'O laser começa a modular na frequência e no PWM escolhidos ao clicar em Iniciar. Os\nprimeiros 7τ (assentamento do lock-in) são descartados; o tempo é contado desde o\ninício (o aquecimento aparece). Requer o Modo Lock-In.':
        'The laser starts modulating at the chosen frequency and PWM when you click Start. The first 7τ\n(lock-in settling) are discarded; time is counted from the start (the heating shows).\nRequires Lock-In Mode.',
    'τ max da varredura (τ adaptativo ligado): a varredura começa nele e o τ muda conforme a flutuação,\nsem passar desse valor.':
        'τ max of the sweep (adaptive τ on): the sweep starts at it and τ changes with the fluctuation,\nnot exceeding that value.',
    'τ do lock-in do OPT101 durante a varredura: espera 9τ e faz a média por 1τ em cada ponto.':
        'τ of the OPT101 lock-in during the sweep: waits 9τ and averages for 1τ at each point.',
    'O Sinal x t precisa do OPT101 no Modo Lock-In.':
        'Signal vs t needs the OPT101 in Lock-In Mode.',
    'Sinal x t usa a modulação eletrônica (o STM32 fixa a frequência).':
        'Signal vs t uses electronic modulation (the STM32 fixes the frequency).',
    'A varredura de fotoacústica está em andamento.':
        'The photoacoustic sweep is in progress.',
    'Até clicar em Parar': 'Until you click Stop',
    'Exponencial (A + B·e^(−t/T))': 'Exponential (A + B·e^(−t/T))',
    ': refazendo com τ maior': ': redoing with a larger τ',
    'flutuação R ': 'fluctuation R ',
    ', fase ': ', phase ',
    ', deriva ': ', drift ',
    ' | último: τ = ': ' | last: τ = ',
    ' repetições': ' repetitions',
    'Varredura concluída (mediana de ': 'Sweep finished (median of ',
    'Sinal x t OPT101: ': 'Signal vs t OPT101: ',
    ' | lock-in assentando (': ' | lock-in settling (',
    'Sinal x t concluído: ': 'Signal vs t finished: ',
    'Varredura concluída: ': 'Sweep finished: ',
    'Duração: ': 'Duration: ',
    'Sinal x t (OPT101): ': 'Signal vs t (OPT101): ',
})
EN.update({
    'Sinal x t INMP441: ': 'Signal vs t INMP441: ',
    'Sinal x t (INMP441): ': 'Signal vs t (INMP441): ',
    'Varreduras e desempenho': 'Sweeps and performance',
    'Modo leve (computadores lentos)': 'Light mode (slow computers)',
    'Mostrar "Descartar trechos com som da sala"': 'Show "Discard stretches with room sounds"',
    'Passe o mouse sobre uma opção para ver os detalhes.': 'Hover over an option to see the details.',
    '⚠ Com 5 V o PA0 <b>precisa de proteção</b>: 1 kΩ em série + Schottky BAT54 para 3,3 V. Sem isso o STM32 pode queimar.':
        '⚠ With 5 V, PA0 <b>needs protection</b>: 1 kΩ in series + BAT54 Schottky to 3.3 V. Without it the STM32 may burn out.',
    '5 V': '5 V',
})

EN.update({
    'Ventoinha (PWM em PA2, tacômetro em PA1)':
        'Fan (PWM on PA2, tachometer on PA1)',
    'Parada':
        'Stopped',
    'Duty (%)':
        'Duty (%)',
    'Velocidade (rpm)':
        'Speed (rpm)',
    'Aplicar':
        'Apply',
    'Parada: duty 0 %.\nDuty (%): PWM da ventoinha em malha aberta (0 a 100 %).\nVelocidade (rpm): malha fechada; o STM32 ajusta o duty para manter a velocidade pedida,\nmedida pelo tacômetro (2 pulsos por volta). A frequência do chopper é pás × rpm / 60.':
        'Stopped: duty 0 %.\nDuty (%): fan PWM in open loop (0 to 100 %).\nSpeed (rpm): closed loop; the STM32 adjusts the duty to hold the requested speed,\nmeasured by the tachometer (2 pulses per revolution). The chopper frequency is blades × rpm / 60.',
    'Envia o pedido ao STM32 (firmware 2.6.0 ou mais novo). Só depois do primeiro pedido o STM32\npassa a informar a velocidade medida.':
        'Sends the request to the STM32 (firmware 2.6.0 or newer). The STM32 only reports the measured\nspeed after the first request.',
    'Velocidade medida pelo tacômetro e duty atual. "--" = sem informação do STM32 ainda.':
        'Speed measured by the tachometer and current duty. "--" = no information from the STM32 yet.',
    'Tacômetro: coletor aberto, pull-up de 10 kΩ para 3,3 V (nunca 12 V). PWM: ~330 Ω em série e GND comum com os 12 V da ventoinha.':
        'Tachometer: open collector, 10 kΩ pull-up to 3.3 V (never 12 V). PWM: ~330 Ω in series and common GND with the fan 12 V.',
    'Medido: -- rpm':
        'Measured: -- rpm',
    'Medido: ':
        'Measured: ',
    ' rpm · duty ':
        ' rpm · duty ',
    ' · alvo ':
        ' · target ',
    ' rpm':
        ' rpm',
})

EN.update({
    'Modulação da luz':
        'Light modulation',
    'Laser (PWM direta)':
        'Laser (direct PWM)',
    'Chopper (PWM mecânico)':
        'Chopper (mechanical PWM)',
    'Externo (aferido pelo OPT101)':
        'External (measured by the OPT101)',
    'Pás do chopper:':
        'Chopper blades:',
    'Número de pás da ventoinha usada como chopper (a atual tem 7): f = pás × rpm / 60.':
        'Number of blades of the fan used as chopper (the current one has 7): f = blades × rpm / 60.',
    '<i>Termine ou cancele a varredura para trocar a modulação.</i>':
        '<i>Finish or cancel the sweep to change the modulation.</i>',
    'Use a aba Fotoacústica (varredura manual) nos modos Chopper e Externo.':
        'Use the Photoacoustics tab (manual sweep) in Chopper and External modes.',
    'No modo Chopper a ventoinha é controlada pelo campo Freq (rpm = f × 60 / pás).':
        'In Chopper mode the fan is controlled by the Freq field (rpm = f × 60 / blades).',
    'Modo Chopper: frequência da modulação da luz. O STM32 ajusta a ventoinha para ela (rpm = f × 60 / pás); o OPT101 mostra a frequência real.':
        'Chopper mode: light modulation frequency. The STM32 sets the fan for it (rpm = f × 60 / blades); the OPT101 shows the real frequency.',
    'Modo Chopper: laser a 100 %; a frequência de excitação controla a ventoinha (f = pás × rpm / 60) e o OPT101 confere a frequência real.':
        'Chopper mode: laser at 100 %; the excitation frequency controls the fan (f = blades × rpm / 60) and the OPT101 checks the real frequency.',
    'Modulação externa: procurando a frequência no sinal do OPT101. O STM32 fica com PWM 0 (farol de 1 Hz só no bit de referência).':
        'External modulation: looking for the frequency in the OPT101 signal. The STM32 stays at PWM 0 (1 Hz beacon only on the reference bit).',
    '⚠ alvo ':
        '⚠ target ',
    '✓ alvo ':
        '✓ target ',
    '\nVentoinha: ':
        '\nFan: ',
    ' rpm medidos pelo tacômetro = ':
        ' rpm measured by the tachometer = ',
    ' pás (duty ':
        ' blades (duty ',
    ' Hz)</span>':
        ' Hz)</span>',
    ' <span style="color:#707070;">(alvo ':
        ' <span style="color:#707070;">(target ',
    'O STM32 modula o laser pelo PWM em PA8 na frequência do campo Freq, e o instante de cada borda\nvai junto com as amostras. É o modo normal, com o laser ligado ao driver do SOI. A ventoinha\n(abaixo) fica por sua conta: desligue-a se não for usar.':
        'The STM32 modulates the laser through the PWM on PA8 at the Freq field frequency, and the instant of each edge\ntravels with the samples. This is the normal mode, with the laser connected to the SOI driver. The fan\n(below) is up to you: turn it off if you will not use it.',
    'O laser fica a 100 % (PA8) e a ventoinha de 4 fios (PA2, PWM de 25 kHz; tacômetro em PA1) modula a luz:\no campo Freq passa a controlar a ventoinha (rpm = f × 60 / pás). O STM32 só gera um "farol" de 1 Hz no\nbit de referência para alinhar o microfone ao OPT101, sem recortar o laser. A frequência real é medida\nno sinal do OPT101 (que precisa ver a luz modulada) e comparada com a pedida. A varredura em\nfrequência de fotoacústica é automática: calibre a ventoinha antes.':
        'The laser stays at 100 % (PA8) and the 4-wire fan (PA2, 25 kHz PWM; tachometer on PA1) modulates the light:\nthe Freq field now controls the fan (rpm = f × 60 / blades). The STM32 only generates a 1 Hz "beacon" on the\nreference bit to align the microphone with the OPT101, without gating the laser. The real frequency is measured\nin the OPT101 signal (which must see the modulated light) and compared with the requested one. The Photoacoustics\nfrequency sweep is automatic: calibrate the fan first.',
    'Laser (PWM direta): o STM32 modula o laser (PWM em PA8) na frequência escolhida e dá a referência dos lock-ins.\nChopper (PWM mecânico): o laser fica a 100 % e o STM32 gira a ventoinha (PA2, 25 kHz) para que as pás\nmodulem a luz na frequência escolhida (f = pás × rpm / 60); o OPT101 confere a frequência real.\nExterno (aferido pelo OPT101): algo fora do SOI modula a luz; o SOI acha a frequência no sinal do OPT101\ne usa a fase dele como referência dos dois lock-ins; o STM32 fica com PWM 0 e só gera um "farol" de 1 Hz.\nVale para as três abas; na aba Fotoacústica a varredura em frequência é automática no Chopper e vira manual no Externo.':
        'Laser (direct PWM): the STM32 modulates the laser (PWM on PA8) at the chosen frequency and provides the lock-in reference.\nChopper (mechanical PWM): the laser stays at 100 % and the STM32 spins the fan (PA2, 25 kHz) so that the blades\nmodulate the light at the chosen frequency (f = blades × rpm / 60); the OPT101 checks the real frequency.\nExternal (measured by the OPT101): something outside the SOI modulates the light; the SOI finds the frequency in the OPT101 signal\nand uses its phase as the reference of both lock-ins; the STM32 stays at PWM 0 and only generates a 1 Hz "beacon".\nApplies to the three tabs; in the Photoacoustics tab the frequency sweep is automatic in Chopper mode and becomes manual in External mode.',
})

EN.update({
    'Calibrar ventoinha':
        'Calibrate fan',
    '⏹ Cancelar calibração':
        '⏹ Cancel calibration',
    'Faixa da ventoinha: <b>%.1f a %.1f Hz</b> (%.0f a %.0f rpm)':
        'Fan range: <b>%.1f to %.1f Hz</b> (%.0f to %.0f rpm)',
    'Faixa da ventoinha: não calibrada':
        'Fan range: not calibrated',
    '<span style="color:#b05000;">Faixa da ventoinha: não calibrada</span>':
        '<span style="color:#b05000;">Fan range: not calibrated</span>',
    'Faixa da ventoinha: não definida':
        'Fan range: not set',
    'Faixa: %.1f a %.1f Hz com %d pás':
        'Range: %.1f to %.1f Hz with %d blades',
    'Faixa manual:':
        'Manual range:',
    'livre':
        'free',
    'Calibrando: ventoinha a 100 % (máximo)…':
        'Calibrating: fan at 100 % (maximum)…',
    'Calibrando: procurando a rotação mínima estável (%.0f %%)…':
        'Calibrating: looking for the minimum stable speed (%.0f %%)…',
    'Calibrando: mínimo estável (%.0f %%)…':
        'Calibrating: minimum stable speed (%.0f %%)…',
    'Calibrando: máximo (%.0f %%)…':
        'Calibrating: maximum (%.0f %%)…',
    'Calibrando: rotação alta instável, tentando %.0f %%…':
        'Calibrating: unstable high speed, trying %.0f %%…',
    'Calibrando a ventoinha: máximo, mínimo estável e as duas pontas da faixa (~1 a 2 min).':
        'Calibrating the fan: maximum, minimum stable speed and the two ends of the range (~1 to 2 min).',
    'Calibração da ventoinha cancelada.':
        'Fan calibration cancelled.',
    'Calibração da ventoinha: o STM32 não informa a rotação (firmware 2.7.0 ou mais novo, tacômetro ligado em PA1?).':
        'Fan calibration: the STM32 does not report the speed (firmware 2.7.0 or newer, tachometer connected to PA1?).',
    'Calibração da ventoinha: sem rotação a 100 % (ventoinha desligada ou tacômetro desconectado).':
        'Fan calibration: no rotation at 100 % (fan off or tachometer disconnected).',
    'Calibração da ventoinha: rotação instável já com %.0f %% (desvio %.0f %%). Defina a faixa manualmente.':
        'Fan calibration: unstable speed already at %.0f %% (deviation %.0f %%). Set the range manually.',
    'Calibração da ventoinha: faixa estreita demais (%.0f a %.0f rpm). Defina a faixa manualmente.':
        'Fan calibration: range too narrow (%.0f to %.0f rpm). Set the range manually.',
    'Ventoinha calibrada: %.1f a %.1f Hz (%.0f a %.0f rpm; duty %.0f a %.0f %%). Os limites da varredura passaram para essa faixa.':
        'Fan calibrated: %.1f to %.1f Hz (%.0f to %.0f rpm; duty %.0f to %.0f %%). The sweep limits were set to this range.',
    'Escolha o modo Chopper em Configurações para calibrar a ventoinha.':
        'Choose Chopper mode in Settings to calibrate the fan.',
    'Termine ou cancele a varredura antes de calibrar a ventoinha.':
        'Finish or cancel the sweep before calibrating the fan.',
    'Sem STM32 conectado.':
        'No STM32 connected.',
    'Termine a calibração da ventoinha antes de varrer.':
        'Finish the fan calibration before sweeping.',
    'Calibre a ventoinha (botão em Excitação ou em Configurações) antes da varredura.':
        'Calibrate the fan (button in Excitation or in Settings) before the sweep.',
    'No modo Chopper o laser fica a 100 %: só a varredura em frequência está disponível.':
        'In Chopper mode the laser stays at 100 %: only the frequency sweep is available.',
    'Nenhuma frequência da varredura cai na faixa da ventoinha':
        'No sweep frequency falls inside the fan range',
    ' | esperando a ventoinha e o OPT101 chegarem a ':
        ' | waiting for the fan and the OPT101 to reach ',
    ' s: o ponto é medido assim mesmo (confira a ventoinha).':
        ' s: the point is measured anyway (check the fan).',
    ' Hz fora da faixa da ventoinha (':
        ' Hz outside the fan range (',
    'Use a aba Fotoacústica (varredura automática no Chopper, manual no Externo).':
        'Use the Photoacoustics tab (automatic sweep in Chopper, manual in External).',
    'Deixa a ventoinha no máximo e depois desce o duty para achar a rotação mínima estável; a faixa vai do\nduty mínimo estável (tacômetro) ao máximo, e limita a frequência e as varreduras.\nA faixa também pode ser digitada em Configurações.':
        'Holds the fan at maximum and then lowers the duty to find the minimum stable speed; the range goes\nfrom the minimum stable duty (tachometer) to the maximum, and limits the frequency and the sweeps.\nThe range can also be typed in Settings.',
    'Faixa de rotação "boa" da ventoinha no modo Chopper (a calibração preenche; também pode ser digitada).\nFora dela a frequência é limitada e as varreduras ficam dentro. "livre" nos dois = sem limite.':
        '"Good" fan speed range in Chopper mode (the calibration fills it; it can also be typed).\nOutside it the frequency is limited and the sweeps stay inside. "free" in both = no limit.',
})

EN.update({'%g Hz fora da faixa da ventoinha (%.1f a %.1f Hz): limitada a %.1f Hz.': '%g Hz outside the fan range (%.1f to %.1f Hz): limited to %.1f Hz.'})

EN.update({'Tacômetro: --': 'Tachometer: --', 'Tacômetro: %.2f Hz · %d rpm (%.0f %%)': 'Tachometer: %.2f Hz · %d rpm (%.0f %%)',
    'Tacômetro da ventoinha (PA1): frequência = rpm × pás / 60, rpm medido e, entre parênteses, o\nduty do PWM da ventoinha. É independente do OPT101 (frequência em negrito acima).': 'Fan tachometer (PA1): frequency = rpm × blades / 60, measured rpm and, in parentheses, the\nfan PWM duty. It is independent of the OPT101 (frequency in bold above).'})

# 2.12.0: pás do disco (anéis de 2, 4, 8 e 16 furos) e detecção pelo OPT101 + tacômetro
EN.update({
    'Pás:': 'Blades:',
    'Detectar': 'Detect',
    'Automático': 'Automatic',
    'Furos do anel do disco por onde passa o feixe (2, 4, 8 ou 16; outro valor pode ser digitado,\naté 32): f = pás × rpm / 60.':
        'Holes of the disc ring the beam goes through (2, 4, 8 or 16; another value can be typed,\nup to 32): f = blades × rpm / 60.',
    'Compara a frequência da luz no OPT101 com a rotação do tacômetro e escolhe o anel (2, 4, 8 ou 16).\nPrecisa da ventoinha girando e do feixe passando pelo disco até o OPT101.':
        'Compares the light frequency on the OPT101 with the tachometer speed and picks the ring (2, 4, 8 or 16).\nNeeds the fan spinning and the beam going through the disc to the OPT101.',
    'No modo Chopper, fora das varreduras, detecta o anel a cada 2 s e troca o número de pás quando\nduas detecções seguidas concordam.':
        'In Chopper mode, outside sweeps, detects the ring every 2 s and changes the number of blades when\ntwo detections in a row agree.',
    'Detecção das pás: sem rotação no tacômetro.': 'Blade detection: no speed from the tachometer.',
    'Detecção das pás: OPT101 sem dados.': 'Blade detection: no OPT101 data.',
    'Detecção das pás: luz em %.1f Hz e rotação %.1f Hz (razão %.2f), longe de 2, 4, 8 ou 16.':
        'Blade detection: light at %.1f Hz and rotation %.1f Hz (ratio %.2f), far from 2, 4, 8 or 16.',
    'Detecção das pás: luz em %.1f Hz, rotação %.1f Hz (razão %.2f): anel de %d.':
        'Blade detection: light at %.1f Hz, rotation %.1f Hz (ratio %.2f): ring of %d.',
    'Pás: %d.': 'Blades: %d.',
    'Pás do chopper: %d → %d (detectado pelo OPT101 e pelo tacômetro).':
        'Chopper blades: %d → %d (detected by the OPT101 and the tachometer).',
})

# 2.13.0: proteção do disco de PVC (laser a 0 com a ventoinha parada)
EN.update({
    'Ventoinha parada (sem rotação no tacômetro): PWM do laser em 0 para não queimar o disco. Confira a ventoinha e religue o laser.':
        'Fan stopped (no speed on the tachometer): laser PWM set to 0 so the disc does not burn. Check the fan and turn the laser back on.',
    'Varredura interrompida.': 'Sweep stopped.',
    '⚠ laser em 0: ventoinha parada': '⚠ laser at 0: fan stopped',
})

# 2.15.0: troca de anel com o automático desligado
EN.update({
    'O OPT101 indica o anel de %d furos, mas a interface está com %d: troque o número de pás (ou ligue o Automático).':
        'The OPT101 shows the %d-hole ring, but the interface is set to %d: change the number of blades (or turn on Automatic).',
})

# 2.17.0: disco de anéis 2/10/50 (lista configurável)
EN.update({
    'Furos do anel do disco por onde passa o feixe (outro valor pode ser digitado): f = pás × rpm / 60.\nA lista de anéis é editada em Configurações.':
        'Holes of the disc ring the beam goes through (another value can be typed): f = blades × rpm / 60.\nThe ring list is edited in Settings.',
    'Compara a frequência da luz no OPT101 com a rotação do tacômetro e escolhe o anel do disco.\nPrecisa da ventoinha girando e do feixe passando pelo disco até o OPT101.':
        'Compares the light frequency on the OPT101 with the tachometer speed and picks the disc ring.\nNeeds the fan spinning and the beam going through the disc to the OPT101.',
    'Sobreamostragem reduzida para %dx: o anel de %d furos chega a %.0f Hz.':
        'Oversampling reduced to %dx: the %d-hole ring reaches %.0f Hz.',
    'Anéis do disco:': 'Disc rings:',
    'Furos de cada anel do disco instalado, separados por vírgula. A detecção automática compara a\nrazão OPT101/tacômetro com esta lista.':
        'Holes of each ring of the installed disc, comma-separated. Automatic detection compares the\nOPT101/tachometer ratio with this list.',
})

# 2.18.0: estado da detecção ao lado do número de furos
EN.update({'✓ detectado': '✓ detected', 'sem leitura': 'no reading'})

EN.update({'Detecção das pás: o OPT101 não vê luz modulada em nenhum anel do disco (%s) a %.1f Hz de rotação.':
           'Blade detection: the OPT101 sees no modulated light for any disc ring (%s) at %.1f Hz rotation.'})
EN.update({'Detecção das pás: o anel de %d cai sobre a rede elétrica (%.0f Hz); sem leitura nesta rotação.':
           'Blade detection: the %d-hole ring falls on the mains frequency (%.0f Hz); no reading at this speed.'})
EN.update({'Modo Chopper: ponto de %g Hz medido sem a rotação acomodar a ±0,5 %% em %.0f s.':
           'Chopper mode: %g Hz point measured without the speed settling within ±0.5 %% in %.0f s.'})
EN.update({'O laser está em %g %%: o sinal fica menor. Continuar com este PWM ou com 100 %%?':
           'The laser is at %g %%: the signal is smaller. Continue with this PWM or with 100 %%?',
           'Continuar com o PWM atual': 'Continue with the current PWM',
           'Continuar com PWM 100 %': 'Continue with PWM 100 %'})
EN.update({'Modo Chopper: ponto de %g Hz esperou %.0f s; rpm alvo %.0f: média %.0f, mín %.0f, máx %.0f, desvio padrão %.2f %%, %.0f %% das leituras a ±0,5 %%; duty %.1f %%; OPT101 %s.':
           'Chopper mode: %g Hz point waited %.0f s; target rpm %.0f: mean %.0f, min %.0f, max %.0f, std %.2f %%, %.0f %% of readings within ±0.5 %%; duty %.1f %%; OPT101 %s.',
           'travado': 'locked', 'sem travar': 'not locked'})
# 2.23.3: textos do painel de calibração e da varredura do INMP441 que apareciam meio em português
EN.update({
    'Calibração do microfone com duas amostras (A e B) de materiais diferentes:\nmedir ou abrir as duas varreduras e Gerar calibração (já sai verificada ou não).':
        'Microphone calibration with two samples (A and B) of different materials:\nmeasure or open the two sweeps and click Generate calibration (it comes out already marked as verified or not).',
    'τ da integração longa em cada PWM (espera 9τ, média 1τ).\n0 = média no tempo com os filtros atuais dos lock-ins.':
        'τ of the long integration at each PWM (waits 9τ, averages for 1τ).\n0 = time average with the current lock-in filters.',
    'Antes da varredura, laser ligado por este tempo, sem gravar (no maior PWM da varredura).':
        'Before the sweep, laser on for this time, not recorded (at the highest PWM of the sweep).',
    'τ fixo':
        'fixed τ',
    'Nenhuma calibração encontrada (CAL_*microfone_*.csv na pasta Medidas).\nGere uma na aba Fotoacústica, painel Calibração: meça duas amostras (A e B) e clique em Gerar calibração.':
        'No calibration found (CAL_*microfone_*.csv in the Medidas folder).\nMake one in the Photoacoustics tab, Calibration panel: measure two samples (A and B) and click Generate calibration.',
    'PWM 0 % com um clique (laser parado)':
        'PWM 0 % with one click (laser stopped)',
    'PWM 10 % com um clique':
        'PWM 10 % with one click',
    'PWM 100 % com um clique':
        'PWM 100 % with one click',
    'Ligado (padrão): o campo vira "τ max" (padrão 1 s): a varredura começa nele e o τ muda ao longo dela sem\npassar desse valor, exceto em baixa frequência: o τ nunca fica abaixo de ~3 períodos (3 s em 1 Hz).\nEm cada ponto o SOI mede a flutuação de R do INMP441 (desvio-padrão e diferença entre a 1ª e a 2ª metade da\nmédia). Bem abaixo da Precisão, o τ do ponto seguinte diminui (a flutuação cai com 1/√τ), até ~3 períodos\n(mínimo 100 ms); acima de 2× a Precisão, o ponto é refeito com τ maior (até o τ max). Cada ponto espera 7τ e\nfaz a média por max(0.5 s, 2τ).\nDesligado: o campo volta a ser "τ", fixo na varredura toda; espera 9τ e média por 1τ.':
        'On (default): the field becomes "τ max" (default 1 s): the sweep starts at it and τ changes along the sweep without\nexceeding that value, except at low frequency: τ never goes below ~3 periods (3 s at 1 Hz).\nAt each point the SOI measures the fluctuation of the INMP441 R (standard deviation and the difference between the 1st and 2nd half of the\naverage). Well below the Precision, the τ of the next point decreases (fluctuation falls as 1/√τ), down to ~3 periods\n(minimum 100 ms); above 2× the Precision, the point is redone with a larger τ (up to τ max). Each point waits 7τ and\naverages for max(0.5 s, 2τ).\nOff: the field goes back to "τ", fixed for the whole sweep; waits 9τ and averages for 1τ.',
    'Flutuação aceitável de R do INMP441 em cada ponto (padrão 2 %). Menor = τ maior e\nvarredura mais lenta.':
        'Acceptable fluctuation of the INMP441 R at each point (default 2 %). Smaller = larger τ and\na slower sweep.',
    'τ do lock-in do INMP441 durante a medida (restaurado no fim). Use τ menor que o intervalo\nentre pontos para os pontos serem independentes.':
        'τ of the INMP441 lock-in during the measurement (restored at the end). Use a τ smaller than the interval\nbetween points so that the points are independent.',
    'O STM32 envia todas as amostras do ADC (12 bits, 200 kS/s). A interface tira a média de\nOSR amostras seguidas: o ruído branco cai com √OSR (+½ bit a cada dobra) e a taxa\ncai para 200/OSR kS/s. 16x reproduz a versão 1.0.0 (12,5 kS/s).\nBloqueado durante varreduras.':
        'The STM32 sends every ADC sample (12 bits, 200 kS/s). The interface averages OSR\nconsecutive samples: white noise falls as √OSR (+½ bit per doubling) and the rate\nfalls to 200/OSR kS/s. 16x reproduces version 1.0.0 (12.5 kS/s).\nLocked during sweeps.',
    'Material da amostra A (filtrado pela célula escolhida no topo).':
        'Material of sample A (filtered by the cell chosen at the top).',
    'Bloco ou placa de alumínio de vários mm, com a face do laser lixada fosca (#400) e limpa. Reflete muito: sinal menor que o do inox.':
        'Aluminium block or plate several mm thick, with the laser side sanded matt (#400) and clean. Very reflective: smaller signal than stainless steel.',
    'Placa de inox austenítico (304, 316, 316L: a liga não importa) de 1 mm ou mais, face lixada fosca. Bom sinal, estável e fácil de achar.':
        'Austenitic stainless steel plate (304, 316, 316L: the alloy does not matter), 1 mm or thicker, side sanded matt. Good signal, stable and easy to find.',
    'Placa de titânio de 1,5 mm ou mais, face lixada fosca. Sinal alto e óxido estável. α parecido com o do inox: faça o par com Al ou Ni.':
        'Titanium plate, 1.5 mm or thicker, side sanded matt. High signal and stable oxide. α similar to that of stainless steel: pair it with Al or Ni.',
    'Placa de níquel de 2,5 mm ou mais, face lixada fosca. α intermediário (entre Al e inox).':
        'Nickel plate, 2.5 mm or thicker, side sanded matt. Intermediate α (between Al and stainless steel).',
    'Bloco de latão de 3 mm ou mais, face lixada fosca. Barato e fácil de achar.':
        'Brass block, 3 mm or thicker, side sanded matt. Cheap and easy to find.',
    'Placa ou eletrodo de grafite de 5 mm ou mais. Absorve muito: bastante sinal.':
        'Graphite plate or electrode, 5 mm or thicker. Absorbs strongly: plenty of signal.',
    'Espessura da amostra. Câmara (mm): deve ser ≥ 2μ na frequência mínima, μ = √(α/πf).\nOPC (µm): a folha deve ser termicamente fina, f_c = α/(πL²) ≥ 10× a frequência máxima.':
        'Sample thickness. Chamber (mm): must be ≥ 2μ at the lowest frequency, μ = √(α/πf).\nOPC (µm): the foil must be thermally thin, f_c = α/(πL²) ≥ 10× the highest frequency.',
    'Roda a varredura em frequência (parâmetros da calibração) com a amostra A montada e a guarda como amostra A.\nTroque de amostra sem mexer em mais nada (laser, foco, janela, vedação).':
        'Runs the frequency sweep (calibration settings) with sample A mounted and stores it as sample A.\nChange the sample without touching anything else (laser, focus, window, seal).',
    'Guarda como amostra A a varredura em frequência que está na tela (medida ou aberta).':
        'Stores the frequency sweep on the screen (measured or opened) as sample A.',
    'Abrir…':
        'Open…',
    'Usa como amostra A uma varredura em frequência já salva (arquivo *DUPLO_freq_*.csv).':
        'Uses an already saved frequency sweep as sample A (file *DUPLO_freq_*.csv).',
    'Material da amostra B. Verde: indicado para o par com a amostra A (α ou f_c pelo menos 3× diferente).\nVermelho: não indicado (o motivo aparece sobre cada item); pode ser usado, mas a calibração sai com aviso.':
        'Material of sample B. Green: recommended to pair with sample A (α or f_c at least 3× different).\nRed: not recommended (the reason is shown over each item); it can be used, but the calibration comes out with a warning.',
    'Disponível com as varreduras das amostras A e B.\n\nAs duas seguem S = K·H(f)·f⁻ⁿ (n = 1 na câmara, 1,5 no OPC), com K da amostra e H(f) do sistema\nmicrofone + célula. A razão S_A/S_B deve ser constante (amplitude e fase): a maior faixa em que isso vale\né a verificação (|inclinação| ≤ 0.15, ≤ 1.5 dB rms, fase ± 10° rms, ≥ 1 década).\nA calibração é M(f) = √(S_A·S_B)·fⁿ normalizada pela faixa plana, e a fase do sistema é a média das duas.\nSalva CSV e PNG na pasta Medidas (prefixo CAL_), já marcada como verificada ou não.':
        'Available once samples A and B have their sweeps.\n\nBoth follow S = K·H(f)·f⁻ⁿ (n = 1 in the chamber, 1.5 in the OPC), with K from the sample and H(f) from the\nmicrophone + cell system. The ratio S_A/S_B must be constant (amplitude and phase): the widest range where this\nholds is the verification (|slope| ≤ 0.15, ≤ 1.5 dB rms, phase ± 10° rms, ≥ 1 decade).\nThe calibration is M(f) = √(S_A·S_B)·fⁿ normalized by the flat range, and the system phase is the average of the two.\nSaves CSV and PNG in the Medidas folder (prefix CAL_), already marked as verified or not.',
    'Roda a varredura em frequência (parâmetros da calibração) com a amostra B montada e a guarda como amostra B.\nTroque de amostra sem mexer em mais nada (laser, foco, janela, vedação).':
        'Runs the frequency sweep (calibration settings) with sample B mounted and stores it as sample B.\nChange the sample without touching anything else (laser, focus, window, seal).',
    'Guarda como amostra B a varredura em frequência que está na tela (medida ou aberta).':
        'Stores the frequency sweep on the screen (measured or opened) as sample B.',
    'Usa como amostra B uma varredura em frequência já salva (arquivo *DUPLO_freq_*.csv).':
        'Uses an already saved frequency sweep as sample B (file *DUPLO_freq_*.csv).',
    'Indicado:':
        'Recommended:',
    'Não indicado:':
        'Not recommended:',
    'mesmo material da amostra A: a razão não testa nada':
        'same material as sample A: the ratio tests nothing',
    'material de outra célula':
        'material for another cell',
    '× diferente do de':
        '× different from that of',
    'parecido com o de':
        'similar to that of',
    '×; mínimo':
        '×; minimum',
    '(só':
        '(only',
    'mm é termicamente grossa só acima de':
        'mm is thermally thick only above',
    'a varredura começa em':
        'the sweep starts at',
    'a folha deixa de ser termicamente fina no alto da faixa':
        'the foil is no longer thermally thin at the top of the range',
})
EN.update({      # 2.24.0: etiquetas
    'A interface tenta reconectar sozinha a cada 3 s.':
        'The interface tries to reconnect by itself every 3 s.',
    'ADC saturado: ':
        'ADC saturated: ',
    'OPT101 saturado: ':
        'OPT101 saturated: ',
    'Perdas USB: ':
        'USB losses: ',
    'PLL destravado':
        'PLL unlocked',
    'Laser parado até o início.':
        'Laser stopped until the start.',
    'INMP441 simulado':
        'Simulated INMP441',
    ' amostras/s':
        ' samples/s',
    'O INMP441 chega pelo STM32 (':
        'The INMP441 arrives through the STM32 (',
    'INMP441 conectado':
        'INMP441 connected',
    'Esperando o INMP441':
        'Waiting for the INMP441',
    'Varredura manual':
        'Manual sweep',
    'Aberta: ':
        'Opened: ',
    ' pontos, ganho ':
        ' points, gain ',
    'Nenhuma faixa segue f':
        'No range follows f',
    'largura = ':
        'width = ',
    'Mais próxima: ':
        'Closest: ',
    'Calibração desligada':
        'Calibration off',
    'Calibração aplicada':
        'Calibration applied',
    'Sinal x f, Calibração, Sinal x PWM ou Sinal x t.':
        'Signal vs f, Calibration, Signal vs PWM or Signal vs t.',
    '; média refeita (':
        '; average redone (',
    'Desta medida.':
        'For this measurement.',
    'Fotoacústica em frequência (*DUPLO_freq_*.csv);;Todos os CSV (*.csv)':
        'Photoacoustic frequency sweep (*DUPLO_freq_*.csv);;All CSV files (*.csv)',
    'Ref. óptica: procurando':
        'Optical ref.: searching',
    ' (travando)':
        ' (locking)',
    'a razão A/B só é constante em ':
        'the A/B ratio is constant over only ',
    'mínimo 1)':
        'minimum 1)',
    'mínimo 1):':
        'minimum 1):',
    ': inclinação ':
        ': slope ',
    'Clique em Continuar para seguir.':
        'Click Continue to go on.',
    'Fim previsto às':
        'Expected end at',
    'medindo (':
        'measuring (',
    'Nenhum pico claro: use "Marcar pico".':
        'No clear peak: use "Mark peak".',
    'São necessários pelo menos ':
        'At least ',
    'O laser começa a modular na frequência e no PWM escolhidos ao clicar em Iniciar. Os\nprimeiros 7τ (assentamento do lock-in) são descartados; o tempo é contado desde o\ninício (o aquecimento aparece).':
        'The laser starts modulating at the chosen frequency and PWM when you click Start. The first\n7τ (lock-in settling) are discarded; time is counted from the start (the heating shows).\nRequires Lock-In mode.',
    '°. Verde: dentro; âmbar: até 2×; vermelho: acima.':
        '°. Green: within; amber: up to 2×; red: above.',
    '⚠ Amostra fina demais para esta faixa':
        '⚠ Sample too thin for this range',
    '</b> e em uso</span>':
        '</b> and in use</span>',
    '⚠ Use outra referência para verificar':
        '⚠ Use another reference to verify',
    '✓ Par indicado':
        '✓ Recommended pair',
    '✗ Par não indicado':
        '✗ Pair not recommended',
    '⚠ Calibração não verificada</b> (passe o mouse)':
        '⚠ Calibration not verified</b> (hover for details)',
    '⚠ Não passou</b> (passe o mouse)':
        '⚠ Failed</b> (hover for details)',
    '⚠ Menos de 5 pontos em comum':
        '⚠ Fewer than 5 common points',
    'Menos de 5 pontos válidos em comum entre A e B: as duas varreduras cobrem a mesma faixa de frequências?':
        'Fewer than 5 valid common points between A and B: do the two sweeps cover the same frequency range?',
    '1 aviso da medida':
        '1 measurement warning',
    ' avisos da medida':
        ' measurement warnings',
    'A aba Fotoacústica precisa do OPT101 no Modo Lock-In.':
        'The Photoacoustics tab needs the OPT101 in Lock-In mode.',
    'Ajuste o chopper; o ponto é gravado quando a frequência estabilizar.':
        'Adjust the chopper; the point is recorded when the frequency settles.',
    'Alerta abaixo de ':
        'Warns below ',
    'A luz é modulada fora do SOI (chopper, ventilador) e a fonte tem alimentação própria. O SOI acha a\nfrequência no sinal do OPT101, que precisa ver a luz já modulada, e usa a fase dele como referência\ndo OPT101 e do microfone. O STM32 fica com PWM 0 e só gera um "farol" de 1 Hz no bit de referência,\nque alinha o microfone ao OPT101: não ligue nada em PA8. A faixa de busca da frequência fica na aba\nOPT101; na aba Fotoacústica a varredura em frequência vira manual (você muda o chopper).':
        'The light is modulated outside SOI (chopper, fan) and the source has its own supply. SOI finds the\nfrequency in the OPT101 signal, which must see the light after modulation, and uses its phase as the reference\nof the OPT101 and the microphone. The STM32 stays at PWM 0 and only generates a 1 Hz "beacon" on the reference bit,\nwhich aligns the microphone with the OPT101: connect nothing to PA8. The frequency search range is in the\nOPT101 tab; in the Photoacoustics tab the frequency sweep becomes manual (you change the chopper).',
    ' amostras do OPT101 perdidas em ':
        ' OPT101 samples lost in ',
    ' falhas desde a conexão.':
        ' gaps since the connection.',
    'Amostras por segundo do OPT101 depois da sobreamostragem.':
        'OPT101 samples per second after oversampling.',
    'As varreduras desta aba precisam do OPT101 no Modo Lock-In (aba OPT101).':
        'The sweeps in this tab need the OPT101 in Lock-In mode (OPT101 tab).',
    ' dB (limiar em Ruído/SNR).':
        ' dB (threshold in Noise/SNR).',
    'Desenha a tela 10 vezes por segundo (em vez de 25), com menos pontos no osciloscópio, e não\nprocessa o INMP441 enquanto você não está na aba dele nem em medida ou na Fotoacústica (ao voltar,\no lock-in dele recomeça e leva ~3τ para estabilizar). Os dados medidos e salvos são os mesmos.\nUse se a interface engasgar ou houver perdas de USB.':
        'Draws the screen 10 times per second (instead of 25), with fewer oscilloscope points, and does not\nprocess the INMP441 while you are neither in its tab nor measuring nor in Photoacoustics (when you return,\nits lock-in restarts and takes ~3τ to settle). The measured and saved data are the same.\nUse it if the interface stutters or there are USB losses.',
    'Desmarque "Usar" para medir a célula':
        'Untick "Use" to measure the cell',
    'Escolha uma medida ao lado':
        'Choose a measurement at the left',
    'Flutuação de S = R_INMP441/R_OPT101 e de Δφ durante a medida do ponto: desvio-padrão (ou, se maior, a\ndiferença entre a 1ª e a 2ª metade). Com τ adaptativo, é o que define o τ.\nAlvo: ':
        'Fluctuation of S = R_INMP441/R_OPT101 and of Δφ while the point is measured: standard deviation (or, if larger,\nthe difference between the 1st and 2nd halves). With adaptive τ, this is what sets τ.\nTarget: ',
    'Frequência alta para OSR ':
        'Frequency too high for OSR ',
    'Frequência da modulação achada no sinal do OPT101.':
        'Modulation frequency found in the OPT101 signal.',
    'Frequência real da modulação, medida nas bordas do laser.':
        'Actual modulation frequency, measured at the laser edges.',
    'INMP441 sem dados':
        'No INMP441 data',
    'Mostra, na varredura em frequência de fotoacústica, a caixa que descarta trechos com som da sala.\nA cada 1 s o SOI compara o sinal do microfone nas frequências vizinhas (f ± 7 %) com o sinal em f;\no segundo em que um som da sala sobe as vizinhas sai da média, e o ponto é refeito se mais de 30 %\nfor descartado. Com τ = 1 s não trouxe ganho (testes de 18–19/11); pode valer com τ maior.\nDesligada, a caixa some da interface e o descarte fica desligado.':
        'Shows, in the photoacoustic frequency sweep, the box that discards stretches with room sound.\nEvery 1 s SOI compares the microphone signal at the neighboring frequencies (f ± 7 %) with the signal at f;\na second in which a room sound raises the neighbors leaves the average, and the point is redone if more than 30 %\nis discarded. With τ = 1 s it brought no gain (tests of Nov 18–19); it may help with a larger τ.\nWhen off, the box disappears from the interface and nothing is discarded.',
    'Não foi possível gravar a calibração: ':
        'The calibration could not be saved: ',
    'O ajuste não convergiu.':
        'The fit did not converge.',
    'O ajuste não convergiu nesta faixa.':
        'The fit did not converge in this range.',
    'O lock-in ainda não achou a frequência do laser. Se demorar, a interface reenvia a\nfrequência ao STM32 sozinha.':
        'The lock-in has not found the laser frequency yet. If it takes long, the interface resends\nthe frequency to the STM32 by itself.',
    'OPT101 em Valor Médio':
        'OPT101 in Average mode',
    'Os modelos só fazem sentido com o sinal calibrado: sem a calibração, magnitude e fase incluem a\nresposta do microfone e da célula. O ajuste é feito assim mesmo, sobre o sinal bruto.':
        'The models only make sense with a calibrated signal: without calibration, magnitude and phase include the\nresponse of the microphone and the cell. The fit still runs, on the raw signal.',
    'Perto da saturação: ':
        'Near saturation: ',
    'Perto do limite do ADC: ':
        'Near the ADC limit: ',
    'Pico do OPT101: ':
        'OPT101 peak: ',
    ' V. Teto do sinal: ':
        ' V. Signal ceiling: ',
    ' V.\nVerde: nível médio acima de 5 % e pico abaixo de ':
        ' V.\nGreen: mean level above 5 % and peak below ',
    ' pontos, resíduo ':
        ' points, residual ',
    'Poucos pontos no pico':
        'Too few points on the peak',
    'São necessários pelo menos 6 pontos na faixa. Em "Marcar pico", clique dos dois lados do pico.':
        'At least 6 points in the range are needed. With "Mark peak", click on both sides of the peak.',
    'Sem calibração':
        'No calibration',
    'Sem normalizar pelo OPT101':
        'Not normalized by the OPT101',
    'S e Δφ incluem a resposta do microfone e da célula. Para corrigir, escolha uma calibração e marque "Usar"\nem Experimento. Para gerar uma calibração nova, deixe desmarcado.':
        'S and Δφ include the response of the microphone and the cell. To correct it, choose a calibration and tick "Use"\nunder Experiment. To generate a new calibration, leave it unticked.',
    'S e Δφ no tempo, com frequência e PWM fixos. Listas: uma medida por combinação.':
        'S and Δφ over time, at fixed frequency and PWM. Lists: one measurement per combination.',
    'Sinal baixo: ':
        'Low signal: ',
    'Sinal baixo: SNR ':
        'Low signal: SNR ',
    'Só para a varredura em frequência.':
        'Only for the frequency sweep.',
    'STM32 não conectado':
        'STM32 not connected',
    'Taxa de dados do microfone (24 bits).':
        'Microphone data rate (24 bits).',
    'Valor Médio do OPT101: uma média de N pulsos a cada intervalo. Listas: uma medida por combinação.':
        'OPT101 Average: one average of N pulses per interval. Lists: one measurement per combination.',
    'Verifique a inicialização I2S e os fios PB13/PB12/PB15.':
        'Check the I2S start-up and the PB13/PB12/PB15 wires.',
})
EN_EXACT.update({
    'Lente': 'Lens',
    'Foco': 'Focus',
    'Início às': 'Starts at',
    'Faltam': 'Time left:',
})

EN.update({      # 2.24.0: lente térmica de feixe único
    'Montagem:':
        'Setup:',
    'Dois feixes':
        'Two beams',
    'Feixe único':
        'Single beam',
    'Dois feixes: o laser do SOI excita e um segundo laser, contínuo, sonda. Mais sensível e mais preciso.\nFeixe único: o laser do SOI excita e sonda ao mesmo tempo. Mais simples de alinhar; o sinal só existe com o\nlaser ligado, e a queda da potência dele durante o pulso entra em D (por isso a referência sem a amostra).':
        'Two beams: the SOI laser excites and a second, continuous laser probes. More sensitive and more accurate.\nSingle beam: the SOI laser excites and probes at the same time. Easier to align; there is signal only while the\nlaser is on, and its power drop during the pulse goes into D (hence the reference without the sample).',
    'Raio do feixe (µm):':
        'Beam radius (µm):',
    'Sinal / sinal no início do pulso':
        'Signal / signal at the start of the pulse',
    'Parâmetro geométrico V = z1/zc: distância da cintura do feixe de prova até a amostra dividida pela distância\nconfocal da prova (zc = π·w0p²/λ). Com o OPT101 longe da amostra. O sinal é máximo perto de V = √3.\nPositivo com a amostra depois da cintura; negativo, antes dela.':
        'Geometric parameter V = z1/zc: distance from the probe beam waist to the sample divided by the probe confocal\ndistance (zc = π·w0p²/λ). With the OPT101 far from the sample. The signal is largest near V = √3.\nPositive with the sample after the waist; negative before it.',
    'Medir referência':
        'Measure reference',
    'Tire a amostra e clique: mede o pulso do próprio laser, na mesma frequência e no mesmo PWM.\nAs medidas seguintes são divididas por ele. Refaça se mudar a frequência ou o PWM.':
        'Remove the sample and click: measures the pulse of the laser itself, at the same frequency and PWM.\nThe next measurements are divided by it. Repeat it if you change the frequency or the PWM.',
    'Laser do SOI: excita e sonda':
        'SOI laser: excites and probes',
    'Fora do foco: V = z1/zc, dos dois lados para conferir':
        'Off focus: V = z1/zc, on both sides as a check',
    'Furo no centro do feixe':
        'Pinhole at the beam center',
    'Atenuador, depois da amostra':
        'Attenuator, after the sample',
    '(no foco não há sinal)':
        '(no signal at the focus)',
    'Medida da lente térmica interrompida: a montagem mudou.':
        'Thermal lens measurement stopped: the setup changed.',
    'Referência salva: ':
        'Reference saved: ',
    'Fundo automático':
        'Automatic background',
    'No feixe único, o sinal com o laser desligado é o próprio fundo.':
        'With a single beam, the signal with the laser off is the background itself.',
    'Sem referência':
        'No reference',
    'Referência: laser ':
        'Reference: laser ',
    'Referência de outra frequência ou PWM':
        'Reference from another frequency or PWM',
    'Pulso do laser sem a amostra. A medida é dividida por ele, o que desconta a variação da potência\ndurante o pulso (o número da etiqueta). Use "Medir referência" na mesma frequência e no mesmo PWM.':
        'Laser pulse without the sample. The measurement is divided by it, which removes the power change\nduring the pulse (the number on the label). Use "Measure reference" at the same frequency and PWM.',
    'Ao vivo: alinhe o furo no centro do feixe.':
        'Live: align the pinhole at the beam center.',
    'Referência, sem a amostra: ':
        'Reference, without the sample: ',
    'Meça a referência sem a amostra, ponha a amostra e clique em Medir.':
        'Measure the reference without the sample, put the sample in and click Measure.',
    '<b>Dois lados do foco:</b> D = ':
        '<b>Both sides of the focus:</b> D = ',
    '; média ':
        '; mean ',
    'diferença ':
        'difference ',
    ' (V &gt; 0) e ':
        ' (V &gt; 0) and ',
    'O arquivo da referência não está na mesma pasta: o ajuste vai sem ela.':
        'The reference file is not in the same folder: the fit will run without it.',
    'A referência não tem sinal: meça de novo, sem a amostra.':
        'The reference has no signal: measure it again, without the sample.',
    'Sem sinal com o laser ligado.':
        'No signal with the laser on.',
    'Sem referência: se a potência do laser cair durante o pulso, D sai errado.':
        'No reference: if the laser power drops during the pulse, D comes out wrong.',
})

EN.update({      # 2.24.0: aba Lente Térmica
    'Parâmetro geométrico V = z1/zc: distância da cintura do feixe de prova até a amostra dividida pela distância\nconfocal da prova (zc = π·w0p²/λ). Com o OPT101 longe da amostra. O sinal é máximo perto de V = √3.':
        'Geometric parameter V = z1/zc: distance from the probe beam waist to the sample divided by the confocal\ndistance of the probe (zc = π·w0p²/λ). With the OPT101 far from the sample. The signal is largest near V = √3.',
    '± é só o erro do ajuste; os erros dos raios e de V não entram.':
        '± is the fit error only; the errors of the radii and of V are not included.',
    'Laser de excitação (modulado pelo SOI)':
        'Excitation laser (modulated by the SOI)',
    'Espelho dicroico':
        'Dichroic mirror',
    'Excitação estreita, prova larga':
        'Narrow excitation, wide probe',
    'Filtro que barra a excitação':
        'Filter that blocks the excitation',
    'Furo no centro da prova':
        'Pinhole at the probe center',
    'Lente Térmica':
        'Thermal Lens',
    'Lente térmica no tempo, só com o OPT101 (sem o microfone).':
        'Time-resolved thermal lens with the OPT101 only (no microphone).',
    '1. Montagem':
        '1. Setup',
    '2. Medida':
        '2. Measurement',
    '3. Ajuste':
        '3. Fit',
    'Raio da excitação (µm):':
        'Excitation radius (µm):',
    'Raio da prova (µm):':
        'Probe radius (µm):',
    'Raio 1/e² do feixe de excitação na amostra. D é proporcional ao quadrado dele:\n5 % de erro no raio são 10 % em D.':
        '1/e² radius of the excitation beam at the sample. D is proportional to its square:\na 5 % error in the radius is 10 % in D.',
    'Raio 1/e² do feixe de prova na amostra. Deve ser bem maior que o da excitação.':
        '1/e² radius of the probe beam at the sample. It must be much larger than the excitation radius.',
    'V (geometria):':
        'V (geometry):',
    'Amostra parecida com:':
        'Sample similar to:',
    'Só para sugerir a frequência. Não entra no ajuste.':
        'Only used to suggest the frequency. It does not enter the fit.',
    'Frequência em que a curva sobe e estabiliza dentro do pulso, para a amostra escolhida.\nNo feixe único também aumenta a média para ~10 s de pulsos.':
        'Frequency at which the curve rises and settles within the pulse, for the chosen sample.\nWith a single beam it also raises the average to ~10 s of pulses.',
    'Mostra o desenho da montagem.':
        'Shows the drawing of the setup.',
    'Fundo (ADC):':
        'Background (ADC):',
    'Nível do OPT101 sem o feixe de prova, descontado do sinal. Sem ele, θ sai menor.':
        'OPT101 level without the probe beam, subtracted from the signal. Without it, θ comes out too small.',
    'Pulsos na média:':
        'Pulses averaged:',
    'Medir fundo':
        'Measure background',
    'Bloqueie o feixe de prova e clique: mede o nível por 1 s.':
        'Block the probe beam and click: measures the level for 1 s.',
    'Mostra cada pulso na hora, para alinhar o furo no centro da prova.':
        'Shows each pulse as it comes, to align the pinhole at the probe center.',
    '▶ Medir':
        '▶ Measure',
    'Espera o regime, faz a média dos pulsos e salva o CSV na pasta Medidas.':
        'Waits for the steady state, averages the pulses and saves the CSV in the Medidas folder.',
    'Shen: fórmula clássica, para |θ| até ~0,1; não precisa das propriedades da amostra.\nTL+TL-Fluid: inclui a lente no fluido em volta (Malacarne et al., 2011) e vale para θ maior.\nOs dois são os do TMTL2, com a correção dos pulsos anteriores.':
        'Shen: classic formula, for |θ| up to ~0.1; needs no sample properties.\nTL+TL-Fluid: includes the lens in the surrounding fluid (Malacarne et al., 2011) and holds for larger θ.\nBoth come from TMTL2, with the correction for the previous pulses.',
    'Fluido em volta:':
        'Surrounding fluid:',
    'Ajustar também o θ do fluido':
        'Also fit the fluid θ',
    'Desmarcado (recomendado): o θ do fluido segue o da amostra pelo dn/dT conhecido do fluido.\nMarcado: os dois são ajustados. Eles se confundem, e D sai com incerteza maior.':
        'Unchecked (recommended): the fluid θ follows the sample θ through the known dn/dT of the fluid.\nChecked: both are fitted. They are correlated, and D gets a larger uncertainty.',
    'Ajustar ao terminar a medida':
        'Fit when the measurement ends',
    'Abrir CSV...':
        'Open CSV...',
    'Abrir CSV':
        'Open CSV',
    'Abre um CSV de lente térmica ou do Valor Médio para ajustar de novo.':
        'Opens a thermal lens or Average CSV to fit it again.',
    'Grava os dados e o ajuste atual num arquivo novo.':
        'Writes the data and the current fit to a new file.',
    'Sinal / sinal antes do pulso':
        'Signal / signal before the pulse',
    'Resíduo (%)':
        'Residual (%)',
    'Tempo desde que o laser liga':
        'Time since the laser turns on',
    '(prova pouco maior que a excitação)':
        '(probe not much larger than the excitation)',
    'Conecte o STM32 antes de medir.':
        'Connect the STM32 before measuring.',
    'A lente térmica usa a modulação eletrônica: mude o trigger em Configurações.':
        'The thermal lens uses the electronic modulation: change the trigger in Settings.',
    'Escolha uma frequência em Excitação.':
        'Choose a frequency in Excitation.',
    'O PWM está em 0 %: ligue a excitação.':
        'The PWM is at 0 %: turn the excitation on.',
    'Use 100 %: abaixo disso a portadora de 5 kHz aparece no sinal. Para variar a potência, use um atenuador.':
        'Use 100 %: below that the 5 kHz carrier shows up in the signal. To change the power, use an attenuator.',
    'Pico do OPT101. Bom: de 15 a 80 % do teto. Acima, o sinal satura; abaixo, o ruído pesa.':
        'OPT101 peak. Good: 15 to 80 % of the ceiling. Above, the signal saturates; below, noise matters.',
    'Bloqueie o feixe de prova e use "Medir fundo".':
        'Block the probe beam and use "Measure background".',
    'Medindo o fundo (feixe de prova bloqueado)...':
        'Measuring the background (probe beam blocked)...',
    'Espessura (mm):':
        'Thickness (mm):',
    'α térmica (10⁻⁶/K):':
        'Thermal α (10⁻⁶/K):',
    '; t_c esperado:':
        '; expected t_c:',
    'Cancelar ajuste':
        'Cancel fit',
    'O laser fica ligado por':
        'The laser stays on for',
    'tempos de meia subida (bom: de 1,5 a 60). Muito curto: a curva não dobra e D sai mal\ndeterminado. Muito longo: poucos pontos na subida. Se f divide 60 Hz (1; 1,5; 2 Hz...), a rede se repete igual em\ntodos os pulsos e a média não a tira: use a frequência sugerida.':
        'half-rise times (good: 1.5 to 60). Too short: the curve does not bend and D is poorly\ndetermined. Too long: few points on the rise. If f divides 60 Hz (1, 1.5, 2 Hz...), the mains repeats identically in\nevery pulse and averaging does not remove it: use the suggested frequency.',
    'Fundo não medido':
        'Background not measured',
    'Ao vivo: alinhe o furo no centro do feixe de prova (sinal máximo).':
        'Live: align the pinhole at the center of the probe beam (maximum signal).',
    'Medida da lente térmica interrompida: a frequência, o PWM ou a sobreamostragem mudou.':
        'Thermal lens measurement stopped: the frequency, the PWM or the oversampling changed.',
    'A USB perdeu':
        'USB lost',
    'amostras durante a medida: repita se a curva tiver degraus.':
        'samples during the measurement: repeat it if the curve has steps.',
    'Fundo não gravado: o sinal está alto demais. Bloqueie o feixe de prova e meça de novo.':
        'Background not stored: the signal is too high. Block the probe beam and measure again.',
    ': 60 Hz não sai na média':
        ': 60 Hz is not averaged out',
    '% do teto':
        '% of the ceiling',
    'Esperando o aquecimento periódico estabilizar...':
        'Waiting for the periodic heating to settle...',
    'Ajuste cancelado.':
        'Fit canceled.',
    'θ amostra':
        'θ sample',
    'θ fluido':
        'θ fluid',
    'Medindo:':
        'Measuring:',
    'pulsos, restante':
        'pulses, remaining',
    'Confira a montagem, meça o fundo, alinhe ao vivo e clique em Medir.':
        'Check the setup, measure the background, align live and click Measure.',
    'Arquivo aberto:':
        'Open file:',
    'Polímero (PMMA)':
        'Polymer (PMMA)',
    'Vidro óptico':
        'Optical glass',
    'Poucos pontos por ciclo: use uma sobreamostragem menor.':
        'Too few points per cycle: use a smaller oversampling.',
    'Sem sinal do feixe de prova antes do pulso.':
        'No probe beam signal before the pulse.',
    'D parou no limite da faixa de busca: confira a montagem, os raios dos feixes e a frequência.':
        'D stopped at the limit of the search range: check the setup, the beam radii and the frequency.',
    'O sinal da lente mal sai do ruído: aumente a potência de excitação ou o número de pulsos.':
        'The lens signal barely exceeds the noise: increase the excitation power or the number of pulses.',
    '|θ| acima de 0,1: a fórmula de Shen começa a errar; prefira o TL+TL-Fluid.':
        '|θ| above 0.1: the Shen formula starts to deviate; prefer TL+TL-Fluid.',
    'D mal determinado: mude a frequência para a curva dobrar dentro do pulso.':
        'D poorly determined: change the frequency so that the curve bends within the pulse.',
    'Degrau de':
        'Step of',
    '% na borda do laser: a luz de excitação pode estar chegando ao OPT101 (confira o filtro). D sai errado.':
        '% at the laser edge: excitation light may be reaching the OPT101 (check the filter). D comes out wrong.',
    'não parece um CSV de lente térmica ou de Valor Médio.':
        'does not look like a thermal lens or Average CSV.',
    'Lente térmica:':
        'Thermal lens:',
    'Fundo:':
        'Background:',
    'Sinal:':
        'Signal:',
    'Arquivo:':
        'File:',
    'Salvo:':
        'Saved:',
})
