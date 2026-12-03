'''Modo Chopper (2.8.0): calibração da ventoinha (faixa "boa" de rotação), faixa de frequência e espera pela
estabilização da ventoinha nas varreduras. As rotinas básicas (R<rpm>, pás, set_fan) ficam em soi_win_comum.'''
from soi_comum import *  # noqa: F401,F403
import math

from soi_i18n import tr


def _t(template, *args):
    '''Texto traduzido (a chave é o modelo em português) já formatado.'''
    return tr(template) % args


class ChopperMixin:
    # Tempos da calibração (s); instância pode trocar (testes)
    FAN_CAL_MAX_HOLD = 10.0       # ventoinha a 100 % antes de medir o máximo
    FAN_CAL_STEP_HOLD = 6.0       # cada degrau de duty na busca do mínimo
    FAN_CAL_RANGE_HOLD = 8.0      # medida nos duties finais (mínimo estável e máximo)
    FAN_CAL_STABLE_REL = 0.05     # desvio padrão relativo máximo para considerar a rotação estável
    FAN_CAL_START_DUTY = 40.0
    FAN_CAL_STEP = 2.5
    FAN_CAL_MARGIN = 0.0          # sem margem (Marcos, 02/12: com +5 % o mínimo ficou alto demais, 102 Hz contra 83 Hz estáveis)
    CHOPPER_READY_TIMEOUT = 20.0  # espera máxima (s) pela ventoinha e pelo OPT101 em cada ponto da varredura (pior caso medido: 5,6 s)

    CHOPPER_PROMPT_MS = 30000     # sem resposta à pergunta de ponto que não chegou: escolhe "pular e ajustar a faixa"

    chopper_rpm_range = None      # (rpm mín, rpm máx) da faixa "boa"; None = não calibrada
    fan_cal = None                # estado da calibração em curso

    # ------------------------------------------------------------ Faixa
    def load_chopper_range(self):
        s = QtCore.QSettings('LCTM', 'SOI Controller')
        try:
            lo, hi = float(s.value('chopper_rpm_lo')), float(s.value('chopper_rpm_hi'))
            if 0 < lo < hi:
                self.chopper_rpm_range = (lo, hi)
        except (TypeError, ValueError):
            pass

    def set_chopper_range(self, lo, hi, save=True):
        '''Faixa de rotação (rpm) da ventoinha usada pelo modo Chopper; (0, 0) ou lo ≥ hi apaga.'''
        if lo and hi and 0 < lo < hi:
            self.chopper_rpm_range = (float(lo), float(hi))
        else:
            self.chopper_rpm_range = None
        if save:
            s = QtCore.QSettings('LCTM', 'SOI Controller')
            r = self.chopper_rpm_range
            s.setValue('chopper_rpm_lo', r[0] if r else '')
            s.setValue('chopper_rpm_hi', r[1] if r else '')
            self._chopper_to_sweep_limits()
        self._update_chopper_range_label()

    def _chopper_to_sweep_limits(self):
        '''A faixa calibrada (ou digitada) passa para o início e o fim da varredura em frequência (Marcos, 02/12):
        arredondados para dentro da faixa (0,1 Hz), para o primeiro e o último ponto serem atingíveis.'''
        r = self.chopper_range_hz()
        if r is None or not hasattr(self, 'sp_dual_f0'):
            return
        f0, f1 = math.ceil(r[0] * 10 - 1e-6) / 10.0, math.floor(r[1] * 10 + 1e-6) / 10.0
        if f1 > f0:
            self.sp_dual_f0.setValue(f0)
            self.sp_dual_f1.setValue(f1)

    def chopper_range_hz(self):
        r = self.chopper_rpm_range
        if r is None:
            return None
        k = max(1, self.chopper_blades) / 60.0
        return r[0] * k, r[1] * k

    def _chopper_filter(self, vals):
        '''Frequências planejadas da varredura limitadas à faixa da ventoinha (só no modo Chopper).'''
        if not self.chopper_mode:
            return vals
        r = self.chopper_range_hz()
        if r is None:
            return vals
        return [v for v in vals if r[0] * 0.999 <= v <= r[1] * 1.001]

    def _update_chopper_range_label(self):
        lbl = getattr(self, 'lbl_chop_range', None)
        if lbl is None:
            return
        r = self.chopper_range_hz()
        if self.fan_cal is not None:
            lbl.setText(f'<span style="color:#b05000;">{self.fan_cal["msg"]}</span>')
        elif r is None:
            lbl.setText('<span style="color:#b05000;">Faixa da ventoinha: não calibrada</span>')
        else:
            lbl.setText(_t('Faixa da ventoinha: <b>%.1f a %.1f Hz</b> (%.0f a %.0f rpm)', *(r[0], r[1], self.chopper_rpm_range[0], self.chopper_rpm_range[1])))

    # ------------------------------------------------------------ Calibração
    def toggle_fan_calibration(self):
        if self.fan_cal is not None:
            self._fan_cal_end(False, 'Calibração da ventoinha cancelada.')
            return
        if not self.chopper_mode:
            self.flash('Escolha o modo Chopper em Configurações para calibrar a ventoinha.')
            return
        if self.sweep_active or self.dual_active:
            self.flash('Termine ou cancele a varredura antes de calibrar a ventoinha.')
            return
        if not self.link.connected and not self.simulating:
            self.flash('Sem STM32 conectado.')
            return
        self.fan_cal = {'phase': 'max', 't0': time.perf_counter(), 'samples': [], 'duty': 100.0, 'msg': '',
                        'min_duty': None, 'rpm_lo': None, 'rpm_hi': None, 'hi_duty': 100.0 - self.FAN_CAL_MARGIN,
                        'hi_tries': 0, 'prev': (self.fan_mode, self.fan_value)}
        self.set_fan(1, 100.0)
        self.fan_cal['msg'] = 'Calibrando: ventoinha a 100 % (máximo)…'
        self.fan_cal_timer = QtCore.QTimer(self)
        self.fan_cal_timer.timeout.connect(self._fan_cal_step)
        self.fan_cal_timer.start(250)
        self._fan_cal_ui(True)
        self.flash('Calibrando a ventoinha: máximo, mínimo estável e as duas pontas da faixa (~1 a 2 min).', 6.0)

    def _fan_cal_ui(self, running):
        for b in (getattr(self, 'btn_chop_cal', None), getattr(self, 'btn_chop_cal_cfg', None)):
            try:
                if b is not None:
                    b.setText('⏹ Cancelar calibração' if running else 'Calibrar ventoinha')
            except RuntimeError:
                pass                  # botão das Configurações com a janela já fechada
        self._update_chopper_range_label()

    @staticmethod
    def _rpm_stats(samples, window_s):
        '''(média, desvio relativo) dos rpm medidos nos últimos window_s segundos.'''
        if not samples:
            return 0.0, 1.0
        t_last = samples[-1][0]
        v = np.array([r for t, r in samples if t >= t_last - window_s], dtype=float)
        if v.size == 0 or v.mean() <= 0:
            return 0.0, 1.0
        return float(v.mean()), float(v.std() / v.mean())

    def _fan_cal_hold(self, phase):
        return {'max': self.FAN_CAL_MAX_HOLD, 'down': self.FAN_CAL_STEP_HOLD}.get(phase, self.FAN_CAL_RANGE_HOLD)

    def _fan_cal_next(self, phase, duty, msg):
        c = self.fan_cal
        c.update(phase=phase, duty=duty, t0=time.perf_counter(), samples=[], msg=msg)
        self.set_fan(1, duty)
        self._update_chopper_range_label()

    def _fan_cal_step(self):
        c = self.fan_cal
        if c is None:
            return
        now = time.perf_counter()
        st = self.fan_state()
        if st is not None:
            c['samples'].append((now, float(st[0])))
        elif now - c['t0'] > 5.0 and not c['samples']:
            self._fan_cal_end(False, 'Calibração da ventoinha: o STM32 não informa a rotação (firmware 2.7.0 ou mais novo, '
                                     'tacômetro ligado em PA1?).')
            return
        if now - c['t0'] < self._fan_cal_hold(c['phase']):
            return
        win = 0.5 * self._fan_cal_hold(c["phase"])
        mean, rel = self._rpm_stats(c['samples'], win)
        ph = c['phase']
        if ph == 'max':
            c['rpm_max'] = mean
            if mean <= 0:
                self._fan_cal_end(False, 'Calibração da ventoinha: sem rotação a 100 % (ventoinha desligada ou tacômetro '
                                         'desconectado).')
                return
            self._fan_cal_next('idle', 0.0, 'Calibrando: marcha lenta (duty 0 %)…')
        elif ph == 'idle':
            c['rpm_idle'] = mean                # a ventoinha de 4 fios não para em duty 0: gira na marcha lenta
            self._fan_cal_next('down', self.FAN_CAL_START_DUTY,
                               _t('Calibrando: procurando a rotação mínima estável (%.0f %%)…', *(self.FAN_CAL_START_DUTY,)))
        elif ph == 'down':
            stable = mean > 0 and rel <= self.FAN_CAL_STABLE_REL
            duty = c['duty']
            if stable:
                c['min_duty'], c['min_rpm'] = duty, mean
                if duty - self.FAN_CAL_STEP < self.FAN_CAL_STEP - 1e-9:
                    self._fan_cal_after_min()
                else:
                    self._fan_cal_next('down', duty - self.FAN_CAL_STEP,
                                       _t('Calibrando: procurando a rotação mínima estável (%.0f %%)…', *(duty - self.FAN_CAL_STEP,)))
            elif c['min_duty'] is None:
                self._fan_cal_end(False, _t('Calibração da ventoinha: rotação instável já com %.0f %% (desvio %.0f %%). '
                                         'Defina a faixa manualmente.', *(duty, rel * 100)))
            else:
                self._fan_cal_after_min()
        elif ph == 'lo':
            c['rpm_lo'] = mean
            self._fan_cal_next('hi', c['hi_duty'], _t('Calibrando: máximo (%.0f %%)…', *(c['hi_duty'],)))
        elif ph == 'hi':
            if rel > self.FAN_CAL_STABLE_REL and c['hi_tries'] < 3:
                c['hi_tries'] += 1
                c['hi_duty'] -= self.FAN_CAL_STEP
                self._fan_cal_next('hi', c['hi_duty'], _t('Calibrando: rotação alta instável, tentando %.0f %%…', *(c['hi_duty'],)))
                return
            c['rpm_hi'] = mean
            lo, hi = c['rpm_lo'], c['rpm_hi']
            if not lo or not hi or hi <= lo * 1.2:
                self._fan_cal_end(False, _t('Calibração da ventoinha: faixa estreita demais (%.0f a %.0f rpm). '
                                         'Defina a faixa manualmente.', *(lo, hi)))
                return
            idle = c.get('rpm_idle') or 0.0
            if idle > 0 and hi > 1.1 * idle * 1.2:
                lo = max(lo, 1.1 * idle)         # piso: 10 % acima da marcha lenta (abaixo dela a ventoinha não chega)
            self.set_chopper_range(lo, hi)
            r = self.chopper_range_hz()
            msg = _t('Ventoinha calibrada: %.1f a %.1f Hz (%.0f a %.0f rpm; duty %.0f a %.0f %%). Os limites da varredura passaram para essa faixa.', *(r[0], r[1], lo, hi, c['min_duty'] + self.FAN_CAL_MARGIN, c['hi_duty']))
            if idle > 0:
                msg += ' ' + _t('Marcha lenta: %.1f Hz.', idle * max(1, self.chopper_blades) / 60.0)
            self._fan_cal_end(True, msg)

    def _fan_cal_after_min(self):
        c = self.fan_cal
        lo_duty = min(c['min_duty'] + self.FAN_CAL_MARGIN, 100.0 - 2 * self.FAN_CAL_MARGIN)
        self._fan_cal_next('lo', lo_duty, _t('Calibrando: mínimo estável (%.0f %%)…', *(lo_duty,)))

    def _fan_cal_end(self, ok, msg):
        t = getattr(self, 'fan_cal_timer', None)
        if t is not None:
            t.stop()
        c, self.fan_cal = self.fan_cal, None
        self.set_fan(0, 0.0)
        self._fan_cal_ui(False)
        self.flash(msg, 10.0)
        print(msg, flush=True)
        self.fan_cal_msg = msg
        if self.chopper_mode:
            # volta à frequência de antes, dentro da faixa nova
            self._chopper_apply(self.sp_freq.value())

    # ------------------------------------------------------------ Varredura
    def _chopper_pwm_check(self):
        '''Varredura no modo Chopper com o laser fora de 100 %: pergunta (Executar assim / Executar com 100 %).
        Devolve False se o usuário cancelar.'''
        if abs(self.sp_power.value() - 100.0) < 1e-6:
            return True
        off = self.sp_power.value() <= 0.0
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle(tr('Varredura'))
        box.setText(tr('PWM fora de 100%'))
        box.setInformativeText(tr('Laser desligado (PWM 0): o OPT101 não vê luz modulada e não trava, e o microfone usa a fase '
                                  'do OPT101 como referência. A varredura não mediria nada.') if off else
                               _t('O laser está em %g %%: o sinal fica menor. Executar a varredura assim ou com 100 %%?',
                                  self.sp_power.value()))
        keep = None if off else box.addButton(tr('Executar assim'), QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        fix = box.addButton(tr('Executar com 100%'), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr('Cancelar'), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(fix)
        box.exec()
        if box.clickedButton() is fix:
            self.sp_power.setValue(100.0)
            self.on_power(100.0)
            return True
        return box.clickedButton() is keep

    def _chopper_ready(self):
        '''Modo Chopper na varredura: OPT101 travado na frequência pedida (dentro de CHOPPER_FREQ_TOL).'''
        r = self.ext_ref
        if r.state != 'TRACK' or r.f_mean is None or not r.locked:
            return False
        target = self.sp_freq.value()
        return target > 0 and abs(r.f_mean / target - 1.0) <= CHOPPER_FREQ_TOL

    # ------------------------------------------------------------ Ponto que não chega à frequência
    def _chopper_point_timeout(self, v, now, head):
        '''A varredura esperou CHOPPER_READY_TIMEOUT s e a ventoinha/OPT101 não chegou a v Hz (a faixa calibrada pode
        ter mudado com a ventoinha aquecida). Pergunta o que fazer; em medida sem ninguém (Medidas em Série, sem janela)
        ou sem resposta em 30 s, escolhe pular o ponto e ajustar a faixa. A varredura fica pausada enquanto pergunta.'''
        self._chop_prompt = True
        self._chop_prompt_v = v
        reached = self._chopper_reached_hz()
        txt = _t('A ventoinha não chegou perto de %g Hz em %.0f s (chegou a %s). A faixa calibrada pode ter mudado com a '
                 'ventoinha aquecida.', v, self.CHOPPER_READY_TIMEOUT,
                 f'{reached:.1f} Hz' if reached is not None else tr('rotação desconhecida'))
        unattended = getattr(self, 'headless', False) or getattr(self, 'series_active', False) or not self.isVisible()
        if unattended:
            self._chopper_decide('skip_adjust', v)
            return
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle(tr('Varredura no modo Chopper'))
        box.setText(txt)
        box.setInformativeText(tr('Sem resposta em 30 s: pula o ponto e ajusta a faixa.'))
        b_adj = box.addButton(tr('Pular e ajustar a faixa'), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        b_skip = box.addButton(tr('Pular só o ponto'), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        b_meas = box.addButton(tr('Medir assim'), QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        b_cal = box.addButton(tr('Parar e recalibrar'), QtWidgets.QMessageBox.ButtonRole.ActionRole)
        box.setDefaultButton(b_adj)
        self._chop_box = box
        choice = {b_adj: 'skip_adjust', b_skip: 'skip', b_meas: 'measure', b_cal: 'recal'}

        def done():
            if not getattr(self, '_chop_prompt', False):
                return
            self._chopper_decide(choice.get(box.clickedButton(), 'skip_adjust'), v)
        box.finished.connect(lambda _=0: done())
        QtCore.QTimer.singleShot(self.CHOPPER_PROMPT_MS, lambda: box.isVisible() and b_adj.click())
        box.open()

    def _chopper_reached_hz(self):
        st = self.fan_state()
        return float(st[0]) * max(1, self.chopper_blades) / 60.0 if st is not None and st[0] else None

    def _chopper_decide(self, choice, v):
        self._chop_prompt = False
        if not self.dual_active:
            return                                       # varredura cancelada com a pergunta aberta
        now = time.perf_counter()
        if choice == 'measure':
            self._chop_timeout_warned = True
            self._dual_start_measuring(now)
            return
        if choice == 'recal':
            self.dual_rep = None
            self._end_dual_sweep()
            self.toggle_fan_calibration()
            return
        if choice == 'skip_adjust':
            reached = self._chopper_reached_hz()
            r = self.chopper_range_hz()
            if reached is not None and r is not None and self.chopper_rpm_range is not None:
                k = 60.0 / max(1, self.chopper_blades)
                lo, hi = self.chopper_rpm_range
                if v > reached:
                    hi = max(lo * 1.2, 0.97 * reached * k)
                else:
                    lo = min(hi / 1.2, 1.03 * reached * k)
                self.set_chopper_range(lo, hi)
                rr = self.chopper_range_hz()
                self.flash(_t('Faixa da ventoinha ajustada para %.1f a %.1f Hz (a ventoinha não chegou a %g Hz).',
                              rr[0], rr[1], v), 10.0)
                # pontos que sobram na varredura e ficaram fora da faixa nova são descartados
                keep = self._chopper_filter(self.dual_values[self.dual_idx + 1:])
                self.dual_values = list(self.dual_values[:self.dual_idx + 1]) + list(keep)
        else:
            self.flash(_t('Ponto de %g Hz pulado: a ventoinha não chegou a ele.', v), 8.0)
        self.dual_params.setdefault('skipped', []).append(float(v))
        print(_t('Modo Chopper: ponto de %g Hz pulado (a ventoinha não chegou a ele em %.0f s).', v,
                 self.CHOPPER_READY_TIMEOUT), flush=True)
        self._dual_next(now)
