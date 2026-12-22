# -*- coding: utf-8 -*-
'''Controles comuns: SNR do topo, PWM, warm-up, frequência, Configurações, modulação óptica, simulação.

Métodos da janela principal (LockInWindow em soi_controller.py), separados por assunto.'''
from soi_comum import *  # noqa: F401,F403
from soi_i18n import tr


class CommonMixin:
    def _update_snr_top(self):
        """Indicador "SNR OPT/INMP (dB)" da barra superior, a cada segundo."""
        def snr_db(z):
            z = np.asarray(z, dtype=np.complex128)
            if z.size < 5:
                return None
            sig, sigma = rolling_noise(z, z.size)
            if sig.size == 0 or not np.isfinite(sig[-1]) or sigma[-1] <= 0:
                return None
            return 20.0 * np.log10(max(float(sig[-1]), 1e-30) / float(sigma[-1]))

        def fmt(v):
            if v is None:
                return '<span style="color:#808080;">—</span>'
            col = ('#1e8c1e' if v >= SNR_TOP_GOOD_DB else '#c99a00' if v >= SNR_TOP_OK_DB else '#d00000')
            return f'<b style="color:{col};">{v:.0f}</b>'

        opt = aud = None
        connected = self.link.connected or self.simulating
        win = lambda tau: min(SNR_TOP_MAX_S, max(SNR_TOP_WINDOW_S, 10.0 * tau))   # ~10 amostras independentes
        zo = getattr(self, 'snr_opt_z', None)
        if connected and not self.average_mode and zo is not None and zo.size:
            n = int(win(lp_tau(self.cutoff_lp, RATE.FS)) * LOCKIN_OUT_HZ)
            if zo.size >= int(SNR_TOP_WINDOW_S * LOCKIN_OUT_HZ):      # enquanto enche, usa o que houver
                opt = snr_db(zo[-n:])
        if connected and self.audio_lockin_enabled:
            n = int(win(lp_tau(self.audio_cutoff_lp, AUDIO_FS_REAL)) / self.audio_block_sec)
            with self.audio_lock:
                z = (np.array(self.audio_z[-n:]) if len(self.audio_z) * self.audio_block_sec >= SNR_TOP_WINDOW_S
                     else None)
            aud = snr_db(z) if z is not None else None
        self.lbl_snr_top.setText(f'SNR OPT/INMP: {fmt(opt)} / {fmt(aud)} dB')

    def _add_pwm_presets(self, layout):
        """Botões segmentados 0 / 10 / [campo do PWM] / 100: um clique aplica o PWM (desligar, alinhamento, potência
        máxima); o botão do valor atual fica azul e, com um valor digitado, nenhum acende. Os botões seguem o campo
        (habilitado, visível) e acompanham o valor mesmo quando o programa muda o PWM sem sinais."""
        on = 'QPushButton{background:#1f6fd1;color:white;font-weight:bold;border:1px solid #1f6fd1;padding:1px 6px;}'
        off = ('QPushButton{background:#f4f4f4;color:#222;border:1px solid #b9b9b9;padding:1px 6px;}'
               'QPushButton:hover{background:#e3edfb;}QPushButton:disabled{color:#a0a0a0;}')
        self.pwm_presets = {}
        for v in PWM_PRESETS:
            b = QtWidgets.QPushButton(f'{v:g}')
            b.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            b.setFixedWidth(QtGui.QFontMetrics(b.font()).horizontalAdvance('100') + 18)
            b.setToolTip(f'PWM {v:g} % com um clique' + (' (laser parado)' if v == 0 else ''))
            b.clicked.connect(lambda _=False, val=v: self.sp_power.setValue(val))
            self.pwm_presets[v] = b
        for v in PWM_PRESETS:
            if v == PWM_PRESETS[-1]:
                layout.addWidget(self.sp_power)
            layout.addWidget(self.pwm_presets[v])

        def refresh(*_):
            val = self.sp_power.value()
            for v, b in self.pwm_presets.items():
                b.setStyleSheet(on if abs(val - v) < 1e-6 else off)
        self._pwm_presets_refresh = refresh
        self.sp_power.valueChanged.connect(refresh)
        self.sp_power._after_set = refresh       # _set_spin muda o valor com os sinais bloqueados
        refresh()

        sp, btns = self.sp_power, self.pwm_presets

        class _Mirror(QtCore.QObject):
            def eventFilter(self, obj, ev):
                t = ev.type()
                if t == QtCore.QEvent.Type.EnabledChange:
                    for bb in btns.values():
                        bb.setEnabled(sp.isEnabled())
                elif t in (QtCore.QEvent.Type.Show, QtCore.QEvent.Type.Hide, QtCore.QEvent.Type.ShowToParent,
                           QtCore.QEvent.Type.HideToParent):
                    for bb in btns.values():
                        bb.setVisible(not sp.isHidden())
                return False
        self._pwm_mirror = _Mirror(self)
        sp.installEventFilter(self._pwm_mirror)

    def _dspin(self, lo, hi, val, dec, step, slot, width=90, suffix=''):
        sb = QtWidgets.QDoubleSpinBox()
        sb.setRange(lo, hi)
        if suffix:
            sb.setSuffix(suffix)
        sb.setDecimals(dec)
        sb.setSingleStep(step)
        sb.setValue(val)
        sb.setKeyboardTracking(False)   # só dispara ao confirmar (Enter/perder foco)
        sb.setFixedWidth(width)
        if slot is not None:
            sb.valueChanged.connect(slot)
        return sb

    @staticmethod
    def _set_spin(sb, v):
        sb.blockSignals(True)
        sb.setValue(v)
        sb.blockSignals(False)
        hook = getattr(sb, '_after_set', None)
        if hook is not None:
            hook()

    def _warm_click(self, btn, start):
        """Botão de um quadro de varredura: com "Aguardar warm-up" marcado, o 1º clique liga o laser e espera; o
        clique durante a espera cancela; no fim da espera a varredura começa (start). Sem a opção, start direto."""
        warm = getattr(self, 'warm_state', None)
        if warm is not None:
            if warm['btn'] is btn:
                self._warm_stop()
                self.dual_prechecked = None             # o próximo clique pergunta de novo
                self.flash('Warm-up cancelado pelo usuário.')
            else:
                self.flash('Aguarde o fim do warm-up em andamento (ou cancele-o).')
            return
        chk_w, sp_w, warm_pwm, eta = self.warm_w.get(btn, (None, None, None, None))
        busy = getattr(self, 'dual_active', False) or getattr(self, 'sweep_active', False)
        if chk_w is None or not chk_w.isChecked() or busy or not btn.text().startswith('▶'):
            start()
            return
        if self.average_mode:
            self.flash('As varreduras precisam do Modo Lock-In.')
            return
        # Avisos com confirmação (pontos abaixo de 40 Hz, condições da calibração) ANTES do warm-up, com o usuário
        # ainda na frente do PC: antes eles abriam no fim da espera e a medida ficava parada esperando o OK
        kind = next((k for k, b in getattr(self, 'dual_btns', {}).items() if b is btn), None)
        if kind is not None and not self._dual_prechecks(kind):
            return
        freq_btns = [d.get(k) for d, k in ((getattr(self, 'dual_btns', {}), 'F'), (getattr(self, 'dual_btns', {}), 'M'),
                                            (getattr(self, 'btn_sweeps', {}), 'F'),
                                            (getattr(self, 'btn_sweeps_aud', {}), 'F'))]
        asked = btn in freq_btns
        if asked and not self._sweep_pwm_check():     # antes do warm-up, com o usuário ainda na frente do PC
            return
        pwm = warm_pwm() if warm_pwm else self.sp_power.value()
        if pwm <= 0:
            pwm = 100.0
        self.sp_power.setValue(pwm)
        self.on_power(self.sp_power.value())
        dur = sp_w.value()
        self.warm_state = {'btn': btn, 'asked': asked, 'start': start, 'until': time.perf_counter() + dur, 'eta': eta,
                           'text': btn.text(), 'style': btn.styleSheet(), 'dur': dur, 'rest': dur}
        if btn in (self.dual_btns.get('F'), self.dual_btns.get('M')):
            self.noise_warm_begin()
        print(f'Warm-up: laser em PWM {pwm:g} % por {dur:g} s antes da varredura.')
        btn.setStyleSheet('background:#fff3cd;')
        for b in self.warm_w:
            if b is not btn:
                b.setEnabled(False)
        self.warm_timer = QtCore.QTimer(self)
        self.warm_timer.timeout.connect(self._warm_tick)
        self.warm_timer.start(500)
        self._warm_tick()

    def _dual_prechecks(self, kind):
        '''Confirmações da varredura do Modo Duplo feitas no clique, antes do warm-up. Marca dual_prechecked para
        toggle_dual_sweep não perguntar de novo quando a espera acabar.'''
        self.dual_prechecked = None
        if getattr(self, 'series_active', False):
            return True
        values = self._dual_planned(kind)
        if not values:
            return True
        if (kind == 'F' and self.btn_dual_sweeps_panel.isChecked() and not self._check_cal_conditions()):
            return False
        if not self._confirm_lowf(kind, values):
            return False
        self.dual_prechecked = kind
        return True

    def _warm_tick(self):
        warm = getattr(self, 'warm_state', None)
        if warm is None:
            return
        rest = warm['until'] - time.perf_counter()
        if rest > 0:
            warm['btn'].setText(f'⏹ Warm-up {self._fmt_time(rest)}')
            warm['rest'] = rest
            self._eta_render(warm['eta'])
            return
        start = warm['start']
        self.noise_warm_end()
        self._warm_stop()
        print('Warm-up concluído: começando a varredura.')
        self._pwm_asked = warm.get('asked', False)
        try:
            start()
        finally:
            self._pwm_asked = False

    def _warm_stop(self):
        warm = getattr(self, 'warm_state', None)
        if warm is None:
            return
        if getattr(self, 'noise_warm_on', False):      # warm-up cancelado: descarta o áudio
            self.noise_warm_on = False
            self.noise_capture_end()
        if getattr(self, 'warm_timer', None) is not None:
            self.warm_timer.stop()
            self.warm_timer = None
        warm['btn'].setText(warm['text'])
        warm['btn'].setStyleSheet(warm['style'])
        for b in self.warm_w:
            b.setEnabled(True)
        self.warm_state = None
        self._eta_render(warm['eta'])

    def _eta_set(self, lbl, base):
        """Texto do tempo de um quadro de varredura parado: 'Tempo estimado: xx:xx' + '(+warm-up yy:yy)' quando
        "Aguardar warm-up" está marcado (contando para baixo durante a espera). Um texto só, sem alternar."""
        if not hasattr(self, 'eta_base'):
            self.eta_base = {}
        self.eta_base[lbl] = base
        self._eta_render(lbl)

    def _eta_render(self, lbl):
        base = getattr(self, 'eta_base', {}).get(lbl)
        if base is None:
            return
        warm = getattr(self, 'warm_state', None)
        suffix = ''
        if warm is not None and warm['eta'] is lbl:
            suffix = f"+warm\u2011up\u00a0{self._fmt_time(warm['rest'])}"
        elif warm is None:
            for chk_w, sp_w, _, eta in getattr(self, 'warm_w', {}).values():
                if eta is lbl and chk_w.isChecked():
                    suffix = f'+warm\u2011up\u00a0{self._fmt_time(sp_w.value())}'
                    break
        if suffix:
            lbl.setText(f'{base} ({suffix})' if base else suffix[0].upper() + suffix[1:])
        else:
            lbl.setText(base)

    def warming_up(self):
        return getattr(self, 'warm_state', None) is not None

    def _make_sweep_box(self, title, fields, on_click, extra=(), more=(), warm_pwm=None, warm_default=None):
        '''Quadro de varredura padrão (mesmo em todas as abas): campos na 1ª linha (e os de 'extra'
        numa linha própria); botão, tempo e barra de progresso na última. Retorna (quadro, botão,
        rótulo do tempo, barra).'''
        box = self._group(title)
        lay = QtWidgets.QVBoxLayout(box)
        lay.setContentsMargins(6, 2, 6, 4)
        lay.setSpacing(3)
        for row_fields in (fields, extra) + tuple(more):
            if not row_fields:
                continue
            # Cada rótulo + campo é um grupo que não se divide; sem espaço na largura, a linha quebra (antes os
            # campos se sobrepunham aos rótulos quando a janela era mais estreita que a linha)
            row1 = soi_layout.FlowBar(hspace=6, vspace=3, last_right=False)
            for label, w in row_fields:
                g = row1.group()
                if isinstance(label, QtWidgets.QWidget):
                    g.addWidget(label)
                elif label:
                    g.addWidget(QtWidgets.QLabel(label))
                g.addWidget(w)
            lay.addLayout(row1)
        # 2.5.0: botão e warm-up numa linha que quebra (painel lateral estreito); tempo e barra na linha de baixo
        row2 = soi_layout.FlowBar(hspace=6, vspace=3, last_right=False)
        row3 = QtWidgets.QHBoxLayout()
        btn = QtWidgets.QPushButton('▶ Varredura')
        btn.setStyleSheet('background:#cfe2ff;')
        btn.setMinimumWidth(110)
        btn.clicked.connect(lambda _=False, b=btn, f=on_click: self._warm_click(b, f))
        row2.addWidget(btn)
        g_w = row2.group()
        eta = QtWidgets.QLabel('Tempo estimado: --:--')
        # O tempo fica no fim da linha (depois do warm-up): quando o texto muda, nada mais se move; com pouco
        # espaço ele quebra a linha em vez de alargar a janela. O botão tem largura para "⏹ Warm-up 0:00:00".
        eta.setWordWrap(True)
        eta.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        eta.setMinimumWidth(70)                # quebra a linha; não alarga a janela com o warm-up ligado
        btn.setMinimumWidth(max(110, btn.fontMetrics().horizontalAdvance('⏹ Warm-up 0:00:00') + 24))
        # Aguardar warm-up: laser ligado (no PWM da medida) por N s antes do 1º ponto (aquecimento da amostra/célula)
        chk_w = QtWidgets.QCheckBox('Aguardar warm-up')
        chk_w.setToolTip('Antes do 1º ponto, liga o laser (no PWM da medida) e espera o tempo indicado: depois que o laser\n'
                         'liga, o sinal fotoacústico cai alguns % até a amostra e a célula aquecerem (campanha de 16-17/11:\n'
                         '−14 % com constante de ~4,4 min a 10 Hz). Clicar no botão durante a espera cancela.')
        sp_w = self._dspin(10.0, 7200.0, warm_default or WARMUP_DEF_S, 0, 30.0, None, 85, ' s')
        sp_w.setVisible(False)
        chk_w.toggled.connect(sp_w.setVisible)
        chk_w.toggled.connect(lambda _=False, e=eta: self._eta_render(e))
        sp_w.valueChanged.connect(lambda _=0.0, e=eta: self._eta_render(e))
        g_w.addWidget(chk_w)
        g_w.addWidget(sp_w)
        row3.addWidget(eta, 4)
        if not hasattr(self, 'warm_w'):
            self.warm_w = {}
        self.warm_w[btn] = (chk_w, sp_w, warm_pwm, eta)
        bar = QtWidgets.QProgressBar()
        bar.setRange(0, 1000)
        bar.setTextVisible(False)
        bar.setFixedHeight(12)
        bar.setVisible(False)
        row3.addWidget(bar, 3)
        lay.addLayout(row2)
        lay.addLayout(row3)
        return box, btn, eta, bar

    def flash(self, text, seconds=3.0):
        self.flash_text = text
        self.flash_until = time.perf_counter() + seconds
        # Também na barra de status da janela, para aparecer em qualquer aba
        # Texto maior que o espaço livre: cortado com "…" (no meio, se for um caminho) e inteiro no balão
        sb, full = self.statusBar(), tr(text)
        used = sum(lb.sizeHint().width() + 12 for lb in (self.lbl_sb_task, self.lbl_snr_top, self.lbl_sb_conn) if not lb.isHidden())
        mode = QtCore.Qt.TextElideMode
        sb.showMessage(sb.fontMetrics().elidedText(full, mode.ElideMiddle if os.sep in full else mode.ElideRight,
                                                   max(200, sb.width() - used - 30)), int(seconds * 1000))
        sb.setToolTip(full)

    def update_window_status(self):
        '''Barra de status da janela: conexão (à direita) e varredura em andamento em qualquer aba.'''
        if self.link.connected:
            conn = f"<span style='color:#1a7f1a;'>●</span> STM32 conectado ({self.link.port})"
            tip = ''
        elif self.simulating:
            conn = "<span style='color:#d07000;font-weight:bold;'>● SIMULAÇÃO (sem STM32)</span>"
            tip = ''
        else:
            conn = "<span style='color:#d07000;'>●</span> STM32 desconectado, procurando..."
            tip = self.link.last_error or 'Nenhuma porta do STM32 (USB VID 0x0483) encontrada.'
        task = ''
        if self.sweep_active and self.sweep_kind == 'T':
            task = f'Sinal x t {"OPT101" if self.sweep_target == "OPT" else "INMP441"}: {len(self.sweep_results)} pontos, {self._fmt_time(time.perf_counter() - self.ot_t0)}'
        elif self.sweep_active:
            alvo = 'OPT101' if self.sweep_target == 'OPT' else 'INMP441'
            tipo = 'frequência' if self.sweep_kind == 'F' else 'PWM'
            task = (f'Varredura {alvo} em {tipo}: ponto {self.sweep_idx + 1}/{len(self.sweep_freqs)}, '
                    f'restante {self._fmt_time(self._sweep_remaining(time.perf_counter()))}')
        elif self.lens_state in ('settle', 'run'):
            task = f'Lente térmica: {self.lens_avg.count}/{self.lens_avg.pulses} pulsos'
        elif self.dual_active and self.dual_src == 'X':
            task = f'Fotoacústica, varredura manual: {len(self.dual_results)} pontos'
        elif self.dual_active:
            tipo = 'PWM' if self.dual_kind == 'P' else 'frequência'
            task = (f'Fotoacústica em {tipo}: ponto {self.dual_idx + 1}/{len(self.dual_values)}, '
                    f'restante {self._fmt_time(getattr(self, "dual_rest", 0.0))}')
        state = (conn, tip, task)
        if state != self.last_sb_state:
            self.last_sb_state = state
            self.lbl_sb_conn.setText(conn)
            self.lbl_sb_conn.setToolTip(tip)
            self.lbl_sb_task.setText(task)

    # ----------------------------------------------------------- Controles
    def default_pretrigger(self, freq=None):
        '''25% do tempo em que o laser fica ligado (meio período).'''
        return 0.25 * 0.5 / max(freq or self.ref_freq, 0.1)

    def update_avg_ref_line(self):
        pre = self.average_pretrigger_sec
        half = 0.5 / max(self.ref_freq, 0.1)
        end = max(1.0 / max(self.ref_freq, 0.1), half)
        self.line_ref_avg.setData([-pre, 0, 0, half, half, end], [0, 0, 1, 1, 0, 0])

    def set_pretrigger(self, sec):
        self.average_pretrigger_sec = float(sec)
        self.avg.pre = int(round(sec * RATE.FS))
        self.lbl_pre.setText(f'Pré: -{sec:.4f} s')

    def apply_frequency(self, val, command=True):
        '''Nova frequência de modulação: cortes automáticos dos dois lock-ins e, com command, envia F ao STM32
        (command=False: modulação óptica, a frequência é a detectada no OPT101).'''
        # Frequência nova (enviada ao STM32): zera os filtros dos dois lock-ins. Mantidos, o ponto anterior deixava um
        # resto que, depois de um ponto forte, pesava num ponto fraco (bateria de 26/11: 2-3 % acima de 700 Hz na
        # ordem embaralhada, 0,08 % na crescente). Do zero, o resto é uma fração fixa do próprio ponto (0,3 % em 7τ).
        if self.ext_mode and command:
            command = False                  # Chopper/Externo: o STM32 só dá o farol de 1 Hz; nada de F
            if self.chopper_mode:
                self._chopper_apply(val)     # a frequência pedida vira rpm da ventoinha
        new_f = command and abs(val - getattr(self, 'ref_freq', val)) > 1e-6 * max(abs(val), 1e-9)
        self.ref_freq = val
        tau = auto_tau(val)
        self.cutoff_hp = get_effective_cutoffs(val)[1]
        self.cutoff_lp = tau_cutoff(tau, RATE.FS)
        if command:
            self.link.write(f"F{val}\n")
        self.update_raw_window()
        with self.dsp_lock:
            self.dsp.update_params(val, self.cutoff_lp, self.cutoff_hp)
            if new_f:
                self.dsp.reset_filters()
        # O lock-in do INMP441 segue a frequência de excitação comum
        with self.audio_lock:
            self.audio_freq = val
            self.audio_cutoff_lp, self.audio_cutoff_hp = tau_cutoff(tau, AUDIO_FS_REAL), self.cutoff_hp
            self.audio_li.update_params(val, self.audio_cutoff_lp, self.audio_cutoff_hp)
            if new_f:
                self.audio_li.reset_filters()
        self._set_spin(self.sp_audio_tau, tau)
        self._set_spin(self.sp_audio_hp, self.audio_cutoff_hp)
        self._set_spin(self.sp_tau, tau)
        self._set_spin(self.sp_hp, self.cutoff_hp)
        self._sync_sweep_tau(tau)        # o τ das varreduras em frequência segue o τ do INMP441
        self.update_tau_labels()
        self.update_audio_fft_range()
        self.update_opt_fft_range()
        if self.average_mode:
            self.set_pretrigger(self.default_pretrigger(val))
            self.reset_average()
            self.update_avg_ref_line()
            self.plot1.getPlotItem().setXRange(-self.average_pretrigger_sec, 1.0 / val, padding=0)

    def on_freq(self, val):
        if self.ext_mode:
            # Chopper: a frequência pedida vira rpm da ventoinha (f = pás × rpm / 60). Externo: na simulação o campo é o
            # botão do chopper simulado; com o STM32 fica travado.
            if self.chopper_mode:
                self._chopper_apply(val)
            elif self.chopper_sim is not None:
                self.chopper_sim.set_freq(val, time.perf_counter() - self.sim_epoch)
            return
        if not self.sweep_active:
            self.apply_frequency(val)

    def on_power(self, val):
        self.laser_power = val
        if not self.ext_mode or self.chopper_mode:
            self.link.write(f"P{val}\n")

    def _beam_off_after_sweep(self):
        """Fim de qualquer varredura (concluída, parada ou interrompida): PWM 0, feixe desligado (Marcos, 26/11).
        Dentro de Medidas em Série não desliga: a série decide no fim (fim = laser_parado ou manter)."""
        if getattr(self, 'series_active', False) or self.ext_mode:
            return
        for rp in (getattr(self, 'dual_rep', None), getattr(self, 'opt_rep', None)):
            if rp and rp['k'] < rp['n']:      # entre repetições da mesma varredura: o feixe continua ligado
                return
        if self.sp_power.value() > 0 or self.laser_power > 0:
            self.pwm_before_off = float(self.sp_power.value() or self.laser_power)
            self.sp_power.setValue(0.0)
            self.on_power(0.0)
            self.flash('Fim da varredura: PWM 0, feixe desligado.', 5.0)

    def _beam_on_for_sweep(self):
        """Início de varredura em frequência com o feixe desligado (PWM 0 deixado pela varredura anterior): volta ao
        PWM de antes do desligamento, para não medir no escuro."""
        pwm = getattr(self, 'pwm_before_off', None)
        if self.ext_mode or self.sp_power.value() > 0 or not pwm:
            return
        self.sp_power.setValue(pwm)
        self.on_power(self.sp_power.value())
        self.flash(f'PWM {pwm:g} % religado para a varredura.', 5.0)

    def _link_params(self):
        '''(F, P) enviados ao STM32 na conexão: no modo óptico, o farol (1 Hz, PWM 0).'''
        if self.chopper_mode:
            return EXT_BEACON_HZ, self.laser_power
        return (EXT_BEACON_HZ, 0.0) if self.ext_mode else (self.ref_freq, self.laser_power)

    # ------------------------------------------------------------ Configurações
    show_nb = False           # Configurações: mostrar "Descartar trechos com som da sala"

    def set_show_nb(self, on):
        self.show_nb = bool(on)
        self.chk_dual_nb.setVisible(self.show_nb)
        if not self.show_nb:
            self.chk_dual_nb.setChecked(False)

    # ------------------------------------------------------------ Ventoinha do chopper (2.6.0)
    fan_mode = 0              # 0 parada, 1 duty (%), 2 velocidade (rpm), como no seletor das Configurações
    fan_value = 0.0

    def set_fan(self, mode, value):
        '''Envia ao STM32 "V<%>" (malha aberta) ou "R<rpm>" (malha fechada); modo 0 = parada (V0). No modo simulado
        só atualiza a ventoinha simulada.'''
        self.fan_mode, self.fan_value = int(mode), float(value) if mode else 0.0
        if mode == 2:
            cmd = f"R{self.fan_value:.0f}\n"
        else:
            cmd = f"V{self.fan_value:.1f}\n"
        if self.link.connected:
            self.link.write(cmd)
        self._fan_sim = getattr(self, '_fan_sim', {'rpm': 0.0, 't': time.monotonic()})
        self._fan_sim.update(mode=self.fan_mode, value=self.fan_value)

    def fan_state(self):
        '''(rpm, duty %, alvo rpm, malha fechada) do STM32 ou da ventoinha simulada; None sem informação.'''
        if self.link.connected:
            return self.link.fan_state()
        sim = getattr(self, '_fan_sim', None)
        if not self.simulating or sim is None:
            return None
        now = time.monotonic()
        dt, sim['t'] = now - sim['t'], now
        mode, val = sim['mode'], sim['value']
        # 2.13.0: curva medida em 07/12 (disco de 16 furos, sem pás): marcha lenta de ~935 rpm mesmo com duty 0
        tab = getattr(self, '_fan_ff', None) or [(940, 12.0), (6050, 100.0)]
        rpms, duties = [935.0] + [p[0] for p in tab], [0.0] + [p[1] for p in tab]
        duty = 0.0 if mode == 0 else (val if mode == 1 else float(np.interp(val, rpms, duties)))
        target = max(935.0, float(np.interp(duty, duties, rpms))) if mode != 2 else max(935.0, min(val, 6050.0))
        sim['rpm'] += (target - sim['rpm']) * min(1.0, dt / (0.7 if target > sim['rpm'] else 2.0))
        noise = 0.001                                  # medido: 0,01-0,1 %
        rpm = sim['rpm'] * (1.0 + noise * np.random.randn()) if sim['rpm'] > 1.0 else 0.0
        sim['rpm_out'] = rpm
        return (int(round(rpm)), duty, int(val) if mode == 2 else 0, int(mode == 2))

    STM32_MODELS = {0x423: 'STM32F401xB/C', 0x433: 'STM32F401xD/E', 0x431: 'STM32F411', 0x413: 'STM32F405/407',
                    0x419: 'STM32F42x/43x', 0x421: 'STM32F446', 0x441: 'STM32F412', 0x458: 'STM32F410'}

    def _firmware_text(self):
        '''Linha do grupo STM32 em Configurações: versão do firmware e modelo do chip em execução.'''
        link = self.link
        if not link.connected:
            return tr('STM32 não conectado.') + (' ' + tr('(modo simulado)') if self.simulating else '')
        info = link.fw_info
        port = getattr(link, 'port', '') or ''
        if info is None:
            if link.info_tries < 4:
                return tr('STM32 conectado em %s. Lendo a versão do firmware…') % port
            return tr('STM32 conectado em %s. Firmware: versão desconhecida (anterior à 2.7.1, não informa a versão); '
                      'modelo não informado.') % port
        model = self.STM32_MODELS.get(info['dev_id'], 'ID 0x%03X' % info['dev_id'])
        txt = tr('Firmware <b>%s</b> · <b>%s</b> (flash %d KB, rev. 0x%04X) · porta %s') % (
            info['version'], model, info['flash_kb'], info['rev_id'], port)
        return txt + '<br>' + tr('Número de série do chip') + ': ' + info['uid']

    def open_settings(self):
        '''Janela Configurações: trigger dos lock-ins, alimentação do OPT101, varreduras e desempenho. Compacta (2.5.1):
        as explicações ficam nas dicas (balão) de cada opção.'''
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle('Configurações')
        dlg.setMinimumWidth(440)
        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setSpacing(6)

        busy = self.sweep_active or self.dual_active
        box = self._group('STM32')
        bl = QtWidgets.QVBoxLayout(box)
        lbl_fw = QtWidgets.QLabel('')
        lbl_fw.setWordWrap(True)
        lbl_fw.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        lbl_fw.setToolTip('Versão do firmware e modelo do STM32 em execução (lidos do próprio chip: DBGMCU IDCODE, tamanho da\n'
                          'flash e número de série de 96 bits). Firmware anterior à 2.7.1 não informa a versão.')
        bl.addWidget(lbl_fw)
        lay.addWidget(box)
        fw_label = lambda: lbl_fw.setText(self._firmware_text())
        fw_label()
        fw_timer = QtCore.QTimer(dlg)
        fw_timer.timeout.connect(fw_label)
        fw_timer.start(1000)

        box = self._group('Modulação da luz')
        bl = QtWidgets.QVBoxLayout(box)
        r_el = QtWidgets.QRadioButton('Laser (PWM direta)')
        r_ch = QtWidgets.QRadioButton('Chopper (PWM mecânico)')
        r_op = QtWidgets.QRadioButton('Externo (aferido pelo OPT101)')
        {0: r_el, 1: r_ch, 2: r_op}[self._mod_kind()].setChecked(True)
        r_el.setToolTip('O STM32 modula o laser pelo PWM em PA8 na frequência do campo Freq, e o instante de cada borda\n'
                        'vai junto com as amostras. É o modo normal, com o laser ligado ao driver do SOI. A ventoinha\n'
                        '(abaixo) fica por sua conta: desligue-a se não for usar.')
        r_ch.setToolTip('O laser fica a 100 % (PA8) e a ventoinha de 4 fios (PA2, PWM de 25 kHz; tacômetro em PA1) modula a luz:\n'
                        'o campo Freq passa a controlar a ventoinha (rpm = f × 60 / pás). O STM32 só gera um "farol" de 1 Hz no\n'
                        'bit de referência para alinhar o microfone ao OPT101, sem recortar o laser. A frequência real é medida\n'
                        'no sinal do OPT101 (que precisa ver a luz modulada) e comparada com a pedida. A varredura em\n'
                        'frequência de fotoacústica é automática: calibre a ventoinha antes.')
        r_op.setToolTip('A luz é modulada fora do SOI (chopper, ventilador) e a fonte tem alimentação própria. O SOI acha a\n'
                        'frequência no sinal do OPT101, que precisa ver a luz já modulada, e usa a fase dele como referência\n'
                        'do OPT101 e do microfone. O STM32 fica com PWM 0 e só gera um "farol" de 1 Hz no bit de referência,\n'
                        'que alinha o microfone ao OPT101: não ligue nada em PA8. A faixa de busca da frequência fica na aba\n'
                        'OPT101; na aba Fotoacústica a varredura em frequência vira manual (você muda o chopper).')
        for r in (r_el, r_ch, r_op):
            bl.addWidget(r)
        bl.addLayout(self.make_blades_row())
        row = QtWidgets.QHBoxLayout()
        ed_rings = QtWidgets.QLineEdit(', '.join(map(str, self.blade_rings)))
        ed_rings.setMaximumWidth(160)
        ed_rings.setToolTip('Furos de cada anel do disco instalado, separados por vírgula. A detecção automática compara a\n'
                            'razão OPT101/tacômetro com esta lista.')
        ed_rings.editingFinished.connect(lambda: self.set_blade_rings(ed_rings.text()))
        row.addWidget(QtWidgets.QLabel('Anéis do disco:'))
        row.addWidget(ed_rings)
        row.addStretch(1)
        bl.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        self.btn_chop_cal_cfg = QtWidgets.QPushButton('Calibrar ventoinha')
        self.btn_chop_cal_cfg.setToolTip(self.btn_chop_cal.toolTip())
        self.btn_chop_cal_cfg.clicked.connect(self.toggle_fan_calibration)
        self.btn_chop_cal_cfg.setEnabled(self.chopper_mode)
        row.addWidget(self.btn_chop_cal_cfg)
        row.addStretch(1)
        bl.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        sp_lo = QtWidgets.QDoubleSpinBox()
        sp_hi = QtWidgets.QDoubleSpinBox()
        for sp, v in ((sp_lo, 0.0), (sp_hi, 0.0)):
            sp.setRange(0.0, float(FAN_MAX_RPM))
            sp.setDecimals(0)
            sp.setSuffix(' rpm')
            sp.setSpecialValueText('livre')
            sp.setToolTip('Faixa de rotação "boa" da ventoinha no modo Chopper (a calibração preenche; também pode ser digitada).\n'
                          'Fora dela a frequência é limitada e as varreduras ficam dentro. "livre" nos dois = sem limite.')
        rr = self.chopper_rpm_range
        sp_lo.setValue(rr[0] if rr else 0.0)
        sp_hi.setValue(rr[1] if rr else 0.0)

        def range_edited(*_):
            self.set_chopper_range(sp_lo.value(), sp_hi.value())

        sp_lo.editingFinished.connect(range_edited)
        sp_hi.editingFinished.connect(range_edited)
        row.addWidget(QtWidgets.QLabel('Faixa manual:'))
        row.addWidget(sp_lo)
        row.addWidget(QtWidgets.QLabel('a'))
        row.addWidget(sp_hi)
        row.addStretch(1)
        bl.addLayout(row)
        lbl_range = QtWidgets.QLabel('')
        lbl_range.setTextFormat(QtCore.Qt.TextFormat.RichText)
        lbl_range.setWordWrap(True)
        bl.addWidget(lbl_range)
        if busy:
            for r in (r_el, r_ch, r_op):
                r.setEnabled(False)
            note = QtWidgets.QLabel('<i>Termine ou cancele a varredura para trocar a modulação.</i>')
            note.setTextFormat(QtCore.Qt.TextFormat.RichText)
            bl.addWidget(note)
        lay.addWidget(box)

        box = self._group('Alimentação do OPT101')
        bl = QtWidgets.QVBoxLayout(box)
        r33 = QtWidgets.QRadioButton('3,3 V (padrão)')
        r50 = QtWidgets.QRadioButton('5 V')
        (r50 if self.opt_supply > 4 else r33).setChecked(True)
        r33.setToolTip('A saída do OPT101 vai de ~7,5 mV até Vs − 1,3 V ≈ 2,0 V: nunca passa do limite do ADC do STM32\n'
                       '(3,3 V), então não precisa de proteção. Usa ~60 % da faixa do ADC. Linha "Max OPT101 output" em 2,0 V.')
        r50.setToolTip('A saída chega a ≈ 3,7 V, acima do limite do ADC. Ajuste o ganho (resistor de realimentação) ou a luz\n'
                       'para o pico ficar abaixo de ~2,9 V (vermelho a partir de 90 % = 3,0 V): usa quase toda a faixa do ADC.\n'
                       'Linha "Max OPT101 output" em 3,3 V (limite do ADC, antes do OPT101 saturar).\n'
                       'ATENÇÃO: com 5 V o PA0 precisa de proteção (1 kΩ em série + Schottky BAT54 do PA0 para 3,3 V).')
        row = QtWidgets.QHBoxLayout()
        row.addWidget(r33)
        row.addWidget(r50)
        row.addStretch(1)
        bl.addLayout(row)
        warn = QtWidgets.QLabel('⚠ Com 5 V o PA0 <b>precisa de proteção</b>: 1 kΩ em série + Schottky BAT54 para 3,3 V. '
                                'Sem isso o STM32 pode queimar.')
        warn.setWordWrap(True)
        warn.setTextFormat(QtCore.Qt.TextFormat.RichText)
        warn.setStyleSheet('color:#b00000;background:#fdecea;border:1px solid #e0a0a0;border-radius:4px;padding:4px;')
        bl.addWidget(warn)
        warn.setVisible(self.opt_supply > 4)
        lay.addWidget(box)                          # 2.5.0: a escala fixa do osciloscópio foi para a seção da aba OPT101

        box = self._group('Ventoinha (PWM em PA2, tacômetro em PA1)')
        bl = QtWidgets.QVBoxLayout(box)
        row = QtWidgets.QHBoxLayout()
        cmb_fan = QtWidgets.QComboBox()
        cmb_fan.addItems(['Parada', 'Duty (%)', 'Velocidade (rpm)'])
        cmb_fan.setCurrentIndex(self.fan_mode)
        cmb_fan.setToolTip('Parada: duty 0 %.\nDuty (%): PWM da ventoinha em malha aberta (0 a 100 %).\n'
                           'Velocidade (rpm): malha fechada; o STM32 ajusta o duty para manter a velocidade pedida,\n'
                           'medida pelo tacômetro (2 pulsos por volta). A frequência do chopper é pás × rpm / 60.')
        sp_fan = QtWidgets.QDoubleSpinBox()
        sp_fan.setRange(0.0, float(FAN_MAX_RPM))
        sp_fan.setValue(self.fan_value)
        btn_fan = QtWidgets.QPushButton('Aplicar')
        btn_fan.setToolTip('Envia o pedido ao STM32 (firmware 2.6.0 ou mais novo). Só depois do primeiro pedido o STM32\n'
                           'passa a informar a velocidade medida.')
        row.addWidget(cmb_fan)
        row.addWidget(sp_fan)
        row.addWidget(btn_fan)
        row.addStretch(1)
        bl.addLayout(row)
        lbl_fan = QtWidgets.QLabel('')
        lbl_fan.setToolTip('Velocidade medida pelo tacômetro e duty atual. "--" = sem informação do STM32 ainda.')
        bl.addWidget(lbl_fan)
        note_fan = QtWidgets.QLabel('Tacômetro: coletor aberto, pull-up de 10 kΩ para 3,3 V (nunca 12 V). PWM: ~330 Ω em '
                                    'série e GND comum com os 12 V da ventoinha.')
        note_fan.setWordWrap(True)
        note_fan.setStyleSheet('color:#707070;')
        bl.addWidget(note_fan)
        lay.addWidget(box)

        def fan_fields():
            m = cmb_fan.currentIndex()
            sp_fan.setEnabled(m > 0)
            if m == 1:
                sp_fan.setRange(0.0, 100.0)
                sp_fan.setDecimals(1)
                sp_fan.setSuffix(' %')
            elif m == 2:
                sp_fan.setRange(0.0, float(FAN_MAX_RPM))
                sp_fan.setDecimals(0)
                sp_fan.setSuffix(' rpm')
            else:
                sp_fan.setSuffix('')

        def fan_label():
            rr2 = self.chopper_rpm_range
            if not sp_lo.hasFocus() and not sp_hi.hasFocus():
                sp_lo.setValue(rr2[0] if rr2 else 0.0)
                sp_hi.setValue(rr2[1] if rr2 else 0.0)
            hz = self.chopper_range_hz()
            lbl_range.setText(self.fan_cal['msg'] if self.fan_cal is not None else
                              (tr('Faixa: %.1f a %.1f Hz com %d pás') % (hz[0], hz[1], self.chopper_blades) if hz else
                               'Faixa da ventoinha: não definida'))
            self.btn_chop_cal_cfg.setEnabled(self.chopper_mode)
            st = self.fan_state()
            lbl_fan.setText('Medido: -- rpm' if st is None else
                            'Medido: ' + str(st[0]) + ' rpm · duty ' + f'{st[1]:.1f} %' + (' · alvo ' + str(st[2]) + ' rpm' if st[3] else ''))

        def fan_lock():
            ch = self.chopper_mode
            cmb_fan.setEnabled(not ch)
            sp_fan.setEnabled(not ch and cmb_fan.currentIndex() > 0)
            btn_fan.setEnabled(not ch)
            lbl_fan.setToolTip('No modo Chopper a ventoinha é controlada pelo campo Freq (rpm = f × 60 / pás).' if ch else
                               'Velocidade medida pelo tacômetro e duty atual. "--" = sem informação do STM32 ainda.')

        cmb_fan.currentIndexChanged.connect(lambda _i: fan_fields())
        btn_fan.clicked.connect(lambda: (self.set_fan(cmb_fan.currentIndex(), sp_fan.value()), fan_label()))
        fan_fields()
        fan_lock()
        fan_label()
        fan_timer = QtCore.QTimer(dlg)
        fan_timer.timeout.connect(fan_label)
        fan_timer.start(500)

        box = self._group('Varreduras e desempenho')
        bl = QtWidgets.QVBoxLayout(box)
        chk_nb = QtWidgets.QCheckBox('Mostrar "Descartar trechos com som da sala"')
        chk_nb.setChecked(self.show_nb)
        chk_nb.setToolTip('Mostra, na varredura em frequência de fotoacústica, a caixa que descarta trechos com som da sala.\n'
                          'A cada 1 s o SOI compara o sinal do microfone nas frequências vizinhas (f ± 7 %) com o sinal em f;\n'
                          'o segundo em que um som da sala sobe as vizinhas sai da média, e o ponto é refeito se mais de 30 %\n'
                          'for descartado. Com τ = 1 s não trouxe ganho (testes de 18–19/11); pode valer com τ maior.\n'
                          'Desligada, a caixa some da interface e o descarte fica desligado.')
        bl.addWidget(chk_nb)
        chk_nb.toggled.connect(self.set_show_nb)
        chk_light = QtWidgets.QCheckBox('Modo leve (computadores lentos)')
        chk_light.setChecked(self.light_mode)
        chk_light.setToolTip('Desenha a tela 10 vezes por segundo (em vez de 25), com menos pontos no osciloscópio, e não\n'
                             'processa o INMP441 enquanto você não está na aba dele nem em medida ou na Fotoacústica (ao voltar,\n'
                             'o lock-in dele recomeça e leva ~3τ para estabilizar). Os dados medidos e salvos são os mesmos.\n'
                             'Use se a interface engasgar ou houver perdas de USB.')
        bl.addWidget(chk_light)
        chk_light.toggled.connect(self.set_light_mode)
        lay.addWidget(box)
        hint = QtWidgets.QLabel('Passe o mouse sobre uma opção para ver os detalhes.')
        hint.setStyleSheet('color:#707070;')
        lay.addWidget(hint)

        # 2.5.0: "Finalizar experimento" fica à vista, na seção Experimento do painel lateral

        def on_trigger(checked):
            if not checked:
                return
            self.cmb_mod.setCurrentIndex(2 if r_op.isChecked() else (1 if r_ch.isChecked() else 0))
            self.btn_chop_cal_cfg.setEnabled(self.chopper_mode)
            {0: r_el, 1: r_ch, 2: r_op}[self._mod_kind()].setChecked(True)   # pode ter sido recusado (varredura)
            fan_lock()

        def on_supply(checked):
            if not checked:
                return
            v = 5.0 if r50.isChecked() else 3.3
            if v > 4 and self.opt_supply < 4:
                ans = QtWidgets.QMessageBox.warning(
                    dlg, 'Alimentação de 5 V',
                    'Com o OPT101 em 5 V a saída pode chegar a ~3,7 V, acima do limite do ADC do STM32 (3,3 V).\n\n'
                    'A proteção do PA0 está instalada? (1 kΩ em série + diodo Schottky BAT54 do PA0 para 3,3 V)',
                    QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                    QtWidgets.QMessageBox.StandardButton.No)
                if ans != QtWidgets.QMessageBox.StandardButton.Yes:
                    r33.setChecked(True)
                    return
            self.set_opt_supply(v)
            warn.setVisible(v > 4)

        for r in (r_el, r_ch, r_op):
            r.toggled.connect(on_trigger)
        for r in (r33, r50):
            r.toggled.connect(on_supply)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
        btns.rejected.connect(dlg.reject)
        btns.accepted.connect(dlg.accept)
        soi_layout.scroll_dialog(dlg)                          # 2.5.0: rola em telas baixas (125 % em 1366×768)
        lay.addWidget(btns)
        for lbl in dlg.findChildren(QtWidgets.QLabel):        # rótulos com quebra de linha: altura certa
            if lbl.wordWrap():
                lbl.setMinimumHeight(lbl.heightForWidth(dlg.minimumWidth() - 40))
        dlg.fit_scroll()
        dlg.adjustSize()
        soi_layout.fit_to_screen(dlg)
        dlg.exec()

    def set_light_mode(self, on):
        '''Modo leve (Configurações): salvo na hora, vale já e na próxima abertura.'''
        self.light_mode = bool(on)
        self.timer.setInterval(LIGHT_GUI_INTERVAL_MS if self.light_mode else GUI_INTERVAL_MS)
        QtCore.QSettings('LCTM', 'SOI Controller').setValue('light_mode', self.light_mode)

    def set_opt_supply(self, v):
        self.opt_supply = 5.0 if v > 4 else 3.3
        self._apply_scope_scale()
        self.flash('OPT101 alimentado com 3,3 V: teto do sinal em 2,0 V (saturação do OPT101).' if self.opt_supply < 4 else
                   'OPT101 alimentado com 5 V: teto do sinal em 3,3 V (limite do ADC).', 4.0)

    def _sat_counts(self):
        '''Contagens (escala 0-16380) do teto do sinal com a alimentação escolhida.'''
        return OPT_SUPPLY[self.opt_supply] / ADC_VREF * ADC_FULL_SCALE

    def _apply_scope_scale(self):
        '''Linha do teto do OPT101 e escala do osciloscópio (fixa 0-3,3 V ou acompanhando o sinal).'''
        sat = self._sat_counts()
        self.line_opt_max.setPos(sat)
        # texto em cima da linha; no teto do ADC (5 V) não há espaço acima, então fica embaixo
        a = (0, 0) if sat >= ADC_FULL_SCALE - 1 else (0, 1)
        self.line_opt_max.label.anchors = [a, a]
        self.line_opt_max.label.setAnchor(a)
        if self.chk_scope_fixed.isChecked():
            self.plot_raw.getPlotItem().setYRange(0, ADC_FULL_SCALE * 1.003, padding=0)
        else:
            self._autoscale_raw()

    def _autoscale_raw(self):
        '''Eixo do osciloscópio pelo sinal (como antes); perto do teto (≥ 80 %) a linha entra na vista.'''
        m = float(self.raw.adc.max()) if len(self.raw.adc) else 0.0
        if m <= 0:
            return
        top = max(10.0, m * 1.10)
        sat = self._sat_counts()
        if m >= OPT_PCT_ORANGE / 100.0 * sat:
            top = max(top, min(sat * 1.10, ADC_FULL_SCALE * 1.003))
        self.plot_raw.getPlotItem().setYRange(0, top, padding=0)

    # ------------------------------------------------------------ Modulação óptica
    def restore_mod_kind(self):
        '''Na abertura, volta à última modulação escolhida (Marcos, 02/12: toda vez voltava a Laser).'''
        try:
            k = int(QtCore.QSettings('LCTM', 'SOI Controller').value('mod_kind', 0))
        except (TypeError, ValueError):
            k = 0
        if k in (1, 2) and k != self._mod_kind():
            self.cmb_mod.setCurrentIndex(k)             # dispara on_mod_mode

    def on_mod_mode(self, idx):
        kind = max(0, min(2, int(idx)))                 # 0 Laser (PWM direta), 1 Chopper (PWM mecânico), 2 Externo
        ext, chop = kind >= 1, kind == 1
        if ext == self.ext_mode and chop == self.chopper_mode:
            return
        if self.sweep_active or self.dual_active:
            self.cmb_mod.blockSignals(True)
            self.cmb_mod.setCurrentIndex(self._mod_kind())
            self.cmb_mod.blockSignals(False)
            self.flash('Termine ou cancele a varredura antes de trocar a modulação.')
            return
        QtCore.QSettings('LCTM', 'SOI Controller').setValue('mod_kind', kind)
        was_chop = self.chopper_mode
        if ext and not self.ext_mode:
            self._int_freq = self.sp_freq.value()
        if chop and not was_chop:
            self._pwr_before_chopper = self.laser_power
        self.ext_mode, self.chopper_mode = ext, chop
        with self.dsp_lock:
            self.dsp.ext = self.ext_ref if ext else None
            self.dsp.ext_sync = self.ext_sync if ext else None
            self.dsp._unlock()
        if was_chop and not chop:
            self.set_fan(0, 0.0)                         # saindo do chopper: ventoinha parada
        if chop:
            self._set_spin(self.sp_power, 100.0)
            self.laser_power = 100.0
            self._ext_restart()
            self._chopper_apply(self.sp_freq.value())
            self.flash('Modo Chopper: laser a 100 % (pode mudar para 0 ou 10 % no alinhamento); a frequência de excitação controla a ventoinha (f = pás × rpm / 60) '
                       'e o OPT101 confere a frequência real.', 7.0)
        elif ext:
            if was_chop:
                self._set_spin(self.sp_power, getattr(self, '_pwr_before_chopper', self.laser_power))
                self.laser_power = self.sp_power.value()
            self._ext_restart()
            self.flash('Modulação externa: procurando a frequência no sinal do OPT101. O STM32 fica com PWM 0 '
                       '(farol de 1 Hz só no bit de referência).', 6.0)
        else:
            self.chopper_sim = None
            with self.audio_lock:
                self.audio_ext_pending.clear()
            if was_chop:
                self._set_spin(self.sp_power, getattr(self, '_pwr_before_chopper', self.laser_power))
                self.laser_power = self.sp_power.value()
            if self.simulating and not self.link.connected:
                self.on_simulate(True)
            f = getattr(self, '_int_freq', self.sp_freq.value())
            self._set_spin(self.sp_freq, f)
            self.link.write("B1\n")
            self.apply_frequency(f)
            self.link.write(f"P{self.laser_power}\n")
        self._apply_mod_ui()

    def _mod_kind(self):
        return 1 if self.chopper_mode else (2 if self.ext_mode else 0)

    def _chopper_rpm(self, f):
        return max(0.0, min(float(FAN_MAX_RPM), f * 60.0 / max(1, self.chopper_blades)))

    def _chopper_apply(self, f):
        '''Modo Chopper: frequência de excitação f → R<rpm> da ventoinha e faixa de busca do OPT101 em volta de f.
        Com a faixa da ventoinha definida (calibração ou manual), f fora dela é limitada.'''
        if self.fan_cal is not None:
            return
        r = self.chopper_range_hz()
        if r is not None and f > 0 and not (r[0] * 0.999 <= f <= r[1] * 1.001):
            f_new = min(max(f, r[0]), r[1])
            self.flash(tr('%g Hz fora da faixa da ventoinha (%.1f a %.1f Hz): limitada a %.1f Hz.') % (f, r[0], r[1], f_new), 5.0)
            f = f_new
            self._set_spin(self.sp_freq, f)
        self._chopper_osr()                   # 2.17.0: anel de muitos furos precisa de mais amostras por período
        rpm = self._chopper_rpm(f)
        self.fan_goto(rpm)                    # 2.13.0: troca em duas fases (descida sem freio do disco)
        with self.dsp_lock:
            if f > 0:
                self.ext_ref.set_range(max(1.0, 0.7 * f), min(5000.0, 1.3 * f))
        if self.chopper_sim is not None:
            # disco simulado: a luz segue os furos do anel "verdadeiro" (SOI_SIM_PAS), não o número escolhido
            f_sim = f * self._sim_true_blades() / max(1, self.chopper_blades)
            self.chopper_sim.set_freq(f_sim, time.perf_counter() - self.sim_epoch)

    def set_chopper_blades(self, n):
        n = max(1, min(self.BLADES_MAX, int(n)))
        if n == self.chopper_blades:
            self._sync_blade_widgets()
            return
        old = max(1, self.chopper_blades)
        self.chopper_blades = n
        QtCore.QSettings('LCTM', 'SOI Controller').setValue('chopper_blades', self.chopper_blades)
        self._sync_blade_widgets()
        self._update_chopper_range_label()
        # 2.15.0 (Marcos, 07/12): a faixa calibrada é de rotação e vale para qualquer anel; trocar o anel mantém a rotação
        # e muda a frequência (f = pás × rpm / 60): o campo Freq e os limites da varredura passam para o anel novo
        self._chopper_to_sweep_limits()
        if self.chopper_mode:
            f = self.sp_freq.value() * n / old
            self._set_spin(self.sp_freq, f)
            self._chopper_apply(self.sp_freq.value())

    def _mod_send(self):
        '''Comandos do modo de modulação atual ao STM32 (conexão, reinício da referência, farol perdido).'''
        if not self.link.connected:
            return
        if self.chopper_mode:
            self.link.write("B0\n")                       # PA8 fica em 100 %; só PB0/bit 15 recebem o farol
            self.link.write(f"P{self.laser_power:g}\n")
            self.link.write(f"F{EXT_BEACON_HZ:g}\n")
            self.link.write(f"R{round(self._chopper_rpm(self.sp_freq.value()))}\n")
        elif self.ext_mode:
            self.link.write("B1\n")
            self.link.write("P0\n")
            self.link.write(f"F{EXT_BEACON_HZ:g}\n")

    def _ext_restart(self):
        '''Recomeça a referência óptica (entrada no modo, reconexão, simulação ligada ou desligada).'''
        now = time.perf_counter()
        sim = self.simulating and not self.link.connected
        with self.dsp_lock:
            self.ext_ref.reset()
            self.ext_sync.reset()
            self._ext_tuned_f = None
            if sim:
                self.sim_epoch = now
                self.chopper_sim = ChopperSimulator(self.sp_freq.value())
                self.simulator.reset(now)
                self.rx_bytes.clear()
                self.rx_pos = 0
                self.ext_sync.set_marker(*self.chopper_sim.marker())
            else:
                self.chopper_sim = None
        with self.audio_lock:
            self.audio_ext_pending.clear()
            self.audio_ext_drops = 0
            if sim:
                self.audio_sim.reset(now)
            self.audio_last_sequence = None
            self.audio_gap_samples = 0
            self.audio_received_samples = 0
            self.audio_valid_samples = 0
            self.audio_write_index = 0
            self.audio_wait_started = now
            self._audio_reset_lockin()
        if not sim and self.link.connected:
            self._ext_resync_t = now
            self._mod_send()
        self._apply_mod_ui()

    def on_ext_range(self, *_, force=False):
        with self.dsp_lock:
            self.ext_ref.set_range(self.sp_ext_fmin.value(), self.sp_ext_fmax.value())
            if force:
                self.ext_ref.reset()

    def _apply_mod_ui(self):
        '''Habilita/esconde o que muda entre modulação eletrônica e óptica.'''
        ext = self.ext_mode
        sim = self.simulating and not self.link.connected
        busy = self.sweep_active or self.dual_active
        chop = self.chopper_mode
        self.sp_power.setEnabled((not ext or chop) and not busy)
        self.sp_freq.setEnabled(chop or (ext and sim) or (not ext and not busy))
        self.sp_freq.setToolTip('Modo Chopper: frequência da modulação da luz. O STM32 ajusta a ventoinha para ela '
                                '(rpm = f × 60 / pás); o OPT101 mostra a frequência real.' if chop else
                                'Simulação do modo óptico: frequência nominal do chopper simulado (o "botão" do '
                                'ventilador).' if ext and sim else
                                'Modo óptico: frequência detectada no OPT101.' if ext else
                                'Frequência da modulação do laser (STM32).')
        self.lbl_ext.setVisible(ext)
        if hasattr(self, 'chopper_w'):
            self.chopper_w.setVisible(chop)
            self._update_chopper_range_label()
        self.lbl_power.setVisible(not ext or chop)
        self.sp_power.setVisible(not ext or chop)
        self.ext_range_w.setVisible(ext and not chop)
        self.plot_raw.getPlotItem().setTitle(
            'Sinal bruto do ADC (PA0, <span style="color:#000;">preto</span>) e referência do PLL óptico '
            '(<span style="color:#009600;">verde tracejado</span>, cos θ ≥ 0)' if ext else
            'Sinal bruto do ADC (PA0, <span style="color:#000;">preto</span>) e referência do laser '
            '(<span style="color:#009600;">verde tracejado</span>, 0/1)')
        for b in list(self.btn_sweeps.values()) + list(getattr(self, 'btn_sweeps_aud', {}).values()):
            b.setEnabled(not ext and not busy)
            b.setToolTip('Use a aba Fotoacústica (varredura automática no Chopper, manual no Externo).' if ext else '')
        if hasattr(self, 'dual_manual_box'):
            self.dual_manual_box.setVisible(ext and not chop)     # Chopper tem varredura automática
            self.dual_box_f.setVisible(not ext or chop)
            for b, key in ((self.btn_dual_p_panel, 'dual_p'), (self.btn_dual_t_panel, 'dual_t')):   # só modulação eletrônica
                self.side_sections[key].setVisible(not ext)
                if ext:
                    b.setChecked(False)
        self._update_ext_label()

    def _update_chop_tach_label(self):
        lbl = getattr(self, 'lbl_chop_tach', None)
        if lbl is None or not self.chopper_mode:
            return
        st = self.fan_state()
        if st is None:
            lbl.setText(tr('Tacômetro: --'))
        else:
            lbl.setText(tr('Tacômetro: %.2f Hz · %d rpm (%.0f %%)')
                        % (st[0] * self.chopper_blades / 60.0, st[0], st[1]))
        if getattr(self, 'fan_guard_tripped', False) and self.laser_power <= 0:
            lbl.setText(lbl.text() + ' <span style="color:#c00000;"><b>' + tr('⚠ laser em 0: ventoinha parada') + '</b></span>')

    def _update_ext_label(self):
        if not self.ext_mode:
            return
        self._update_chop_tach_label()
        r = self.ext_ref
        sim = self.simulating and not self.link.connected
        if not self.link.connected and not sim:
            self.lbl_ext.setText('<span style="color:#b05000;">Óptica: STM32 não conectado</span>')
            return
        if r.state == 'TRACK' and r.f_mean is not None:
            col = '#006400' if r.locked else '#b05000'
            txt = f'<span style="color:{col};"><b>{r.f_mean:.2f} Hz</b> {"●" if r.locked else "○"}</span>'
            if self.chopper_mode:
                target = self.sp_freq.value()
                dev = abs(r.f_mean / target - 1.0) if target > 0 else 1.0
                ok = dev <= CHOPPER_FREQ_TOL
                txt += (f' <span style="color:{"#006400" if ok else "#c00000"};">'
                        + (f'✓ alvo {target:g} Hz' if ok else f'⚠ alvo {target:g} Hz ({dev * 100:.0f} %)') + '</span>')
            info = (f'{r.f_mean:.3f} Hz, σ {r.f_std:.3f} Hz, fase ±{r.jitter_deg:.1f}° rms: '
                    + ('travado' if r.locked else r.msg))
        else:
            txt = '<span style="color:#b05000;">○ procurando</span>'
            if self.chopper_mode:
                txt += f' <span style="color:#707070;">(alvo {self.sp_freq.value():g} Hz)</span>'
            info = r.msg
        if self.chopper_mode:
            st = self.fan_state()
            if st is not None:
                info += (f'\nVentoinha: {st[0]} rpm medidos pelo tacômetro = {st[0] * self.chopper_blades / 60.0:.2f} Hz '
                         f'com {self.chopper_blades} pás (duty {st[1]:.1f} %).')
        if not self.ext_sync.ready():
            txt += ' <span style="color:#b05000;">⚠ mic</span>'
            info += '\nMicrofone: aguardando o farol do STM32 (alinhamento com o OPT101).'
        self.lbl_ext.setText(txt)
        self.lbl_ext.setToolTip(info + '\n\nFrequência detectada no OPT101 (média do último segundo), desvio padrão dela e\n'
                                'oscilação rms da fase da luz em relação ao PLL (● travado). O INMP441 usa a mesma referência\n'
                                'depois que o farol do STM32 alinha os dois fluxos (alguns segundos depois de conectar).')

    def _ext_follow(self, now):
        '''Modo óptico: a frequência de trabalho (FFT, janelas, cortes automáticos, ganho do OSR) segue a
        detectada no OPT101.'''
        self._update_ext_label()
        r = self.ext_ref
        if r.state != 'TRACK' or r.f_mean is None:
            return
        f = r.f_mean
        if abs(f - self.ref_freq) > 1e-3 * f:
            self.ref_freq = f
            with self.dsp_lock:
                self.dsp.ref_freq = f
            with self.audio_lock:
                self.audio_freq = f
                self.audio_li.ref_freq = f
            if self.chopper_sim is None and not self.chopper_mode:
                self._set_spin(self.sp_freq, f)
        # cortes automáticos (τ, passa-altas) só quando a frequência muda bastante e fora de varreduras
        if (r.locked and not self.dual_active and not self.sweep_active
                and (self._ext_tuned_f is None or abs(np.log(f / self._ext_tuned_f)) > np.log(1.15))):
            self._ext_tuned_f = f
            self.apply_frequency(f, command=False)

    def on_simulate(self, checked):
        self.simulating = checked
        if self.ext_mode:
            self._ext_restart()
            return
        self.simulator.reset()
        with self.dsp_lock:
            self.rx_bytes.clear()
        with self.audio_lock:
            self.audio_sim.reset()
            self.audio_last_sequence = None
            self.audio_gap_samples = 0
            self.audio_received_samples = 0
            self.audio_valid_samples = 0
            self.audio_write_index = 0
            self.audio_wait_started = time.perf_counter()
            self._audio_reset_lockin()
        self._clear_audio_wave()
        self.curve_audio_fft.setData([], [])

    def on_window(self, val):
        self.user_window = val
        self.update_raw_window()

    def update_raw_window(self):
        '''Janela do osciloscópio: a escolhida pelo usuário, limitada a MAX_SCOPE_CYCLES ciclos
        quando a modulação passa de REDUCED_VIEW_HZ.'''
        reduced = self.ref_freq > REDUCED_VIEW_HZ
        window = MAX_SCOPE_CYCLES / self.ref_freq if reduced else self.user_window
        self._set_spin(self.sp_window, window)
        self.lbl_reduced.setVisible(reduced)
        if reduced:
            self.lbl_reduced.setPos(window / 2.0, 0.6)
        if abs(window - self.raw.window) < 1e-9:
            return
        self.raw.resize(window)
        self.plot_raw.getPlotItem().setXRange(0, self.raw.window, padding=0)
        for c in (self.c_adc_a, self.c_adc_b, self.c_ref_a, self.c_ref_b):
            c.setData([], [])

    def on_mains(self, checked):
        with self.dsp_lock:
            self.dsp.set_mains_filter(checked)

