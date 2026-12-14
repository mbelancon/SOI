'''Modo Chopper (2.8.0): calibração da ventoinha (faixa "boa" de rotação), faixa de frequência e espera pela
estabilização da ventoinha nas varreduras. As rotinas básicas (R<rpm>, pás, set_fan) ficam em soi_win_comum.'''
from soi_comum import *  # noqa: F401,F403
import math
import os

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
    FAN_CAL_IDLE_MAX = 45.0       # marcha lenta: espera a desaceleração terminar (desvio < 0,5 % em 2 s), até 45 s
    FAN_CAL_IDLE_REL = 0.005
    FAN_CAL_START_DUTY = 40.0
    FAN_CAL_STEP = 2.5
    FAN_CAL_MARGIN = 0.0          # sem margem (Marcos, 02/12: com +5 % o mínimo ficou alto demais, 102 Hz contra 83 Hz estáveis)
    CHOPPER_READY_TIMEOUT = 20.0  # espera máxima (s) pela ventoinha e pelo OPT101 em cada ponto da varredura (pior caso medido: 5,6 s)

    CHOPPER_SWEEP_FRAC = 0.95     # a varredura vai até 95 % da rpm máxima calibrada: no topo a malha não tem folga (10/12)
    CHOPPER_RING2_MAX_RPM = 4400.0  # anel de 2 furos: acima disso o disco vibra na 2ª harmônica (10/12; 147 Hz)
    CHOPPER_RPM_TOL = 0.005       # ponto da varredura: rotação a ±0,5 % do alvo …
    CHOPPER_RPM_HOLD = 1.0        # … por 1 s antes de medir
    CHOPPER_SLOW_S = 10.0         # ponto que espera mais que isto: o log ganha o desvio da rpm
    CHOPPER_AMP_WARN = 0.3        # amplitude do OPT101 abaixo desta fração da maior vista nos pontos travados: aviso
    CHOPPER_UNLOCK_GRACE = 5.0    # rotação e frequência do OPT101 ok, mas PLL sem travar: mede depois de tanto tempo (s)

    CHOPPER_PROMPT_MS = 30000     # sem resposta à pergunta de ponto que não chegou: escolhe "pular e ajustar a faixa"

    _rpm_hist = []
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
        r = self.chopper_sweep_range_hz()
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

    def chopper_sweep_range_hz(self):
        '''Faixa das varreduras: a calibrada, com teto de 95 % da rpm máxima e, no anel de 2 furos, de 4400 rpm.'''
        r = self.chopper_rpm_range
        if r is None:
            return None
        lo, hi = r
        cap = hi * self.CHOPPER_SWEEP_FRAC
        if self.chopper_blades == 2:
            cap = min(cap, self.CHOPPER_RING2_MAX_RPM)
        k = max(1, self.chopper_blades) / 60.0
        return lo * k, (cap if cap > lo else hi) * k

    def _chopper_filter(self, vals):
        '''Frequências planejadas da varredura limitadas à faixa da ventoinha (só no modo Chopper).'''
        if not self.chopper_mode:
            return vals
        r = self.chopper_sweep_range_hz()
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
        if c['phase'] == 'idle' and now - c['t0'] < self.FAN_CAL_IDLE_MAX:
            # 07/12: de 6000 rpm a ventoinha leva ~20 s para chegar à marcha lenta (~930 rpm); com 8 s fixos a calibração
            # media ~1440 rpm e o piso da faixa (1,1 × marcha lenta) ficava alto demais
            m_idle, rel_idle = self._rpm_stats(c['samples'], 2.0)
            if m_idle > 0 and rel_idle > self.FAN_CAL_IDLE_REL:      # parada (rpm 0) também conta como acomodada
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
    def _sweep_pwm_check(self):
        '''Início de varredura em frequência com o laser fora de 100 % (pedido do Marcos, 10/12): continuar com o PWM
        atual ou com 100 %. Devolve False se o usuário cancelar. Não pergunta em medida sem ninguém (Medidas em Série,
        linha de comando), nas repetições, na modulação externa, nem depois do warm-up (já perguntou no clique).'''
        if (getattr(self, '_pwm_asked', False) or getattr(self, 'series_active', False)
                or getattr(self, 'headless', False) or not self.isVisible() or (self.ext_mode and not self.chopper_mode)):
            return True
        pwm = self.sp_power.value()
        if pwm <= 0 and not self.ext_mode:      # feixe desligado pela varredura anterior: volta ao PWM de antes
            pwm = getattr(self, 'pwm_before_off', None) or 0.0
        if abs(pwm - 100.0) < 1e-6:
            return True
        off = pwm <= 0.0
        box = QtWidgets.QMessageBox(self)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle(tr('Varredura'))
        box.setText(tr('PWM fora de 100%'))
        box.setInformativeText(tr('Laser desligado (PWM 0): o OPT101 não vê luz modulada e não trava, e o microfone usa a fase '
                                  'do OPT101 como referência. A varredura não mediria nada.') if off else
                               _t('O laser está em %g %%: o sinal fica menor. Continuar com este PWM ou com 100 %%?', pwm))
        keep = None if off else box.addButton(tr('Continuar com o PWM atual'),
                                              QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        fix = box.addButton(tr('Continuar com PWM 100 %'), QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr('Cancelar'), QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(fix)
        box.exec()
        if box.clickedButton() is fix:
            self.sp_power.setValue(100.0)
            self.on_power(100.0)
            return True
        return keep is not None and box.clickedButton() is keep

    def _chopper_rpm_settled(self, now):
        '''Chamada a cada ciclo enquanto o ponto estabiliza: há quanto tempo o tacômetro está a ±0,5 % do alvo.'''
        st = self.fan_state()
        target = self._chopper_rpm(self.sp_freq.value())
        s = self._fan_sample()
        if s is not None and getattr(self, '_fan_trans', None) is None:
            h = self._rpm_hist
            if not h or s[0] != h[-1][0]:
                h.append(s[:3])
                while h[-1][0] - h[0][0] > 10.0:
                    h.pop(0)
        if (st is None or getattr(self, '_fan_trans', None) is not None or target <= 0
                or abs(st[0] - target) > self.CHOPPER_RPM_TOL * target):
            self._rpm_ok_since = None
            return False
        if getattr(self, '_rpm_ok_since', None) is None:
            self._rpm_ok_since = now
        return now - self._rpm_ok_since >= self.CHOPPER_RPM_HOLD

    def _chopper_log_slow(self, v, waited):
        '''Ponto demorado (pedido do Marcos, 10/12): o desvio da rpm nos últimos 10 s vai para o log.'''
        if waited < self.CHOPPER_SLOW_S or not self._rpm_hist:
            return
        target = self._chopper_rpm(self.sp_freq.value())
        rpm = np.array([x[1] for x in self._rpm_hist], float)
        if target <= 0:
            return
        print(_t('Modo Chopper: ponto de %g Hz esperou %.0f s; rpm alvo %.0f: média %.0f, mín %.0f, máx %.0f, desvio padrão '
                 '%.2f %%, %.0f %% das leituras a ±0,5 %%; duty %.1f %%; OPT101 %s.', v, waited, target, rpm.mean(),
                 rpm.min(), rpm.max(), 100 * rpm.std() / target,
                 100 * np.mean(np.abs(rpm - target) <= self.CHOPPER_RPM_TOL * target),
                 np.mean([x[2] for x in self._rpm_hist]),
                 tr('travado') if self._chopper_ready() else tr('sem travar')), flush=True)

    def _chopper_range_restore(self):
        '''Faixa reduzida por um ponto pulado vale só naquela varredura: volta a faixa salva.'''
        r = getattr(self, '_range_before_skip', None)
        if r is not None:
            self._range_before_skip = None
            self.set_chopper_range(r[0], r[1], save=False)

    def _chopper_ready(self):
        '''Modo Chopper na varredura: OPT101 travado na frequência pedida (dentro de CHOPPER_FREQ_TOL).'''
        r = self.ext_ref
        if r.state != 'TRACK' or r.f_mean is None or not r.locked:
            return False
        target = self.sp_freq.value()
        return target > 0 and abs(r.f_mean / target - 1.0) <= CHOPPER_FREQ_TOL

    def _chopper_freq_ok(self):
        '''OPT101 seguindo uma frequência a menos de CHOPPER_FREQ_TOL da pedida, travado ou não.'''
        r = self.ext_ref
        if r.state != 'TRACK' or r.f_mean is None:
            return False
        target = self.sp_freq.value()
        return target > 0 and abs(r.f_mean / target - 1.0) <= CHOPPER_FREQ_TOL

    def _chopper_point_ready(self, now, v):
        '''Ponto da varredura pronto para medir: rotação a ±0,5 % por 1 s e OPT101 travado na frequência. Se a rotação
        e a frequência do OPT101 já estão certas mas o PLL não trava (erro de fase médio acima do limite), espera
        CHOPPER_UNLOCK_GRACE s e mede mesmo assim, com uma linha no log; antes (≤ 2.22.0) o ponto esperava 20 s e a
        interface perguntava, dizendo que a ventoinha não chegou à frequência (14/12).'''
        rpm_ok = self._chopper_rpm_settled(now)
        if rpm_ok and self._chopper_ready():
            self._unlock_since = None
            self._chopper_amp_check(v, True)
            return True
        if rpm_ok and self._chopper_freq_ok():
            if getattr(self, '_unlock_since', None) is None:
                self._unlock_since = now
            if now - self._unlock_since >= self.CHOPPER_UNLOCK_GRACE:
                if not getattr(self, '_unlock_logged', False):
                    self._unlock_logged = True
                    r = self.ext_ref
                    print(_t('Modo Chopper: ponto de %g Hz medido com o PLL do OPT101 sem travar (rotação e frequência ok): '
                             'f %.2f Hz, fase ±%.1f° rms.', v, r.f_mean, r.jitter_deg if r.jitter_deg is not None else float('nan')),
                          flush=True)
                self._chopper_amp_check(v, False)
                return True
        else:
            self._unlock_since = None
        return False

    def _chopper_amp_check(self, v, locked):
        '''Avisa (uma vez por ponto) se a amplitude do OPT101 está abaixo de CHOPPER_AMP_WARN da maior vista em pontos
        travados desta sessão: feixe fora do anel, laser fraco ou sensor tapado (14/12: caiu ~100×, o PLL não travava).'''
        amp = getattr(self.ext_ref, 'amp', None)
        if amp is None or not amp > 0:
            return
        ref = getattr(self, '_chop_amp_ref', None)
        if locked and (ref is None or amp > ref):
            self._chop_amp_ref = ref = float(amp)
        if ref and amp < self.CHOPPER_AMP_WARN * ref and not getattr(self, '_amp_warned', False):
            self._amp_warned = True
            pct = 100.0 * amp / ref
            print(_t('Modo Chopper: ponto de %g Hz com o OPT101 em %.1f %% da amplitude de referência (feixe fora do anel, '
                     'laser fraco ou sensor coberto?).', v, pct), flush=True)
            self.flash(_t('⚠ OPT101 com só %.1f %% do sinal de referência em %g Hz: confira o feixe e o alinhamento.',
                          pct, v), 12.0)

    # ------------------------------------------------------------ Ponto que não chega à frequência
    def _chopper_point_timeout(self, v, now, head):
        '''A varredura esperou CHOPPER_READY_TIMEOUT s e a ventoinha/OPT101 não chegou a v Hz (a faixa calibrada pode
        ter mudado com a ventoinha aquecida). Pergunta o que fazer; em medida sem ninguém (Medidas em Série, sem janela)
        ou sem resposta em 30 s, escolhe pular o ponto e ajustar a faixa. A varredura fica pausada enquanto pergunta.'''
        self._chop_prompt = True
        self._chop_prompt_v = v
        reached = self._chopper_reached_hz()
        if self._chopper_fan_at(v):
            r = self.ext_ref
            txt = _t('A ventoinha está em %.1f Hz, perto de %g Hz, mas o OPT101 não chegou a essa frequência em %.0f s '
                     '(leitura %s). Confira o feixe e o sinal do OPT101.', reached, v, self.CHOPPER_READY_TIMEOUT,
                     f'{r.f_mean:.1f} Hz' if r.state == 'TRACK' and r.f_mean is not None else tr('sem referência'))
        else:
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

    def _chopper_fan_at(self, v):
        '''A rotação (tacômetro) já está a menos de CHOPPER_FREQ_TOL da frequência pedida: o problema não é a ventoinha.'''
        reached = self._chopper_reached_hz()
        return reached is not None and v > 0 and abs(reached / v - 1.0) <= CHOPPER_FREQ_TOL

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
        if choice == 'skip_adjust' and not self._chopper_fan_at(v):
            reached = self._chopper_reached_hz()
            r = self.chopper_range_hz()
            if reached is not None and r is not None and self.chopper_rpm_range is not None:
                k = 60.0 / max(1, self.chopper_blades)
                lo, hi = self.chopper_rpm_range
                if v > reached:
                    hi = max(lo * 1.2, 0.97 * reached * k)
                else:
                    lo = min(hi / 1.2, 1.03 * reached * k)
                if getattr(self, '_range_before_skip', None) is None:
                    self._range_before_skip = self.chopper_rpm_range
                self.set_chopper_range(lo, hi, save=False)
                rr = self.chopper_range_hz()
                self.flash(_t('Faixa da ventoinha reduzida para %.1f a %.1f Hz só nesta varredura (a ventoinha não chegou a %g Hz).',
                              rr[0], rr[1], v), 10.0)
                # pontos que sobram na varredura e ficaram fora da faixa nova são descartados
                keep = self._chopper_filter(self.dual_values[self.dual_idx + 1:])
                self.dual_values = list(self.dual_values[:self.dual_idx + 1]) + list(keep)
        elif self._chopper_fan_at(v):
            self.flash(_t('Ponto de %g Hz pulado: o OPT101 não chegou a essa frequência (a ventoinha está nela).', v), 8.0)
        else:
            self.flash(_t('Ponto de %g Hz pulado: a ventoinha não chegou a ele.', v), 8.0)
        self.dual_params.setdefault('skipped', []).append(float(v))
        if self._chopper_fan_at(v):
            print(_t('Modo Chopper: ponto de %g Hz pulado (a ventoinha está nele, mas o OPT101 não chegou a essa frequência '
                     'em %.0f s).', v, self.CHOPPER_READY_TIMEOUT), flush=True)
        else:
            print(_t('Modo Chopper: ponto de %g Hz pulado (a ventoinha não chegou a ele em %.0f s).', v,
                     self.CHOPPER_READY_TIMEOUT), flush=True)
        self._dual_next(now)

    # ------------------------------------------------------------ Pás do disco (2.12.0)
    # Disco de anéis concêntricos (10/12: 2, 10 e 50 furos): o número de pás é o do anel por onde passa o feixe. A detecção
    # compara a frequência dominante da luz no OPT101 com a rotação do tacômetro (f_luz / f_rotação = pás).
    BLADE_RINGS_DEFAULT = (2, 10, 50)   # anéis do disco instalado; outra lista em Configurações
    BLADES_MAX = 200
    BLADE_DETECT_TOL = 0.04       # pico procurado a ±4 % de N × rotação, para cada anel N (2.18.3)
    BLADE_DETECT_MS = 2000        # período da detecção automática
    BLADE_DETECT_WIN = 1.0        # s de OPT101 usados na FFT

    def init_blade_detect(self):
        s = QtCore.QSettings('LCTM', 'SOI Controller')
        self.blade_rings = self.parse_rings(s.value('chopper_rings')) or self.BLADE_RINGS_DEFAULT
        self._blade_prev_rpm = None
        self._blade_seen = None               # último anel lido pelo OPT101 (para o rótulo "detectado")
        v = s.value('chopper_blades_auto')
        self.blades_auto = True if v is None else str(v).lower() in ('1', 'true')
        self._blade_votes = []
        self.blade_detect_msg = ''
        self._blade_timer = QtCore.QTimer(self)
        self._blade_timer.timeout.connect(self._blade_auto_tick)
        self._blade_timer.start(self.BLADE_DETECT_MS)

    def parse_rings(self, text):
        '''"2, 10, 50" → (2, 10, 50); None se não houver número válido (um QSettings pode devolver lista).'''
        if isinstance(text, (list, tuple)):
            text = ','.join(str(x) for x in text)
        try:
            v = sorted({int(p) for p in str(text).replace(';', ',').replace(' ', ',').split(',') if p})
        except ValueError:
            return None
        return tuple(n for n in v if 1 <= n <= self.BLADES_MAX) or None

    def set_blade_rings(self, text):
        '''Lista de anéis do disco (Configurações): a detecção arredonda a razão para um deles.'''
        rings = self.parse_rings(text)
        if rings is None or rings == self.blade_rings:
            return
        self.blade_rings = rings
        self._blade_votes = []
        self._blade_warned = None
        QtCore.QSettings('LCTM', 'SOI Controller').setValue('chopper_rings', ', '.join(map(str, rings)))
        for cmb, *_ in getattr(self, '_blade_widgets', []):
            if self._alive(cmb):
                cmb.blockSignals(True)
                cmb.clear()
                cmb.addItems([str(m) for m in rings])
                cmb.setCurrentText(str(self.chopper_blades))
                cmb.blockSignals(False)

    def _chopper_osr(self):
        '''Modo Chopper: o anel de muitos furos passa de FS/4 da sobreamostragem atual (50 furos: até 5 kHz); baixa o
        OSR para o maior que ainda dá 4 amostras por período na frequência máxima do anel.'''
        if self.sweep_active or self.dual_active or not self.chopper_mode:
            return
        r = self.chopper_range_hz()
        f_max = min(5000.0, r[1] if r else self.chopper_blades * 6000.0 / 60.0)
        if f_max <= RATE.FS / 4.0:
            return
        safe = [o for o in OSR_CHOICES if f_max <= RAW_FS / o / 4.0]
        if safe and max(safe) < self.osr:
            self.cmb_osr.setCurrentIndex(OSR_CHOICES.index(max(safe)))
            self.flash(_t('Sobreamostragem reduzida para %dx: o anel de %d furos chega a %.0f Hz.',
                          max(safe), self.chopper_blades, f_max), 8.0)

    def set_blades_auto(self, on):
        self.blades_auto = bool(on)
        self._blade_votes = []
        self._blade_seen = None
        QtCore.QSettings('LCTM', 'SOI Controller').setValue('chopper_blades_auto', self.blades_auto)
        self._sync_blade_widgets()

    def _sim_true_blades(self):
        '''Simulação: furos do anel "verdadeiro" do disco simulado (SOI_SIM_PAS); sem ela, o número escolhido.'''
        try:
            return max(1, int(os.environ.get('SOI_SIM_PAS', '')))
        except ValueError:
            return max(1, self.chopper_blades)

    def detect_blades(self):
        '''Pás do anel no feixe: pico dominante da luz (FFT do OPT101) dividido pela rotação do tacômetro.
        Devolve (pás ou None, mensagem).'''
        st = self.fan_state()
        if st is None or not st[0]:
            return None, tr('Detecção das pás: sem rotação no tacômetro.')
        f_rot = float(st[0]) / 60.0
        n = min(int(self.opt_valid_samples), int(RATE.FS * self.BLADE_DETECT_WIN))
        if n < int(RATE.FS * 0.25):
            return None, tr('Detecção das pás: OPT101 sem dados.')
        idx = (self.opt_write_index - n + np.arange(n)) % len(self.opt_history)
        x = self.opt_history[idx].astype(np.float64)
        x -= x.mean()
        w = self._hanning(n)
        spec = np.abs(np.fft.rfft(x * w))
        freq = np.fft.rfftfreq(n, 1.0 / RATE.FS)
        mains = np.zeros(freq.size, dtype=bool)                  # iluminação da sala: 60 Hz e harmônicos
        for m in range(1, 9):
            mains |= np.abs(freq - 60.0 * m) <= 1.5
        floor = 8.0 * float(np.median(spec))
        found = []                                               # (amplitude, anel, índice do pico)
        for ring in self.blade_rings:
            fe = ring * f_rot
            if fe > 0.45 * RATE.FS:
                continue
            tol = max(self.BLADE_DETECT_TOL * fe, 1.5 * (freq[1] - freq[0]))
            idx_ = np.nonzero((np.abs(freq - fe) <= tol) & ~mains)[0]
            if not idx_.size:
                continue
            k = int(idx_[np.argmax(spec[idx_])])
            if 0 < k < spec.size - 1 and spec[k] >= max(spec[k - 1], spec[k + 1]):   # pico, não a aba de outro
                found.append((spec[k], ring, k))
        amp, best, k = max(found, default=(0.0, None, 0))
        for ring in self.blade_rings:      # anel que cai em cima da rede (2 furos a 3600 rpm = 120 Hz): não dá para separar
            fe = ring * f_rot
            if fe <= 0.45 * RATE.FS and any(abs(fe - 60.0 * m) <= 1.5 for m in range(1, 9)):
                near = spec[np.abs(freq - fe) <= 1.5]
                if near.size and near.max() >= max(amp, floor):
                    return None, _t('Detecção das pás: o anel de %d cai sobre a rede elétrica (%.0f Hz); sem leitura '
                                    'nesta rotação.', ring, fe)
        if best is None or amp < floor or amp * 2.0 / w.sum() < 2.0:   # pico fraco ou sem luz modulada
            return None, _t('Detecção das pás: o OPT101 não vê luz modulada em nenhum anel do disco (%s) a %.1f Hz de '
                            'rotação.', ', '.join(map(str, self.blade_rings)), f_rot)
        a, b, c = spec[k - 1], spec[k], spec[k + 1]              # interpolação parabólica do pico
        den = a - 2 * b + c
        f_pk = freq[k] + (0.5 * (a - c) / den if den else 0.0) * (freq[1] - freq[0])
        ratio = f_pk / f_rot
        return best, _t('Detecção das pás: luz em %.1f Hz, rotação %.1f Hz (razão %.2f): anel de %d.',
                        f_pk, f_rot, ratio, best)

    def detect_blades_now(self):
        '''Botão "Detectar": aplica o resultado na hora.'''
        n, msg = self.detect_blades()
        self.blade_detect_msg = msg
        if n is not None and n != self.chopper_blades:
            self.set_chopper_blades(n)
            msg += ' ' + _t('Pás: %d.', n)
        self.flash(msg, 8.0)
        print(msg, flush=True)

    def _blade_auto_tick(self):
        '''Detecção automática no modo Chopper, fora de varreduras e da calibração: troca o número de pás quando duas
        detecções seguidas concordam num valor diferente do atual.'''
        if not hasattr(self, 'opt_history'):
            return
        busy = (self.sweep_active or self.dual_active or self.fan_cal is not None
                or getattr(self, 'series_active', False))
        if not self.chopper_mode or busy:
            self._blade_votes = []
            return
        st = self.fan_state()
        prev, self._blade_prev_rpm = self._blade_prev_rpm, (st[0] if st else None)
        at_target = st is not None and st[3] and st[2] and abs(st[0] - st[2]) <= 0.02 * st[2]
        steady = st is not None and prev and abs(st[0] - prev) <= 0.01 * prev
        if getattr(self, '_fan_trans', None) is not None or not (at_target or steady):
            self._blade_votes = []          # só com a rotação parada (no alvo, ou estável se o alvo for inalcançável)
            return
        n, msg = self.detect_blades()
        self.blade_detect_msg = msg
        self._blade_seen = n
        self._sync_blade_widgets()
        if n is None or n == self.chopper_blades:
            self._blade_votes = []
            self._blade_warned = None
            return
        self._blade_votes = (self._blade_votes + [n])[-2:]
        if len(self._blade_votes) == 2 and self._blade_votes[0] == n:
            self._blade_votes = []
            if not self.blades_auto:
                # 2.15.0: com o automático desligado só avisa (uma vez por anel detectado) que o tacômetro e o OPT101
                # discordam: o feixe provavelmente passou para outro anel
                if getattr(self, '_blade_warned', None) != n:
                    self._blade_warned = n
                    txt = _t('O OPT101 indica o anel de %d furos, mas a interface está com %d: troque o número de pás '
                             '(ou ligue o Automático).', n, self.chopper_blades)
                    self.flash(txt, 15.0)
                    print(txt + ' ' + msg, flush=True)
                return
            old = self.chopper_blades
            self.set_chopper_blades(n)
            txt = _t('Pás do chopper: %d → %d (detectado pelo OPT101 e pelo tacômetro).', old, n)
            self.flash(txt, 8.0)
            print(txt + ' ' + msg, flush=True)

    def make_blades_row(self):
        '''Linha "Pás: [anéis] [Detectar] [Automático]" (painel do modo Chopper e Configurações).'''
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        cmb = QtWidgets.QComboBox()
        cmb.setEditable(True)
        cmb.addItems([str(m) for m in self.blade_rings])
        cmb.setValidator(QtGui.QIntValidator(1, self.BLADES_MAX, cmb))
        cmb.setCurrentText(str(self.chopper_blades))
        cmb.setMinimumContentsLength(3)
        cmb.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        cmb.setToolTip('Furos do anel do disco por onde passa o feixe (outro valor pode ser digitado): f = pás × rpm / 60.\n'
                       'A lista de anéis é editada em Configurações.')

        def edited(*_):
            try:
                n = int(cmb.currentText())
            except ValueError:
                return
            if 1 <= n <= self.BLADES_MAX and n != self.chopper_blades:
                self.set_chopper_blades(n)
        cmb.activated.connect(edited)
        cmb.lineEdit().editingFinished.connect(edited)
        btn = QtWidgets.QPushButton('Detectar')
        btn.setToolTip('Compara a frequência da luz no OPT101 com a rotação do tacômetro e escolhe o anel do disco.\n'
                       'Precisa da ventoinha girando e do feixe passando pelo disco até o OPT101.')
        btn.clicked.connect(self.detect_blades_now)
        chk = QtWidgets.QCheckBox('Automático')
        chk.setChecked(self.blades_auto)
        chk.setToolTip('No modo Chopper, fora das varreduras, detecta o anel a cada 2 s e troca o número de pás quando\n'
                       'duas detecções seguidas concordam.')
        chk.toggled.connect(self.set_blades_auto)
        lbl = QtWidgets.QLabel('Pás:')
        state = QtWidgets.QLabel('')
        state.setStyleSheet('color:#707070;')
        row.addWidget(lbl)
        row.addWidget(cmb)
        row.addWidget(btn)
        row.addWidget(chk)
        row.addWidget(state)
        row.addStretch(1)
        self._blade_widgets = [w for w in getattr(self, '_blade_widgets', []) if self._alive(w[0])] + [(cmb, chk, btn, state)]
        self._sync_blade_widgets()
        return row

    @staticmethod
    def _alive(w):
        try:
            w.objectName()
            return True
        except RuntimeError:
            return False

    def _sync_blade_widgets(self):
        for cmb, chk, btn, state in getattr(self, '_blade_widgets', []):
            if not self._alive(cmb):
                continue
            if cmb.currentText() != str(self.chopper_blades) and not cmb.lineEdit().hasFocus():
                cmb.blockSignals(True)
                cmb.setCurrentText(str(self.chopper_blades))
                cmb.blockSignals(False)
            if chk.isChecked() != self.blades_auto:
                chk.blockSignals(True)
                chk.setChecked(self.blades_auto)
                chk.blockSignals(False)
            # 2.18.0 (Marcos, 10/12): com o Automático marcado a escolha manual fica desativada e o campo mostra o anel
            # detectado; o rótulo diz se o OPT101 confirma esse número
            cmb.setEnabled(not self.blades_auto)
            btn.setEnabled(not self.blades_auto)
            seen = getattr(self, '_blade_seen', None)
            state.setText('' if not self.blades_auto else
                          tr('✓ detectado') if seen == self.chopper_blades else tr('sem leitura'))

    # ------------------------------------------------------------ Troca de rotação em duas fases (2.13.0)
    # Disco sem as pás da ventoinha (07/12): muita inércia e nenhum freio. Com o R<rpm> direto o PID do firmware 2.7.1
    # integra o erro durante a desaceleração e, ao chegar, o duty está baixo demais: descidas passavam 12-14 % abaixo
    # do alvo e levavam 8-15 s. Agora a interface faz a troca em duas fases, sem mudar o firmware:
    #   descida: duty 0 até a rotação prevista (0,3 s à frente) chegar ao alvo; subida: duty da tabela rpm→duty em
    #   malha aberta até 98 % do alvo; então "V<duty da tabela>" + "R<rpm>" (o firmware começa o integrador no duty
    #   atual, então a malha fecha já no duty certo). Na placa: 1,5-6 s até ±0,5 %, pico < 2 %.
    # A tabela começa com a medida de 07/12 (anel de 16, sem pás) e é corrigida pelo duty de regime da malha fechada.
    FAN_FF_DEFAULT = ((940, 12.0), (1000, 19.3), (1100, 23.8), (1200, 26.6), (1500, 32.2), (2000, 40.3), (2700, 50.5),
                      (3000, 54.8), (4000, 68.4), (5000, 82.0), (5800, 93.0), (6050, 100.0))
    FAN_DIRECT_REL = 0.05         # passo até 5 % do alvo: malha fechada direto (com o duty da tabela)
    FAN_LEAD_S = 0.3              # descida: antecipa a entrega da malha pela inclinação medida
    FAN_UP_REL = 0.98             # subida: entrega a malha a 98 % do alvo
    FAN_TRANS_MAX_S = 20.0        # entrega a malha de qualquer jeito depois disso
    FAN_STALL_S = 1.5             # ou se a rotação parar de andar (< 0,5 % do alvo por s) por 1,5 s

    def init_fan_transition(self):
        self._fan_trans = None
        self._fan_learn = []
        self._fan_ff = [tuple(p) for p in self.FAN_FF_DEFAULT]
        v = QtCore.QSettings('LCTM', 'SOI Controller').value('fan_ff_table')
        try:
            pts = sorted((float(a), float(b)) for a, b in (p.split(':') for p in str(v).split(';') if p))
            if len(pts) >= 2:
                self._fan_ff = pts
        except (ValueError, TypeError):
            pass
        self._fan_trans_timer = QtCore.QTimer(self)
        self._fan_trans_timer.timeout.connect(self._fan_trans_tick)
        self._fan_trans_timer.start(100)

    def fan_ff_duty(self, rpm):
        pts = self._fan_ff
        return float(np.clip(np.interp(rpm, [p[0] for p in pts], [p[1] for p in pts]), 0.0, 100.0))

    def fan_goto(self, rpm):
        '''Leva a ventoinha a rpm (modo Chopper): duas fases para passos grandes, malha fechada direto nos pequenos.'''
        rpm = int(round(rpm))
        if rpm > 0 and self._fan_trans is None and self.fan_mode == 2 and int(round(self.fan_value)) == rpm:
            return                                     # mesmo alvo em malha fechada (ex.: troca de anel): nada a fazer
        self._fan_trans = None
        self._fan_learn = []
        st = self.fan_state()
        cur = float(st[0]) if st is not None else 0.0
        if rpm <= 0 or cur <= 0 or abs(rpm - cur) <= self.FAN_DIRECT_REL * rpm:
            self._fan_close_loop(rpm)
            return
        up = rpm > cur
        self.set_fan(1, round(self.fan_ff_duty(rpm), 1) if up else 0.0)
        self._fan_trans = {'target': rpm, 'up': up, 't0': time.monotonic(), 'hist': [], 'moved': time.monotonic()}

    def _fan_close_loop(self, rpm):
        if rpm > 0:
            self.set_fan(1, round(self.fan_ff_duty(rpm), 1))     # o firmware começa o integrador neste duty
        self.set_fan(2, rpm)

    def _fan_sample(self):
        '''(instante, rpm) da última medida do tacômetro, ou None.'''
        st = self.fan_state()
        if st is None:
            return None
        fs = getattr(self.link, 'fan_status', None) if self.link.connected else None
        return (fs[4] if fs is not None else time.monotonic()), float(st[0]), float(st[1]), int(st[3])

    def _fan_trans_tick(self):
        if not hasattr(self, '_fan_trans'):
            return
        tr_ = self._fan_trans
        if tr_ is not None and (not self.chopper_mode or self.fan_cal is not None or self.fan_mode != 1):
            self._fan_trans = tr_ = None                         # saiu do Chopper, calibração ou outro comando
        s = self._fan_sample()
        self._fan_guard(s)
        if s is None:
            return
        if tr_ is None:
            self._fan_learn_tick(s)
            return
        h = tr_['hist']
        if not h or s[0] != h[-1][0]:
            h.append(s[:2])
            del h[:-6]
        now = time.monotonic()
        target, rpm = tr_['target'], s[1]
        slope = (h[-1][1] - h[-2][1]) / max(h[-1][0] - h[-2][0], 1e-3) if len(h) >= 2 else 0.0
        prog = rpm if tr_['up'] else -rpm                       # progresso em direção ao alvo (ruído não conta)
        if 'best' not in tr_ or prog > tr_['best'] + 0.005 * target:
            tr_['best'], tr_['moved'] = prog, now
        if tr_['up']:
            done = rpm >= self.FAN_UP_REL * target
        else:
            done = rpm + slope * self.FAN_LEAD_S <= target * 1.01
        if done or now - tr_['moved'] > self.FAN_STALL_S or now - tr_['t0'] > self.FAN_TRANS_MAX_S:
            self._fan_trans = None
            self._fan_close_loop(target)

    def _fan_learn_tick(self, s):
        '''Malha fechada em regime (3 s com rpm a ±0,3 % do alvo): corrige a tabela rpm→duty com o duty medido.'''
        if not (self.chopper_mode and self.fan_mode == 2 and s[3] and self.link.connected) or self.fan_value <= 0:
            self._fan_learn = []
            return
        L = self._fan_learn
        if not L or s[0] != L[-1][0]:
            L.append(s[:3])
        while L and L[-1][0] - L[0][0] > 3.0:
            L.pop(0)
        target = self.fan_value
        if len(L) < 10 or L[-1][0] - L[0][0] < 2.9 or any(abs(x[1] - target) > 0.003 * target for x in L):
            return
        duty = float(np.mean([x[2] for x in L]))
        self._fan_learn = []
        pts = [p for p in self._fan_ff if abs(p[0] - target) > 0.04 * target]
        old = self.fan_ff_duty(target)
        if abs(duty - old) < 0.3:
            return
        pts.append((float(target), round(duty, 1)))
        self._fan_ff = sorted(pts)
        QtCore.QSettings('LCTM', 'SOI Controller').setValue(
            'fan_ff_table', ';'.join(f'{a:.0f}:{b:.1f}' for a, b in self._fan_ff))

    # ------------------------------------------------------------ Proteção do disco (2.13.0)
    # Marcos, 07/12: o disco é de PVC; parado na frente do laser ligado ele pode queimar. No modo Chopper, sem rotação
    # no tacômetro (abaixo de 300 rpm por 1 s, ou sem pacote da ventoinha por 4 s) o PWM do laser vai a 0.
    FAN_GUARD_RPM = 300.0
    FAN_GUARD_S = 1.0
    FAN_GUARD_NOSTATUS_S = 4.0
    fan_guard_tripped = False

    def _fan_guard(self, s):
        if not self.chopper_mode or self.laser_power <= 0 or (not self.link.connected and not self.simulating):
            self._guard_t0 = None
            return
        now = time.monotonic()
        stopped = s is None or s[1] < self.FAN_GUARD_RPM
        if not stopped:
            self._guard_t0 = None
            self.fan_guard_tripped = False
            return
        if getattr(self, '_guard_t0', None) is None:
            self._guard_t0 = now
            return
        if now - self._guard_t0 < (self.FAN_GUARD_NOSTATUS_S if s is None else self.FAN_GUARD_S):
            return
        self._guard_t0 = None
        self.fan_guard_tripped = True
        self.sp_power.setValue(0.0)
        self.on_power(0.0)
        msg = tr('Ventoinha parada (sem rotação no tacômetro): PWM do laser em 0 para não queimar o disco. '
                 'Confira a ventoinha e religue o laser.')
        if self.dual_active:
            self.dual_rep = None
            self._end_dual_sweep()
            msg += ' ' + tr('Varredura interrompida.')
        self.flash(msg, 20.0)
        print(msg, flush=True)
        self._update_chop_tach_label()
