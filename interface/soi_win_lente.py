# -*- coding: utf-8 -*-
'''Aba Lente Térmica: montagem, medida e ajuste de uma lente térmica só com o OPT101 (sem o microfone).

O laser do STM32 é a excitação; o OPT101 mede o centro de um segundo feixe, contínuo (a prova), atrás de um furo pequeno. A aba
tem três etapas no painel lateral (Montagem, Medida e Ajuste) e uma faixa em cima dos gráficos que diz o que falta conferir.
No feixe único o laser do STM32 excita e sonda ao mesmo tempo: só vale o trecho com ele ligado, e o pulso medido sem a amostra
(referência) desconta a queda da potência. As contas estão em soi_lente.py. Métodos da janela principal (LockInWindow em soi_controller.py).'''
import soi_lente
from soi_comum import *  # noqa: F401,F403

LENS_PRE = 0.25           # pré-gatilho: fração do tempo com o laser ligado
LENS_SIM_THS = 4.0        # lente simulada: θ da amostra (10⁶ K/m) com PWM 100 %
LENS_SIM_DROP = (0.01, 0.03)      # laser simulado no feixe único: queda da potência (fração) ao aquecer e tempo dela (s)
LENS_FMAX_SINGLE = 250.0  # Hz, teto da frequência sugerida no feixe único
V_TIP = ('Parâmetro geométrico V = z1/zc: distância da cintura do feixe de prova até a amostra dividida pela distância\n'
         'confocal da prova (zc = π·w0p²/λ). Com o OPT101 longe da amostra. O sinal é máximo perto de V = √3.\n'
         'Positivo com a amostra depois da cintura; negativo, antes dela.')


class LensScheme(QtWidgets.QWidget):
    '''Esquema da montagem, desenhado na hora (acompanha o tamanho da janela e o idioma).'''
    single = False            # True: feixe único

    def paintEvent(self, ev):
        from soi_i18n import tr
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QtGui.QColor('white'))
        k = min(self.width() / 900.0, self.height() / 400.0)
        p.translate((self.width() - 900.0 * k) / 2, (self.height() - 400.0 * k) / 2)
        p.scale(k, k)
        C, F, P = QtGui.QColor, QtCore.QPointF, QtGui.QPolygonF
        center = QtCore.Qt.AlignmentFlag.AlignCenter | QtCore.Qt.TextFlag.TextWordWrap
        f = p.font()
        f.setPixelSize(15)
        p.setFont(f)

        def text(x, y, w, s, color='#222222', bold=False):
            f.setBold(bold)
            p.setFont(f)
            p.setPen(C(color))
            p.drawText(QtCore.QRectF(x - w / 2, y, w, 60), center, tr(s))

        def box(x, y, w, h, fill, line='#444444'):
            p.setPen(QtGui.QPen(C(line), 1.5))
            p.setBrush(C(fill))
            p.drawRoundedRect(QtCore.QRectF(x, y, w, h), 4, 4)

        def beam(color, *pts):
            p.setPen(QtCore.Qt.PenStyle.NoPen)
            p.setBrush(C(*color))
            p.drawPolygon(P([F(x, y) for x, y in pts]))
        y = 190.0
        probe, exc = (220, 40, 40, 90), (30, 150, 60, 130)
        dark = C('#333333')

        def pinhole():
            p.setPen(QtCore.Qt.PenStyle.NoPen)
            p.setBrush(dark)
            p.drawRect(QtCore.QRectF(686, y - 80, 9, 74))
            p.drawRect(QtCore.QRectF(686, y + 6, 9, 74))
        if self.single:
            beam(exc, (110, y - 18), (220, y - 18), (220, y + 18), (110, y + 18))
            beam(exc, (220, y - 18), (350, y - 2), (350, y + 2), (220, y + 18))
            beam(exc, (350, y - 2), (690, y - 62), (690, y + 62), (350, y + 2))
            beam(exc, (690, y - 6), (830, y - 9), (830, y + 9), (690, y + 6))
            p.setPen(QtGui.QPen(C('#4a6fa5'), 1.5))
            p.setBrush(C('#cfe4fb'))
            p.drawEllipse(QtCore.QRectF(212, y - 45, 16, 90))
            p.setPen(QtGui.QPen(C('#888888'), 1.2, QtCore.Qt.PenStyle.DashLine))
            p.drawLine(F(350, y - 60), F(350, y + 60))
            box(20, y - 26, 90, 52, '#d9f0de')
            box(438, y - 60, 24, 120, '#cfe4fb')
            pinhole()
            box(752, y - 40, 14, 80, '#bbbbbb')
            box(830, y - 26, 40, 52, '#e6e6e6')
            text(85, y - 100, 170, 'Laser do SOI: excita e sonda', '#1a7a36', True)
            text(220, y + 48, 110, 'Lente')
            text(350, y - 122, 100, 'Foco')
            text(450, y - 122, 110, 'Amostra', bold=True)
            text(450, y + 66, 260, 'Fora do foco: V = z1/zc, dos dois lados para conferir')
            text(690, y - 144, 160, 'Furo no centro do feixe')
            text(785, y + 44, 140, 'Atenuador, depois da amostra')
            text(850, y - 86, 90, 'OPT101', bold=True)
            p.end()
            return
        # Prova: larga na amostra (modo descasado) e abrindo até o furo. Excitação: entra pelo espelho e foca na amostra
        beam(probe, (110, y - 5), (430, y - 22), (430, y + 22), (110, y + 5))
        beam(probe, (430, y - 22), (690, y - 62), (690, y + 62), (430, y + 22))
        beam(probe, (690, y - 6), (830, y - 9), (830, y + 9), (690, y + 6))
        beam(exc, (238, 330), (262, 330), (262, y + 12), (238, y - 12))
        beam(exc, (238, y - 12), (430, y - 4), (430, y + 4), (262, y + 12))
        beam(exc, (430, y - 4), (640, y - 14), (640, y + 14), (430, y + 4))
        p.setPen(QtGui.QPen(C('#4a6fa5'), 5))
        p.drawLine(F(228, y - 22), F(272, y + 22))
        box(20, y - 22, 90, 44, '#f7dada')
        box(205, 330, 90, 40, '#d9f0de')
        box(418, y - 60, 24, 120, '#cfe4fb')
        box(636, y - 70, 10, 140, '#a9d9b4')
        pinhole()
        box(830, y - 26, 40, 52, '#e6e6e6')
        text(78, y - 84, 150, 'Laser de prova contínuo', '#b02020', True)
        text(250, 366, 420, 'Laser de excitação (modulado pelo SOI)', '#1a7a36', True)
        text(290, y - 100, 130, 'Espelho dicroico')
        text(430, y - 122, 140, 'Amostra', bold=True)
        text(430, y + 66, 170, 'Excitação estreita, prova larga')
        text(600, y + 82, 130, 'Filtro que barra a excitação', '#1a7a36')
        text(690, y - 144, 160, 'Furo no centro da prova')
        text(850, y - 86, 90, 'OPT101', bold=True)
        p.end()


class LensMixin:
    lens_settings = (('sp_lens_we', 'sp_lens_wp', 'sp_lens_v', 'sp_lens_pulses', 'sp_lens_dark', 'sp_lens_l', 'sp_lens_cs',
                      'sp_lens_dens', 'sp_lens_ns', 'sp_lens_dndt', 'sp_lens_alpha', 'sp_lens_e', 'sp_lens_nu', 'sp_lens_qpar',
                      'sp_lens_qpen'),
                     ('chk_lens_auto', 'chk_lens_free'), ('cmb_lens_mode', 'cmb_lens_sample', 'cmb_lens_model', 'cmb_lens_fluid'))

    def _lens_init(self):
        self.lens_state = None            # None, 'live' (ao vivo), 'settle' (espera o regime), 'run' (medindo), 'dark' (fundo)
        self.lens_avg = AverageAccumulator(RATE.FS)
        self.lens_dirty = False
        self.lens_cond = None             # (frequência, PWM, taxa) do começo: se mudar, a medida para
        self.lens_t0 = 0.0
        self.lens_dark = []
        self.lens_data = None             # (t, y, freq, info) da última medida ou do arquivo aberto
        self.lens_prep = None
        self.lens_result = None
        self.lens_job = None              # ajuste em andamento (thread)
        self.lens_file = None             # CSV da medida atual (o ajuste é gravado nele)
        self.lens_sim_key = None
        self.lens_check_t = 0.0
        self.lens_ref = None              # feixe único: pulso sem a amostra {t, y, f, pwm, file}
        self.lens_ref_run = False         # a medida em curso é a da referência
        self.lens_sides = {}              # feixe único: último D de cada lado do foco, nas mesmas condições

    # ----------------------------------------------------------------------------------------- tela
    def _build_lens_tab(self, tabs):
        page = QtWidgets.QWidget()
        self.lens_tab = page
        idx = tabs.addTab(page, 'Lente Térmica')
        tabs.setTabToolTip(idx, 'Lente térmica no tempo, só com o OPT101 (sem o microfone).')
        side = self._side_page(idx)

        def grid(sec):
            g = QtWidgets.QGridLayout()
            g.setContentsMargins(0, 0, 0, 0)
            g.setHorizontalSpacing(6)
            g.setVerticalSpacing(3)
            g.setColumnStretch(0, 1)
            sec.addLayout(g) if isinstance(sec, QtWidgets.QLayout) else sec.add(g)
            return g

        def field(g, label, w, tip=''):
            r = g.rowCount()
            lbl = QtWidgets.QLabel(label)
            for x in (lbl, w):
                x.setToolTip(tip)
            g.addWidget(lbl, r, 0)
            g.addWidget(w, r, 1)
            return w

        def button(text, slot, tip='', check=False):
            b = QtWidgets.QPushButton(text)
            b.setToolTip(tip)
            b.setCheckable(check)
            b.clicked.connect(slot)
            return b

        # 1. Montagem
        sec = self._side_section('1. Montagem', 'lens_setup', True, side)
        g = grid(sec)
        geo = self._lens_geometry
        self.cmb_lens_mode = QtWidgets.QComboBox()
        self.cmb_lens_mode.addItems(['Dois feixes', 'Feixe único'])
        self.cmb_lens_mode.setFixedWidth(120)
        self.cmb_lens_mode.currentIndexChanged.connect(self._lens_mode_changed)
        field(g, 'Montagem:', self.cmb_lens_mode,
              'Dois feixes: o laser do SOI excita e um segundo laser, contínuo, sonda. Mais sensível e mais preciso.\n'
              'Feixe único: o laser do SOI excita e sonda ao mesmo tempo. Mais simples de alinhar; o sinal só existe com o\n'
              'laser ligado, e a queda da potência dele durante o pulso entra em D (por isso a referência sem a amostra).')
        self.sp_lens_we = field(g, 'Raio da excitação (µm):', self._dspin(1, 5000, 50, 1, 1, geo),
                                'Raio 1/e² do feixe de excitação na amostra. D é proporcional ao quadrado dele:\n'
                                '5 % de erro no raio são 10 % em D.')
        self.lbl_lens_we = g.itemAtPosition(g.rowCount() - 1, 0).widget()
        self.sp_lens_wp = field(g, 'Raio da prova (µm):', self._dspin(1, 20000, 270, 1, 5, geo),
                                'Raio 1/e² do feixe de prova na amostra. Deve ser bem maior que o da excitação.')
        self.lens_dual_w = [g.itemAtPosition(g.rowCount() - 1, c).widget() for c in (0, 1)]       # só com dois feixes
        self.sp_lens_v = field(g, 'V (geometria):', self._dspin(-100, 100, 1.73, 3, 0.1, geo), V_TIP)
        self.cmb_lens_sample = QtWidgets.QComboBox()
        self.cmb_lens_sample.addItems([n for n, _ in soi_lente.SAMPLES])
        self.cmb_lens_sample.setFixedWidth(120)
        self.cmb_lens_sample.setCurrentIndex(len(soi_lente.SAMPLES) - 1)      # vidro, como as propriedades padrão do TL+TL-Fluid
        self.cmb_lens_sample.currentIndexChanged.connect(geo)
        field(g, 'Amostra parecida com:', self.cmb_lens_sample, 'Só para sugerir a frequência. Não entra no ajuste.')
        self.lbl_lens_geo = QtWidgets.QLabel('')
        self.lbl_lens_geo.setWordWrap(True)
        sec.add(self.lbl_lens_geo)
        row = sec.row().group()
        self.btn_lens_f = button('', self._lens_use_freq, 'Frequência em que a curva sobe e estabiliza dentro do pulso, para a amostra escolhida.\n'
                                 'No feixe único também aumenta a média para ~10 s de pulsos.')
        self.btn_lens_scheme = button('Esquema', lambda: self._lens_show(self.btn_lens_scheme.isChecked()),
                                      'Mostra o desenho da montagem.', True)
        row.addWidget(self.btn_lens_f)
        row.addWidget(self.btn_lens_scheme)

        # 2. Medida
        sec = self._side_section('2. Medida', 'lens_run', True, side)
        g = grid(sec)
        self.sp_lens_dark = field(g, 'Fundo (ADC):', self._dspin(0, ADC_FULL_SCALE, 0, 1, 1, None),
                                  'Nível do OPT101 sem o feixe de prova, descontado do sinal. Sem ele, θ sai menor.')
        self.lens_dual_w += [g.itemAtPosition(g.rowCount() - 1, c).widget() for c in (0, 1)]
        self.sp_lens_pulses = field(g, 'Pulsos na média:', self._dspin(1, 1000, 20, 0, 1, None))
        row = sec.row()
        self.btn_lens_dark = button('Medir fundo', lambda: self._lens_start('dark'),
                                    'Bloqueie o feixe de prova e clique: mede o nível por 1 s.')
        self.btn_lens_ref = button('Medir referência', lambda: self._lens_start('ref'),
                                   'Tire a amostra e clique: mede o pulso do próprio laser, na mesma frequência e no mesmo PWM.\n'
                                   'As medidas seguintes são divididas por ele. Refaça se mudar a frequência ou o PWM.')
        self.btn_lens_live = button('Ao vivo', lambda: self._lens_start('live'),
                                    'Mostra cada pulso na hora, para alinhar o furo no centro da prova.', True)
        self.btn_lens_run = button('▶ Medir', lambda: self._lens_start('settle'),
                                   'Espera o regime, faz a média dos pulsos e salva o CSV na pasta Medidas.')
        self.btn_lens_run.setStyleSheet('QPushButton{font-weight:bold;background:#d4edda;border:1px solid #2e7d32;border-radius:4px;'
                                        'padding:3px 12px;}QPushButton:hover{background:#b8e0c2;}'
                                        'QPushButton:disabled{background:#eeeeee;color:#888888;}')
        self.lens_dual_w.append(self.btn_lens_dark)
        for b in (self.btn_lens_dark, self.btn_lens_ref, self.btn_lens_live, self.btn_lens_run):
            row.group().addWidget(b)

        # 3. Ajuste
        sec = self._side_section('3. Ajuste', 'lens_fit', True, side)
        g = grid(sec)
        self.cmb_lens_model = QtWidgets.QComboBox()
        self.cmb_lens_model.addItems(['Shen', 'TL+TL-Fluid'])
        self.cmb_lens_model.setFixedWidth(120)
        field(g, 'Modelo:', self.cmb_lens_model,
              'Shen: fórmula clássica, para |θ| até ~0,1; não precisa das propriedades da amostra.\n'
              'TL+TL-Fluid: inclui a lente no fluido em volta (Malacarne et al., 2011) e vale para θ maior.\n'
              'Os dois são os do TMTL2, com a correção dos pulsos anteriores.')
        self.lens_props = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(self.lens_props)
        lay.setContentsMargins(0, 0, 0, 0)
        pg_ = grid(lay)
        self.cmb_lens_fluid = QtWidgets.QComboBox()
        self.cmb_lens_fluid.addItems(list(soi_lente.FLUIDS))
        self.cmb_lens_fluid.setFixedWidth(120)
        field(pg_, 'Fluido em volta:', self.cmb_lens_fluid)
        d = soi_lente.LLAM_DEFAULTS
        for name, label, lo, hi, val, dec, step in (
                ('l', 'Espessura (mm):', 0.001, 100, d['l'] * 1e3, 3, 0.1), ('cs', 'c (J/kg·K):', 1, 20000, d['cs'], 0, 10),
                ('dens', 'ρ (kg/m³):', 1, 30000, d['dens'], 0, 10), ('ns', 'n:', 1, 5, d['ns'], 3, 0.01),
                ('dndt', 'dn/dT (10⁻⁶/K):', -2000, 2000, d['dndts'], 2, 0.1),
                ('alpha', 'α térmica (10⁻⁶/K):', 0, 2000, d['coefexp'], 2, 0.1), ('e', 'E (GPa):', 0, 2000, d['E'], 1, 1),
                ('nu', 'Poisson:', 0, 0.499, d['nu'], 3, 0.01),
                ('qpar', 'q∥ (1/GPa):', -0.1, 0.1, d['qpar'], 5, 1e-4), ('qpen', 'q⊥ (1/GPa):', -0.1, 0.1, d['qpen'], 5, 1e-4)):
            setattr(self, 'sp_lens_' + name, field(pg_, label, self._dspin(lo, hi, val, dec, step, None)))
        self.chk_lens_free = QtWidgets.QCheckBox('Ajustar também o θ do fluido')
        self.chk_lens_free.setToolTip('Desmarcado (recomendado): o θ do fluido segue o da amostra pelo dn/dT conhecido do fluido.\n'
                                      'Marcado: os dois são ajustados. Eles se confundem, e D sai com incerteza maior.')
        lay.addWidget(self.chk_lens_free)
        self.lens_props.setVisible(False)
        self.cmb_lens_model.currentIndexChanged.connect(lambda i: self.lens_props.setVisible(i == 1))
        sec.add(self.lens_props)
        self.chk_lens_auto = QtWidgets.QCheckBox('Ajustar ao terminar a medida')
        self.chk_lens_auto.setChecked(True)
        sec.add(self.chk_lens_auto)
        row = sec.row()
        self.btn_lens_fit = button('Ajustar', self.lens_fit)
        self.btn_lens_open = button('Abrir CSV...', self.lens_open, 'Abre um CSV de lente térmica ou do Valor Médio para ajustar de novo.')
        self.btn_lens_save = button('Salvar', lambda: self._lens_save(new=True), 'Grava os dados e o ajuste atual num arquivo novo.')
        for b in (self.btn_lens_fit, self.btn_lens_open, self.btn_lens_save):
            row.group().addWidget(b)

        # Área principal: faixa de conferência, gráficos (ou o esquema) e resultado
        root = QtWidgets.QVBoxLayout(page)
        root.setContentsMargins(6, 6, 6, 6)
        self.lens_bar = ChipBar(('freq', 'pwm', 'level', 'dark', 'ref'))
        self.lens_chips = self.lens_bar.chips
        root.addWidget(self.lens_bar)
        self.lbl_lens_step = soi_layout.no_widen(QtWidgets.QLabel(''))
        self.lbl_lens_step.setStyleSheet('font-weight:bold;padding:2px;')
        root.addWidget(self.lbl_lens_step)
        self.lens_stack = QtWidgets.QStackedWidget()
        root.addWidget(self.lens_stack, 1)
        self.lens_scheme = LensScheme()
        self.lens_stack.addWidget(self.lens_scheme)
        plots = QtWidgets.QWidget()
        pl = QtWidgets.QVBoxLayout(plots)
        pl.setContentsMargins(0, 0, 0, 0)
        self.lens_plots = plots
        self.plot_lens = pg.PlotWidget()
        self.plot_lens_res = pg.PlotWidget()
        for w in (self.plot_lens, self.plot_lens_res):
            it = w.getPlotItem()
            it.showGrid(x=True, y=True, alpha=0.25)
            it.hideButtons()
            it.getAxis('left').setWidth(70)
            it.getAxis('left').enableAutoSIPrefix(False)
        self.plot_lens.getPlotItem().setLabel('left', 'Sinal / sinal antes do pulso')
        self.plot_lens.getPlotItem().getAxis('bottom').setStyle(showValues=False)
        self.plot_lens_res.getPlotItem().setLabel('left', 'Resíduo (%)')
        self.plot_lens_res.getPlotItem().setLabel('bottom', 'Tempo desde que o laser liga', units='s')
        self.plot_lens_res.setXLink(self.plot_lens)
        pl.addWidget(self.plot_lens, 4)
        pl.addWidget(self.plot_lens_res, 1)
        self.lens_on = pg.LinearRegionItem([0, 1], movable=False, brush=pg.mkBrush(60, 170, 90, 28), pen=pg.mkPen(None))
        self.lens_on.setZValue(-20)
        self.plot_lens.addItem(self.lens_on, ignoreBounds=True)
        self.c_lens = self.plot_lens.plot(pen=pg.mkPen((90, 120, 190), width=1))
        self.c_lens_pts = self.plot_lens.plot(pen=None, symbol='o', symbolSize=5, symbolBrush=(31, 95, 191), symbolPen=None)
        self.c_lens_fit = self.plot_lens.plot(pen=pg.mkPen((255, 110, 0), width=2.5))
        self.c_lens_res = self.plot_lens_res.plot(pen=None, symbol='o', symbolSize=4, symbolBrush=(31, 95, 191), symbolPen=None)
        self.plot_lens_res.addItem(pg.InfiniteLine(0, angle=0, pen=pg.mkPen((255, 110, 0), width=1.5)))
        self.lens_stack.addWidget(plots)
        self.lbl_lens_result = QtWidgets.QLabel('')
        self.lbl_lens_result.setTextFormat(QtCore.Qt.TextFormat.RichText)
        self.lbl_lens_result.setWordWrap(True)
        self.lbl_lens_result.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_lens_result.setStyleSheet('background:#f5f8fd;border:1px solid #c8d4e8;border-radius:4px;padding:6px;')
        self.lbl_lens_result.setVisible(False)
        root.addWidget(self.lbl_lens_result)
        self._lens_show(True)
        self._lens_mode_changed()
        self._lens_buttons()

    def _lens_single(self):
        return self.cmb_lens_mode.currentIndex() == 1

    def _lens_mode_changed(self, *_):
        '''Dois feixes ou feixe único: campos, botões e desenho de cada montagem.'''
        if not hasattr(self, 'lens_scheme'):
            return
        one = self._lens_single()
        if self.lens_state is not None:
            self._lens_stop('Medida da lente térmica interrompida: a montagem mudou.')
        for w in self.lens_dual_w:
            w.setVisible(not one)
        self.btn_lens_ref.setVisible(one)
        self.lens_scheme.single = one
        self.lbl_lens_we.setText('Raio do feixe (µm):' if one else 'Raio da excitação (µm):')
        self.plot_lens.getPlotItem().setLabel('left', 'Sinal / sinal no início do pulso' if one else 'Sinal / sinal antes do pulso')
        self.lens_scheme.update()
        if self.lens_result is not None or self.lens_prep is not None:      # os dados na tela eram da outra montagem
            self.lens_data = self.lens_prep = self.lens_result = self.lens_file = None
            self._lens_clear()
        self._lens_show(True)
        self._lens_geometry()
        self._lens_buttons()

    def _lens_clear(self):
        self.lbl_lens_result.setVisible(False)
        for c in (self.c_lens, self.c_lens_pts, self.c_lens_fit, self.c_lens_res):
            c.setData([], [])

    def _lens_ref_now(self):
        '''Referência que vale para os dados da tela (ou para as condições atuais), ou None.'''
        r = self.lens_ref
        if r is None or not self._lens_single():
            return None
        f, pwm = (self.lens_data[2], self.lens_data[3].get('PWM_pct')) if self.lens_data else (actual_mod_freq(self.ref_freq), f'{self.laser_power:g}')
        return r if abs(r['f'] / f - 1) < 1e-4 and (pwm is None or str(pwm) == r['pwm']) else None

    def _lens_show(self, scheme):
        self.lens_stack.setCurrentIndex(0 if scheme else 1)
        self.btn_lens_scheme.setChecked(scheme)

    def _lens_num(self, v, dec=3):
        return f'{v:.{dec}g}'.replace('.', ',')

    def _lens_fluid(self):
        return list(soi_lente.FLUIDS)[max(self.cmb_lens_fluid.currentIndex(), 0)]

    def _lens_params(self, props=None):
        '''Parâmetros fixos do ajuste, em SI, a partir dos campos (props: com as propriedades; None = se o modelo pede).'''
        we = self.sp_lens_we.value() * 1e-6
        p = dict(w0=we, m=1.0 if self._lens_single() else (self.sp_lens_wp.value() * 1e-6 / we) ** 2, v=self.sp_lens_v.value())
        if props or props is None and self.cmb_lens_model.currentIndex() == 1:
            p.update(soi_lente.FLUIDS[self._lens_fluid()])
            p.update(l=self.sp_lens_l.value() * 1e-3, cs=self.sp_lens_cs.value(), dens=self.sp_lens_dens.value(),
                     ns=self.sp_lens_ns.value(), dndts=self.sp_lens_dndt.value(), coefexp=self.sp_lens_alpha.value(),
                     E=self.sp_lens_e.value(), nu=self.sp_lens_nu.value(), qpar=self.sp_lens_qpar.value(),
                     qpen=self.sp_lens_qpen.value())
        return p

    def _lens_expected(self):
        p = self._lens_params()
        return p, soi_lente.SAMPLES[max(self.cmb_lens_sample.currentIndex(), 0)][1]

    def _lens_geometry(self, *_):
        p, d = self._lens_expected()
        one = self._lens_single()
        v = p['v'] if abs(p['v']) > 0.05 else 0.05
        self.lens_f_sug = soi_lente.suggest_freq(p['w0'], d, p['m'], v, *((LENS_FMAX_SINGLE,) if one else ()))
        tc = soi_lente.t_char(p['w0'], d) * 1e3
        if abs(p['v']) < 0.05:
            warn = ' <span style="color:#a86400;">(no foco não há sinal)</span>'
        else:
            warn = ' <span style="color:#a86400;">(prova pouco maior que a excitação)</span>' if p['m'] < 3 and not one else ''
        self.lbl_lens_geo.setText(f'm = {self._lens_num(p["m"])}{warn}; t_c esperado: {self._lens_num(tc)} ms')
        self.btn_lens_f.setText(f'Usar {self._lens_num(self.lens_f_sug, 4)} Hz')
        self.lens_check_t = 0.0

    def _lens_use_freq(self):
        self.sp_freq.setValue(self.lens_f_sug)
        if self._lens_single():             # sinal menor e pulsos curtos: média de ~10 s
            self.sp_lens_pulses.setValue(max(self.sp_lens_pulses.value(), 10 * round(self.lens_f_sug)))

    # --------------------------------------------------------------------------------------- medida
    def _lens_busy_reason(self):
        if not self.link.connected and not self.simulating:
            return 'Conecte o STM32 antes de medir.'
        if self.ext_mode:
            return 'A lente térmica usa a modulação eletrônica: mude o trigger em Configurações.'
        if self.sweep_active or self.dual_active or self.series_tab.runner.active:
            return 'Termine ou cancele a medida em andamento antes.'
        if self.ref_freq <= 0:
            return 'Escolha uma frequência em Excitação.'
        return ''

    def _lens_start(self, state):
        '''Liga ou desliga um dos modos: live (ao vivo), settle (medir), ref (medir a referência) ou dark (fundo).'''
        cur = self.lens_state
        if cur is not None:
            self._lens_stop()
            if cur == state or cur == 'run' or cur == 'settle':
                return
        ref = state == 'ref'
        state = 'settle' if ref else state
        why = self._lens_busy_reason()
        if not why and state == 'settle' and self.laser_power <= 0:
            why = 'O PWM está em 0 %: ligue a excitação.'
        if why:
            self.flash(why, 5.0)
            self._lens_buttons()
            return
        self.lens_ref_run = ref
        self.lens_state = state
        self.lens_t0 = time.perf_counter()
        self.lens_cond = (self.ref_freq, self.laser_power, RATE.FS)
        self.lens_dark = []
        self.lens_lost0 = self.link.opt_lost_samples
        self.lens_avg = a = AverageAccumulator(RATE.FS)
        a.pre = int(round(LENS_PRE * 0.5 / self.ref_freq * RATE.FS))
        a.pulses = 1 if state == 'live' else int(self.sp_lens_pulses.value())
        if state != 'dark':
            self.lens_result = self.lens_prep = self.lens_data = self.lens_file = None
            self._lens_clear()
            self._lens_show(False)
        self._lens_buttons()

    def _lens_stop(self, why=''):
        self.lens_state = None
        self.lens_dirty = False
        self._lens_buttons()
        if why:
            self.flash(why, 6.0)

    def _lens_buttons(self):
        st = self.lens_state
        self.btn_lens_live.setChecked(st == 'live')
        self.btn_lens_run.setText('■ Parar' if st in ('settle', 'run') and not self.lens_ref_run else '▶ Medir')
        self.btn_lens_dark.setText('Medindo...' if st == 'dark' else 'Medir fundo')
        self.btn_lens_ref.setText('■ Parar' if st in ('settle', 'run') and self.lens_ref_run else 'Medir referência')
        have = self.lens_data is not None and st in (None, 'dark')
        self.btn_lens_fit.setText('Cancelar ajuste' if self.lens_job else 'Ajustar')
        self.btn_lens_fit.setEnabled(have)
        self.btn_lens_save.setEnabled(have and not self.lens_job)
        self.btn_lens_open.setEnabled(st is None and not self.lens_job)

    def _lens_push(self, adc, ref):
        '''Amostras novas do OPT101 (chamado pelo timer da janela com um modo ligado).'''
        if self.lens_cond != (self.ref_freq, self.laser_power, RATE.FS):
            if self.lens_state == 'live':
                self._lens_start('live')            # desliga e religa nas condições novas
                self._lens_start('live')
            else:
                self._lens_stop('Medida da lente térmica interrompida: a frequência, o PWM ou a sobreamostragem mudou.')
            return
        if self.lens_state == 'dark':
            self.lens_dark.append(np.array(adc, dtype=np.float64))
            return
        if self.lens_state == 'settle':
            # A soma dos pulsos anteriores supõe regime: deixa passar pelo menos dois ciclos
            if time.perf_counter() - self.lens_t0 < max(1.0, 2.0 / self.ref_freq):
                return
            self.lens_state = 'run'
        if self.lens_avg.push(adc, ref) or self.lens_avg.count:
            self.lens_dirty = True
        if self.lens_state == 'run' and len(self.lens_avg.values):
            self._lens_done()

    def _lens_time(self, n):
        # A amostra em que o laser aparece ligado está, em média, opt_ref_delay depois da borda da luz
        return (np.arange(n) - self.lens_avg.pre) / RATE.FS + opt_ref_delay()

    def _lens_done(self):
        y = np.array(self.lens_avg.values)
        f = actual_mod_freq(self.ref_freq)
        info = {'Frequencia_Hz': f'{f:.6f}', 'PWM_pct': f'{self.laser_power:g}', 'Pulsos': self.lens_avg.pulses, 'OSR': self.osr,
                'Fundo_ADC': f'{self.sp_lens_dark.value():g}'}
        lost = self.link.opt_lost_samples - self.lens_lost0 if self.link.connected else 0
        if lost:
            info['Perdas_USB_amostras'] = lost
        if self.simulating:
            info['Simulado'] = 'sim'
        one = self._lens_single()
        info['Montagem'] = 'feixe unico' if one else 'dois feixes'
        if one:
            info.pop('Fundo_ADC')
        self.lens_state, self.lens_dirty = None, False
        if self.lens_ref_run:
            self._lens_ref_done(self._lens_time(len(y)), y, f, info)
            return
        self.lens_data = (self._lens_time(len(y)), y, f, info)
        self._lens_prepare()
        self._lens_save(new=True)
        self._lens_buttons()
        if lost:
            self.flash(f'A USB perdeu {lost} amostras durante a medida: repita se a curva tiver degraus.', 8.0)
        if self.chk_lens_auto.isChecked() and self.lens_prep:
            self.lens_fit()

    def _lens_ref_done(self, t, y, f, info):
        '''Feixe único: guarda (e grava) o pulso sem a amostra e mostra quanto o laser varia nele.'''
        self.lens_ref_run = False
        self._lens_buttons()
        try:
            p = soi_lente.prepare_single(t, y, f)
        except ValueError as e:
            self.flash(str(e), 8.0)
            return
        n = max(1, len(p['y']) // 10)
        drop = 100.0 * (float(np.average(p['y'][-n:], weights=p['n'][-n:])) / float(np.average(p['y'][:n], weights=p['n'][:n])) - 1.0)
        now = datetime.now()
        path = os.path.join(self._save_dir(), self._stem(f"LenteTermica_referencia_{self.ref_freq:g}Hz_{now.strftime('%Y%m%d_%H%M%S')}") + '.csv')
        self.lens_ref = dict(t=t, y=y, f=f, pwm=info['PWM_pct'], file=os.path.basename(path), drop=drop)
        self._lens_draw(*p['full'], f)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            soi_lente.save_csv(path, now.strftime('%Y-%m-%d %H:%M:%S'), t, y, dict(info, Referencia_sem_amostra='sim', Variacao_no_pulso_pct=f'{drop:.2f}'))
            self._session_add(path)
            self.flash(f'Referência salva: {path}', 6.0)
        except OSError as e:
            self.flash(f'Erro ao salvar: {e}', 8.0)
        self.lens_check_t = 0.0

    def _lens_prepare(self):
        t, y, f, info = self.lens_data
        self.lens_prep = None
        one = self._lens_single()
        try:
            if one:
                r = self._lens_ref_now()
                self.lens_prep = soi_lente.prepare_single(t, y, f, (r['t'], r['y']) if r else None)
                info.pop('Referencia', None)
                if r:
                    info['Referencia'] = r['file']
            else:
                self.lens_prep = soi_lente.prepare(t, y, f, self.sp_lens_dark.value())
        except ValueError as e:
            self.flash(str(e), 8.0)
            self._lens_draw(t, y if one else y - self.sp_lens_dark.value(), f)
            return False
        self._lens_draw(*self.lens_prep['full'], f)
        self.c_lens_pts.setData(self.lens_prep['t'], self.lens_prep['y'])
        return True

    def _lens_draw(self, t, y, f):
        t, y = np.asarray(t), np.asarray(y)
        one = self._lens_single()
        if one:                                     # feixe único: só o trecho com o laser ligado
            m = np.isfinite(y) & (t > 0) & (t < 0.5 / f)
            t, y = t[m], y[m]
            if len(t) < 2:
                return
        k = max(1, len(t) // 1500)                  # só o desenho: média de k pontos
        n = len(t) // k * k
        t, y = np.asarray(t)[:n].reshape(-1, k).mean(1), np.asarray(y)[:n].reshape(-1, k).mean(1)
        self.c_lens.setData(t, y)
        self.lens_on.setRegion([0.0, 0.5 / f])
        self.plot_lens.setXRange(0.0 if one else float(t[0]), (0.5 if one else 1.0) / f, padding=0.01)
        lo, hi = float(y.min()), float(y.max())
        self.plot_lens.setYRange(lo, hi, padding=0.08 if hi > lo else 0.5)

    def _lens_tick(self, now):
        '''Desenho, faixa de conferência, simulação e fim do ajuste (chamado a cada quadro).'''
        shown = self.tabs.currentWidget() is self.lens_tab
        if self.simulating:
            self._lens_sim(shown or self.lens_state in ('live', 'settle', 'run'))
        job = self.lens_job
        if job is not None and not job['thread'].is_alive():
            self.lens_job = None
            self._lens_fit_done(job)
        if self.lens_state == 'dark' and now - self.lens_t0 >= 1.0 and self.lens_dark:
            v = float(np.concatenate(self.lens_dark).mean())
            self._lens_stop()
            if v > 0.15 * self._sat_counts():
                self.flash('Fundo não gravado: o sinal está alto demais. Bloqueie o feixe de prova e meça de novo.', 7.0)
            else:
                self.sp_lens_dark.setValue(v)
                self.flash('Fundo medido.', 4.0)
        if self.lens_dirty and shown:
            self.lens_dirty = False
            a = self.lens_avg
            y = a.values if self.lens_state == 'live' else a.sum / a.count if a.count else None
            if y is not None and len(y) and self._lens_single():
                try:
                    self._lens_draw(*soi_lente.prepare_single(self._lens_time(len(y)), y, self.ref_freq)['full'], self.ref_freq)
                except ValueError:
                    pass
            elif y is not None and len(y):
                y = y - self.sp_lens_dark.value()
                ref = float(y[:max(1, a.pre)].mean())
                self._lens_draw(self._lens_time(len(y)), y / ref if ref > 0 else y, self.ref_freq)
        if shown and now - self.lens_check_t >= 0.5:
            self.lens_check_t = now
            self._lens_check()

    def _lens_check(self):
        '''Faixa de cima: o que está pronto para medir e o que falta.'''
        p, d = self._lens_expected()
        f = self.ref_freq
        one = self._lens_single()
        n = 0.5 / max(f, 1e-3) / soi_lente.t_signal(p['w0'], d, p['m'], p['v'] if abs(p['v']) > 0.05 else 0.05)
        hum = soi_lente.mains_left(f, self.sp_lens_pulses.value()) > 0.3 if f > 0 else False
        self.lens_bar.set('freq', f'{self._lens_num(f, 4)} Hz' + (': 60 Hz não sai na média' if hum else ''), 1.5 <= n <= 60 and not hum,
                        f'O laser fica ligado por {n:.1f} tempos de meia subida (bom: de 1,5 a 60). Muito curto: a curva não dobra e D sai mal\n'
                        'determinado. Muito longo: poucos pontos na subida. Se f divide 60 Hz (1; 1,5; 2 Hz...), a rede se repete igual em\n'
                        'todos os pulsos e a média não a tira: use a frequência sugerida.')
        self.lens_bar.set('pwm', f'PWM {self.laser_power:g} %', self.laser_power >= 100,
                        'Use 100 %: abaixo disso a portadora de 5 kHz aparece no sinal. Para variar a potência, use um atenuador.')
        peak = max((v for _, v in self.peak_hist), default=0.0)
        pct = peak / self._sat_counts() * 100.0
        on = self.link.connected or self.simulating
        self.lens_bar.set('level', f'Sinal: {pct:.0f} % do teto' if on else 'Sem sinal', (15 <= pct < OPT_PCT_RED) if on else None,
                        'Pico do OPT101. Bom: de 15 a 80 % do teto. Acima, o sinal satura; abaixo, o ruído pesa.')
        dark = self.sp_lens_dark.value()
        if one:
            self.lens_bar.set('dark', 'Fundo automático', True, 'No feixe único, o sinal com o laser desligado é o próprio fundo.')
            r, ok = self.lens_ref, self._lens_ref_now() is not None
            self.lens_bar.set('ref', 'Sem referência' if r is None else f"Referência: laser {r['drop']:+.1f} %".replace('.', ',') if ok else
                              'Referência de outra frequência ou PWM', ok,
                              'Pulso do laser sem a amostra. A medida é dividida por ele, o que desconta a variação da potência\n'
                              'durante o pulso (o número da etiqueta). Use "Medir referência" na mesma frequência e no mesmo PWM.')
        else:
            self.lens_bar.set('ref', '')
            self.lens_bar.set('dark', f'Fundo: {dark:.0f}' if dark > 0 else 'Fundo não medido', dark > 0,
                              'Bloqueie o feixe de prova e use "Medir fundo".')
        st = self.lens_state
        if st == 'dark':
            s = 'Medindo o fundo (feixe de prova bloqueado)...'
        elif st == 'live':
            s = 'Ao vivo: alinhe o furo no centro do feixe.' if one else 'Ao vivo: alinhe o furo no centro do feixe de prova (sinal máximo).'
        elif st == 'settle':
            s = 'Esperando o aquecimento periódico estabilizar...'
        elif st == 'run':
            rest = (self.lens_avg.pulses - self.lens_avg.count) / max(f, 0.1)
            s = ('Referência, sem a amostra: ' if self.lens_ref_run else 'Medindo: ') + f'{self.lens_avg.count}/{self.lens_avg.pulses} pulsos, restante {self._fmt_time(rest)}'
        elif self.lens_job:
            s = 'Ajustando...'
        elif self.lens_file:
            s = f'Arquivo: {os.path.basename(self.lens_file)}'
        elif self.lens_data is not None:
            s = f"Arquivo aberto: {self.lens_data[3].get('_arquivo', '')}"
        else:
            s = ('Meça a referência sem a amostra, ponha a amostra e clique em Medir.' if one else
                 'Confira a montagem, meça o fundo, alinhe ao vivo e clique em Medir.')
        self.lbl_lens_step.setText(s)

    def _lens_sim(self, on):
        '''Simulado: com a aba em uso, o OPT101 vê a lente da amostra escolhida em Montagem, com a geometria e as propriedades dos
        campos (modelo TL+TL-Fluid com o fluido em volta).'''
        if not on:
            if self.lens_sim_key is not None:
                self.lens_sim_key = self.simulator.lens = None
            return
        p = dict(soi_lente.LLAM_DEFAULTS, **self._lens_params(True), d=self._lens_expected()[1],
                 ths=LENS_SIM_THS * self.laser_power / 100.0)
        key = (self.ref_freq, *p.values(), self.cmb_lens_fluid.currentIndex(), self._lens_single(),
               self.lens_ref_run and self.lens_state is not None)
        if key == self.lens_sim_key or self.ref_freq <= 0:
            return
        self.lens_sim_key = key
        T = 1.0 / actual_mod_freq(self.ref_freq)
        p['thf'] = soi_lente.tied_thf(p, soi_lente.FLUID_DNDT[self._lens_fluid()])
        g = np.r_[np.geomspace(1e-6, 1.0 - 1e-9, 150)] * 0.5
        x = np.r_[g, 0.5 + g]
        c = np.ones(len(x)) if key[-1] else soi_lente.curve(soi_lente.LLAM, x * T, p, 0.5 * T, T)
        if self._lens_single():             # o feixe apaga na segunda metade e a potência cai um pouco enquanto o laser esquenta
            drop, tau = LENS_SIM_DROP
            c = np.where(x < 0.5, c * (1.0 - drop * soi_lente._train_exp(1.0 / tau, x * T, 0.5 * T, T)), 0.0) * self.laser_power / 100.0
        self.simulator.lens = (x, c)

    # --------------------------------------------------------------------------------------- ajuste
    def lens_fit(self):
        if self.lens_job:
            self.lens_job['cancel'] = True
            return
        if self.lens_data is None or not self._lens_prepare():     # o fundo pode ter mudado
            return
        key = soi_lente.LLAM if self.cmb_lens_model.currentIndex() == 1 else soi_lente.SHEN
        dndtf = None if self.chk_lens_free.isChecked() else soi_lente.FLUID_DNDT[self._lens_fluid()]
        job = {'cancel': False, 'prep': self.lens_prep, 'params': self._lens_params()}

        def run():
            try:
                job['result'] = soi_lente.fit(key, job['prep'], job['params'], dndtf, lambda: job['cancel'])
            except InterruptedError:
                job['error'] = 'Ajuste cancelado.'
            except Exception as e:
                job['error'] = f'Falha no ajuste: {e}'
        self.lens_result = None
        self.c_lens_fit.setData([], [])
        self.c_lens_res.setData([], [])
        self.lbl_lens_result.setVisible(False)
        job['thread'] = threading.Thread(target=run, daemon=True)
        self.lens_job = job
        job['thread'].start()
        self.lens_check_t = 0.0
        self._lens_buttons()

    def _lens_fit_done(self, job):
        self._lens_buttons()
        if job['prep'] is not self.lens_prep:        # outra medida começou enquanto o ajuste rodava
            return
        if 'error' in job:
            self.flash(job['error'], 8.0)
            return
        r = self.lens_result = job['result']
        prep = self.lens_prep
        self.c_lens_fit.setData(*soi_lente.dense(r, prep))
        res = 100.0 * (prep['y'] - r['curve'])
        self.c_lens_res.setData(prep['t'], res)
        m = max(float(np.abs(res).max()), 1e-6)
        self.plot_lens_res.setYRange(-m, m, padding=0.1)
        self.lbl_lens_result.setText(self._lens_result_html(r) + self._lens_two_sides(r))
        self.lbl_lens_result.setVisible(True)
        if self.lens_file:
            self._lens_save()

    def _lens_two_sides(self, r):
        '''Feixe único: D dos dois lados do foco (V e -V). A queda do laser erra D em sentidos opostos; a média a cancela em parte.'''
        if not self._lens_single() or r['params']['v'] == 0:
            return ''
        v, d = r['params']['v'], r['params']['d']
        key = (self.ed_sample.text().strip(), r['key'], self.sp_lens_we.value(), round(self.lens_data[2], 2), round(abs(v), 2))
        if self.lens_sides.get('key') != key:
            self.lens_sides = {'key': key}
        self.lens_sides[v > 0] = d
        if len(self.lens_sides) < 3:
            return ''
        a, b = self.lens_sides[True], self.lens_sides[False]
        ex = int(np.floor(np.log10((a + b) / 2)))
        sup = str(ex).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))
        k = 10.0 ** -ex
        return ('<br>' + f'<b>Dois lados do foco:</b> D = {a * k:.2f} (V > 0) e {b * k:.2f} (V < 0); média {(a + b) / 2 * k:.2f} × 10{sup} m²/s, '
                f'diferença {100 * abs(a - b) / ((a + b) / 2):.1f} %'.replace('.', ',').replace('V <', 'V &lt;').replace('V >', 'V &gt;'))

    def _lens_result_html(self, r):
        p, s = r['params'], r['sigma']

        def pm(v, e, k=1.0):
            dec = int(np.clip(1 - np.floor(np.log10(max(abs(e * k), 1e-12))), 0, 6)) if np.isfinite(e) and e > 0 else 4
            return f'{v * k:.{dec}f} ± {e * k:.{dec}f}'.replace('.', ',')
        ex = int(np.floor(np.log10(p['d'])))
        sup = str(ex).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))
        out = [f"<span style='font-size:15px;'><b>D = ({pm(p['d'], s['d'], 10.0 ** -ex)}) × 10{sup} m²/s</b></span>"]
        if r['key'] == soi_lente.SHEN:
            out.append(f"<b>θ = {pm(p['th'], s['th'])} rad</b>")
        else:
            out.append(f"<b>θ amostra = {pm(p['ths'], s['ths'])} × 10⁶ K/m</b>")
            if 'thf' in s:
                out.append(f"θ fluido = {pm(p['thf'], s['thf'])} W/(K·m²)")
        out += [f"t_c = {self._lens_num(r['tc'] * 1e3)} ms", f"R² = {r['r2']:.5f}".replace('.', ','), soi_lente.TITLES[r['key']]]
        html = ' &nbsp;|&nbsp; '.join(out)
        html += "<br><span style='color:#666;'>± é só o erro do ajuste; os erros dos raios e de V não entram.</span>"
        for w in r['warnings']:
            html += f"<br><span style='color:#a86400;'>⚠ {w}</span>"
        return html

    # ------------------------------------------------------------------------------------- arquivos
    _LENS_KEYS = (('Raio_excitacao_um', 'sp_lens_we'), ('Raio_prova_um', 'sp_lens_wp'), ('V', 'sp_lens_v'), ('Fundo_ADC', 'sp_lens_dark'))
    _LENS_PROPS = (('Espessura_mm', 'sp_lens_l'), ('c_J_kgK', 'sp_lens_cs'), ('Densidade_kg_m3', 'sp_lens_dens'), ('n', 'sp_lens_ns'),
                   ('dndT_1e-6_K', 'sp_lens_dndt'), ('Alfa_termica_1e-6_K', 'sp_lens_alpha'), ('E_GPa', 'sp_lens_e'),
                   ('Poisson', 'sp_lens_nu'), ('q_paralelo_1_GPa', 'sp_lens_qpar'), ('q_perpendicular_1_GPa', 'sp_lens_qpen'))

    def _lens_save(self, new=False):
        if self.lens_data is None:
            return
        t, y, f, info = self.lens_data
        now = datetime.now()
        if new or not self.lens_file:
            folder = self._save_dir()
            os.makedirs(folder, exist_ok=True)
            self.lens_file = os.path.join(folder, self._stem(f"LenteTermica_{self.ref_freq if '_arquivo' not in info else f:g}Hz_"
                                                             f"{now.strftime('%Y%m%d_%H%M%S')}") + '.csv')
        info = {k: v for k, v in info.items() if not k.startswith(('_', 'Ajuste'))}
        info.setdefault('Amostra', self.ed_sample.text().strip())
        one = self._lens_single()
        info['Montagem'] = 'feixe unico' if one else 'dois feixes'
        info.update((k, f'{getattr(self, w).value():g}') for k, w in self._LENS_KEYS if not (one and w in ('sp_lens_wp', 'sp_lens_dark')))
        r = self.lens_result
        if r is not None and r['key'] == soi_lente.LLAM:
            info.update((k, f'{getattr(self, w).value():g}') for k, w in self._LENS_PROPS)
            info['Fluido'] = self._lens_fluid()
        try:
            soi_lente.save_csv(self.lens_file, now.strftime('%Y-%m-%d %H:%M:%S'), t, y, info, r, self.lens_prep)
            png = self.lens_file[:-4] + '.png'
            self._grab_hidden(self.lens_plots).save(png)
            self._session_add(self.lens_file, png)
            self.flash(f'Salvo: {self.lens_file}', 6.0)
        except Exception as e:
            self.flash(f'Erro ao salvar: {e}', 8.0)

    def lens_open(self, _=False, path=None):
        if path is None:
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, 'Abrir CSV', MEDIDAS_DIR, 'CSV (*.csv)')
        if not path:
            return
        try:
            t, y, f, info = soi_lente.load_csv(path)
        except (OSError, ValueError) as e:
            self.flash(str(e), 8.0)
            return
        if 'Montagem' in info or 'Raio_prova_um' in info:
            self.cmb_lens_mode.setCurrentIndex(int(info.get('Montagem') == 'feixe unico'))
        if info.get('Referencia'):
            try:
                tr_, yr, fr, ir = soi_lente.load_csv(os.path.join(os.path.dirname(path), os.path.basename(info['Referencia'])))
                self.lens_ref = dict(t=tr_, y=yr, f=fr, pwm=ir.get('PWM_pct', ''), file=os.path.basename(info['Referencia']),
                                     drop=float(ir.get('Variacao_no_pulso_pct', 'nan')))
            except (OSError, ValueError):
                self.lens_ref = None
                self.flash('O arquivo da referência não está na mesma pasta: o ajuste vai sem ela.', 8.0)
        for k, w in self._LENS_KEYS + self._LENS_PROPS:
            try:
                getattr(self, w).setValue(float(info[k]))
            except (KeyError, ValueError):
                pass
        if info.get('Fluido') in soi_lente.FLUIDS:
            self.cmb_lens_fluid.setCurrentIndex(list(soi_lente.FLUIDS).index(info['Fluido']))
        info['_arquivo'] = os.path.basename(path)
        self.lens_data, self.lens_result, self.lens_file = (t, y, f, info), None, None
        for c in (self.c_lens_pts, self.c_lens_fit, self.c_lens_res):
            c.setData([], [])
        self.lbl_lens_result.setVisible(False)
        self._lens_show(False)
        self._lens_prepare()
        self._lens_buttons()
