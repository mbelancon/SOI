#!/usr/bin/env python
# -*- coding: utf-8 -*-
'''Bateria de testes da ventoinha do chopper (firmware 2.7.0 ou mais novo; o PID ajustado é o da 2.7.1): estabilidade do rpm (tacômetro) e da
frequência medida no OPT101, em malha aberta (V<%>) e em malha fechada (R<rpm>, PI do firmware), mais degraus.

SEM janela: FECHE a interface antes (a porta serial é usada por um programa só). Monte o setup (ver --ajuda ao fim):
ventoinha ligada (PA2 PWM, PA1 tacômetro, 12 V, GND comum), pás cortando o feixe do laser que chega ao OPT101.
O laser fica a 100 % durante toda a bateria (modo Chopper: B0, P100, farol F1) e é desligado no fim. Ctrl+C aborta
e deixa laser e ventoinha parados.

Uso:   python bateria_ventoinha.py                       (bateria completa, ~29 min)
       python bateria_ventoinha.py --rapido              (~12 min, para conferir o setup)
       python bateria_ventoinha.py --simulado --rapido   (sem placa: confere o script)

Saída em Medidas\\Bateria_ventoinha_AAAAMMDD_HHMMSS\\: bruto.csv (1 linha por segundo), tacometro.csv (4 Hz),
resumo.csv/resumo.txt (estatísticas por patamar e degrau), bateria.png (visão geral) e parametros.txt.
'''
import argparse
import csv
import os
import sys
import threading
import time
from datetime import datetime

os.environ.setdefault('SOI_SERIAL_THREAD', '1')       # leitura da serial em thread (sem multiprocessing no Windows)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from soi_const import RAW_FS, AUDIO_FS_REAL  # noqa: E402  (taxa do ADC no firmware: 200 kS/s)

BEACON_HZ = 1.0
SAMPLE_DT = 0.25          # s: leitura do tacômetro
FREQ_HOP = 1.0            # s: uma estimativa de frequência por segundo
FREQ_WIN = 2.0            # s: janela de cada estimativa (resolução ~0,5 Hz, interpolada)


# ------------------------------------------------------------------ Dispositivos
class RealDevice:
    def __init__(self, port=None):
        import soi_serial
        if port:
            os.environ['TL_ARDUINO_PORT'] = port
        self.link = soi_serial.SerialLink(lambda: (BEACON_HZ, 0.0))
        self.link.start()
        t0 = time.time()
        while not self.link.connected and time.time() - t0 < 15:
            time.sleep(0.1)
        if not self.link.connected:
            raise SystemExit('STM32 não encontrado (feche a interface; use --porta COMx se preciso).')
        print(f'Conectado em {self.link.port}.')

    def write(self, text):
        self.link.write(text)

    def heartbeat(self):
        self.link.heartbeat()

    def fan_state(self):
        return self.link.fan_state()

    def take_optical(self):
        data, _first = self.link.take_optical()
        return np.frombuffer(data, dtype='<u2') & 0x0FFF if data else np.zeros(0, dtype=np.uint16)

    def take_audio(self):
        chunks, _dropped = self.link.take_audio()
        parts = [np.asarray(smp, dtype=np.float64) for _seq, smp in chunks if smp is not None]
        return np.concatenate(parts) if parts else np.zeros(0)

    def close(self):
        self.write('P0\n')
        self.write('V0\n')
        time.sleep(0.3)
        self.link.stop()


class SimDevice:
    '''Ventoinha e OPT101 simulados (modelo do firmware: PI de 250 ms), só para conferir o script.'''
    BLADES = 7

    def __init__(self, seed=1):
        self.rng = np.random.default_rng(seed)
        self.t = time.monotonic()
        self.rpm = 0.0
        self.duty = 0.0
        self.mode = 0
        self.target = 0.0
        self.integral = 0.0
        self.prev_rpm = 0.0
        self.last_pi = self.t
        self.phase = 0.0
        self.last_opt = self.t
        self.wander = 0.0
        self.opt_k = 0
        self.report = False
        self.last_aud = self.t
        self.laser = 0.0
        self.aud_phase = 0.0

    def _plant(self, dt):
        d = self.duty
        tgt = 0.0 if d < 15 else 30.0 * d
        self.wander += (-self.wander * dt / 20.0) + 0.002 * np.sqrt(dt) * self.rng.standard_normal()
        self.rpm += (tgt * (1 + self.wander) - self.rpm) * min(1.0, dt / 1.5)

    def _step(self):
        now = time.monotonic()
        dt = now - self.t
        self.t = now
        self._plant(dt)
        if self.mode == 1 and now - self.last_pi >= 0.25:
            self.last_pi = now
            e = self.target - self.rpm
            nxt = self.integral + 0.010 * e              # PID do firmware 2.7.1 (KI 0,010; KP 0,040; KD 0,020)
            out = nxt + 0.040 * e - 0.020 * (self.rpm - self.prev_rpm)
            self.prev_rpm = self.rpm
            if out > 100:
                out = 100
                if e < 0:
                    self.integral = nxt
            elif out < 5:
                out = 5
                if e > 0:
                    self.integral = nxt
            else:
                self.integral = nxt
            self.duty = out if self.target > 0 else 0.0

    def write(self, text):
        t = text.strip()
        try:
            v = float(t[1:])
        except ValueError:
            return
        if t[0] == 'P':
            self.laser = v
        elif t[0] == 'V':
            self.mode, self.duty, self.report = 0, v, True
        elif t[0] == 'R':
            if self.mode == 0:
                self.integral = self.duty
            self.mode, self.target, self.report = 1, v, True
            if v == 0:
                self.integral, self.duty = 0.0, 0.0

    def heartbeat(self):
        pass

    def fan_state(self):
        self._step()
        if not self.report:
            return None
        rpm = self.rpm * (1 + 0.003 * self.rng.standard_normal()) if self.rpm > 1 else 0.0
        return (int(round(rpm)), self.duty, int(self.target), self.mode)

    def take_optical(self):
        self._step()
        now = time.monotonic()
        n = int((now - self.last_opt) * RAW_FS)
        if n <= 0:
            return np.zeros(0, dtype=np.uint16)
        self.last_opt += n / RAW_FS
        f = self.rpm * self.BLADES / 60.0
        k = np.arange(1, n + 1)
        ph = self.phase + 2 * np.pi * f * k / RAW_FS
        self.phase = float(ph[-1] % (2 * np.pi))
        light = np.clip(0.5 + 0.9 * np.cos(ph + 0.04 * np.sin(ph / self.BLADES)), 0, 1) if f > 1 else np.full(n, 0.5)
        light = light if self.laser > 0 else np.full(n, 0.5)
        pwm25 = 2.0 * np.sin(2 * np.pi * 25000.0 * (self.opt_k + k) / RAW_FS) if self.duty > 0 else 0.0
        self.opt_k += n
        adc = 1500 + 1200 * light + pwm25 + (6 + 0.02 * self.rpm / 100) * self.rng.standard_normal(n)
        return np.clip(adc, 0, 4095).astype(np.uint16)

    def take_audio(self):
        self._step()
        now = time.monotonic()
        n = int((now - self.last_aud) * AUDIO_FS_REAL)
        if n <= 0:
            return np.zeros(0)
        self.last_aud += n / AUDIO_FS_REAL
        k = np.arange(1, n + 1)
        fbp = self.rpm * self.BLADES / 60.0
        ph = self.aud_phase + 2 * np.pi * fbp * k / AUDIO_FS_REAL
        self.aud_phase = float(ph[-1] % (2 * np.pi))
        return 2000.0 * self.rng.standard_normal(n) + 3000.0 * (self.rpm / 1000.0) * np.sin(ph)

    def close(self):
        pass


# ------------------------------------------------------------------ Frequência pelo OPT101
class FreqMeter:
    '''Acumula amostras do ADC e, a cada FREQ_HOP s, estima a frequência dominante da janela dos últimos FREQ_WIN s
    (FFT com janela de Hann e interpolação parabólica do pico; busca em torno de f_esperada ± 25 % ou, sem ela,
    de 5 a 1500 Hz).'''
    def __init__(self):
        self.buf = np.zeros(0, dtype=np.float32)
        self.n_total = 0
        self.next_at = int(FREQ_WIN * RAW_FS)

    def push(self, adc):
        if adc.size:
            self.buf = np.concatenate([self.buf, adc.astype(np.float32)])
            self.n_total += adc.size
            keep = int((FREQ_WIN + 1.0) * RAW_FS)
            if self.buf.size > keep:
                self.buf = self.buf[-keep:]

    def ready(self):
        return self.n_total >= self.next_at

    def estimate(self, f_expected=None):
        '''(f Hz, amplitude pico-a-pico do ADC, SNR do pico em dB) ou (nan, ...) se não houver tom.'''
        self.next_at += int(FREQ_HOP * RAW_FS)
        n = int(FREQ_WIN * RAW_FS)
        x = self.buf[-n:].astype(np.float64)
        if x.size < n:
            return float('nan'), float('nan'), float('nan')
        x -= x.mean()
        ptp = float(np.percentile(x, 99) - np.percentile(x, 1))
        w = np.hanning(n)
        nfft = 1 << 20
        sp = np.abs(np.fft.rfft(x * w, nfft))
        fr = np.fft.rfftfreq(nfft, 1.0 / RAW_FS)
        if f_expected and f_expected > 3:
            lo, hi = 0.75 * f_expected, 1.25 * f_expected
        else:
            lo, hi = 5.0, 1500.0
        m = (fr >= lo) & (fr <= hi)
        if not m.any():
            return float('nan'), ptp, float('nan')
        idx = np.where(m)[0]
        k = idx[int(np.argmax(sp[idx]))]
        if 1 <= k < sp.size - 1:
            a, b, c = np.log(sp[k - 1] + 1e-12), np.log(sp[k] + 1e-12), np.log(sp[k + 1] + 1e-12)
            den = a - 2 * b + c
            d = 0.5 * (a - c) / den if den != 0 else 0.0
        else:
            d = 0.0
        f = float(fr[k] + d * (fr[1] - fr[0]))
        floor = float(np.median(sp[idx]))
        snr = 20 * np.log10(sp[k] / max(floor, 1e-12))
        return f, ptp, float(snr)


# ------------------------------------------------------------------ Estatísticas
def allan(y, taus_s, dt):
    '''Desvio de Allan sobreposto (relativo à média) de y amostrado a cada dt.'''
    y = np.asarray(y, dtype=float)
    y = y[np.isfinite(y)]
    out = {}
    if y.size < 4 or y.mean() <= 0:
        return {t: float('nan') for t in taus_s}
    for tau in taus_s:
        m = max(1, int(round(tau / dt)))
        if y.size < 2 * m + 1:
            out[tau] = float('nan')
            continue
        c = np.cumsum(np.insert(y, 0, 0.0))
        avg = (c[m:] - c[:-m]) / m
        d = avg[m:] - avg[:-m]
        out[tau] = float(np.sqrt(0.5 * np.mean(d ** 2)) / y.mean())
    return out


def slope_pct_min(t, y):
    t, y = np.asarray(t, float), np.asarray(y, float)
    ok = np.isfinite(y)
    if ok.sum() < 3 or np.nanmean(y) <= 0:
        return float('nan')
    p = np.polyfit(t[ok] - t[ok][0], y[ok], 1)
    return float(p[0] * 60.0 / np.nanmean(y[ok]) * 100.0)


def settle_time(t, y, t_step, final, tol):
    '''Tempo (s) desde t_step até y ficar dentro de ±tol (relativo a final) até o fim; nan se nunca.'''
    t, y = np.asarray(t, float), np.asarray(y, float)
    m = (t >= t_step) & np.isfinite(y)
    t, y = t[m], y[m]
    if t.size == 0 or final <= 0:
        return float('nan')
    out = np.abs(y / final - 1.0) > tol
    if not out.any():
        return 0.0
    last = np.where(out)[0][-1]
    return float('nan') if last == t.size - 1 else float(t[last + 1] - t_step)


# ------------------------------------------------------------------ Bateria
class Battery:
    def __init__(self, dev, args, outdir):
        self.dev, self.args, self.outdir = dev, args, outdir
        self.fm = FreqMeter()
        self.t0 = time.monotonic()
        self.tach = []           # (t, rpm, duty, alvo, modo, fase)
        self.freq = []           # (t, f_opt, ptp, snr, f_tach, rpm, fase)
        self.phase = 'prep'
        self.last_rpm = None
        self.last_duty = None
        self.summary = []        # dicts
        self.segments = []       # (fase, t_ini, t_fim)
        self._hb = 0.0
        self.cap = None          # {'adc': [...], 'aud': [...]} durante o bloco de ruído

    def now(self):
        return time.monotonic() - self.t0

    def cmd(self, text):
        self.dev.write(text if text.endswith('\n') else text + '\n')

    def run(self, seconds, phase, label=None):
        '''Registra durante `seconds` (tacômetro a 4 Hz, frequência do OPT101 a 1 Hz, heartbeat do laser a 1 Hz).'''
        self.phase = phase
        t_ini = self.now()
        end = time.monotonic() + seconds
        next_s = time.monotonic()
        while time.monotonic() < end:
            adc = self.dev.take_optical()
            aud = self.dev.take_audio()
            self.fm.push(adc)
            if self.cap is not None:
                self.cap['adc'].append(adc)
                self.cap['aud'].append(aud)
            t = self.now()
            if time.monotonic() >= next_s:
                next_s += SAMPLE_DT
                st = self.dev.fan_state()
                if st is not None:
                    self.last_rpm, self.last_duty = st[0], st[1]
                    self.tach.append((t, st[0], st[1], st[2], st[3], phase))
            if t - self._hb >= 1.0:
                self._hb = t
                self.dev.heartbeat()
            if self.fm.ready():
                f_exp = (self.last_rpm * self.args.pas / 60.0) if self.last_rpm else None
                f, ptp, snr = self.fm.estimate(f_exp)
                f_t = (self.last_rpm * self.args.pas / 60.0) if self.last_rpm is not None else float('nan')
                self.freq.append((t, f, ptp, snr, f_t, self.last_rpm if self.last_rpm is not None else float('nan'), phase))
            time.sleep(0.02)
        self.segments.append((phase, t_ini, self.now()))
        return t_ini, self.now()

    # -- cortes
    def _tach(self, t0, t1, phase=None):
        a = np.array([r[:5] for r in self.tach if t0 <= r[0] <= t1 and (phase is None or r[5] == phase)], dtype=float)
        return a.reshape(-1, 5)

    def _freq(self, t0, t1):
        a = np.array([r[:6] for r in self.freq if t0 <= r[0] <= t1], dtype=float)
        return a.reshape(-1, 6)

    def summarize(self, name, mode, target, t0, t1):
        tc, fc = self._tach(t0, t1), self._freq(t0, t1)
        row = {'teste': name, 'modo': mode, 'alvo_rpm': target, 'duracao_s': round(t1 - t0, 1)}
        if tc.shape[0] >= 4:
            rpm = tc[:, 1]
            row.update(rpm_medio=rpm.mean(), rpm_dp=rpm.std(), rpm_dp_rel_pct=100 * rpm.std() / max(rpm.mean(), 1e-9),
                       rpm_min=rpm.min(), rpm_max=rpm.max(), duty_medio=tc[:, 2].mean(),
                       deriva_rpm_pct_min=slope_pct_min(tc[:, 0], rpm))
            if target:
                row.update(erro_rpm_medio=rpm.mean() - target, erro_rpm_rms=float(np.sqrt(np.mean((rpm - target) ** 2))))
            al = allan(rpm, (1, 2, 5, 10, 30), SAMPLE_DT)
            for k, v in al.items():
                row[f'rpm_allan_{k}s_pct'] = 100 * v
        if fc.shape[0] >= 4:
            f = fc[:, 1]
            row.update(f_opt_medio_Hz=np.nanmean(f), f_opt_dp_Hz=np.nanstd(f),
                       f_opt_dp_rel_pct=100 * np.nanstd(f) / max(np.nanmean(f), 1e-9),
                       f_opt_deriva_pct_min=slope_pct_min(fc[:, 0], f),
                       f_tach_medio_Hz=np.nanmean(fc[:, 4]),
                       razao_f_opt_f_tach=np.nanmean(f) / max(np.nanmean(fc[:, 4]), 1e-9),
                       amp_pp_adc=np.nanmean(fc[:, 2]), snr_pico_dB=np.nanmean(fc[:, 3]))
            al = allan(f, (1, 2, 5, 10, 30), FREQ_HOP)
            for k, v in al.items():
                row[f'f_opt_allan_{k}s_pct'] = 100 * v
        self.summary.append(row)
        print('  ' + ', '.join(f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in row.items()
                               if k in ('teste', 'alvo_rpm', 'rpm_medio', 'rpm_dp_rel_pct', 'f_opt_medio_Hz',
                                        'f_opt_dp_rel_pct', 'razao_f_opt_f_tach')), flush=True)
        return row

    def step_summary(self, name, mode, t_step, t_end, final_rpm):
        tc, fc = self._tach(t_step, t_end), self._freq(t_step, t_end)
        row = {'teste': name, 'modo': mode, 'alvo_rpm': final_rpm}
        if tc.shape[0] >= 8:
            tail = tc[tc[:, 0] >= t_end - 8.0][:, 1]
            fin = float(tail.mean()) if tail.size else final_rpm
            row['rpm_final_medio'] = fin
            row['acomodacao_2pct_s'] = settle_time(tc[:, 0], tc[:, 1], t_step, fin, 0.02)
            row['acomodacao_1pct_s'] = settle_time(tc[:, 0], tc[:, 1], t_step, fin, 0.01)
            ini = tc[0, 1]
            if fin != ini:
                over = (tc[:, 1].max() - fin) if fin > ini else (fin - tc[:, 1].min())
                row['ultrapassagem_pct_do_degrau'] = 100 * over / abs(fin - ini)
        if fc.shape[0] >= 4:
            tail = fc[fc[:, 0] >= t_end - 8.0][:, 1]
            ffin = float(np.nanmean(tail)) if tail.size else float('nan')
            row['f_opt_final_Hz'] = ffin
            row['f_opt_acomodacao_2pct_s'] = settle_time(fc[:, 0], fc[:, 1], t_step, ffin, 0.02)
        self.summary.append(row)
        print('  ' + ', '.join(f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in row.items()), flush=True)

    # -- roteiro
    def prepare(self):
        a = self.args
        print('Preparação: laser a 100 % (modo Chopper), ventoinha parada…', flush=True)
        self.cmd('B0')
        self.cmd('P100')
        self.cmd(f'F{BEACON_HZ:g}')
        self.cmd('V0')
        self.run(3.0, 'prep')
        if self.dev.fan_state() is None:
            raise SystemExit('A ventoinha não informa a rotação: firmware 2.7.0 gravado? Tacômetro em PA1?')

    def probe(self):
        a = self.args
        print('Sonda: rotação por duty (define as velocidades do teste)…', flush=True)
        self.cmd('V100')
        t0, t1 = self.run(a.sonda_max, 'sonda_100')
        tc = self._tach(t1 - 0.5 * a.sonda_max, t1)
        rpm_max = float(tc[:, 1].mean()) if tc.shape[0] else 0.0
        if rpm_max <= 0:
            raise SystemExit('Sem rotação a 100 %: ventoinha ligada e tacômetro conectado?')
        table = {100.0: rpm_max}
        for d in sorted((x for x in a.duties if x < 100.0), reverse=True):
            self.cmd(f'V{d:g}')
            t0, t1 = self.run(a.sonda, f'sonda_{d:g}')
            tc = self._tach(t0 + 0.5 * a.sonda, t1)
            rel = tc[:, 1].std() / max(tc[:, 1].mean(), 1e-9) if tc.shape[0] else 1.0
            table[d] = float(tc[:, 1].mean()) if tc.shape[0] else 0.0
            print(f'  duty {d:g} %: {table[d]:.0f} rpm (desvio {100 * rel:.1f} %)', flush=True)
        self.table = table
        stable = sorted(d for d in a.duties if table.get(d, 0) > 0)
        if len(stable) < 2:
            raise SystemExit('Menos de 2 duties com rotação: ajuste --duties ou confira a ventoinha.')
        return stable

    def run_all(self):
        a = self.args
        self.prepare()
        duties = self.probe()
        speeds = {}
        print('Bloco A: malha aberta (V), um patamar por duty…', flush=True)
        for d in duties:
            self.cmd(f'V{d:g}')
            self.run(a.acomoda, f'A_{d:g}_acomoda')
            t0, t1 = self.run(a.patamar, f'A_{d:g}')
            row = self.summarize(f'A_duty_{d:g}', 'aberta', 0, t0, t1)
            speeds[d] = row.get('rpm_medio', self.table.get(d, 0))
        print('Bloco B: malha fechada (R, PI do firmware), nas mesmas velocidades…', flush=True)
        for d in duties:
            tgt = round(speeds[d])
            self.cmd(f'R{tgt}')
            t_cmd = self.now()
            self.run(a.acomoda, f'B_{tgt}_acomoda')
            t0, t1 = self.run(a.patamar, f'B_{tgt}')
            self.summarize(f'B_rpm_{tgt}', 'PI', tgt, t0, t1)
        lo, hi = round(speeds[duties[0]]), round(speeds[duties[-1]])
        print(f'Bloco C: degraus em malha fechada ({lo} ↔ {hi} rpm)…', flush=True)
        seq = [lo, hi, lo, hi, lo, hi]
        for i, tgt in enumerate(seq):
            self.cmd(f'R{tgt}')
            t_step = self.now()
            t0, t1 = self.run(a.degrau, f'C_{i + 1}_{tgt}')
            self.step_summary(f'C_degrau_{i + 1}_para_{tgt}', 'PI', t_step, t1, tgt)
        print('Bloco D: degraus em malha aberta (duty %g ↔ %g %%)…' % (duties[0], duties[-1]), flush=True)
        for i, d in enumerate([duties[-1], duties[0], duties[-1], duties[0]]):
            self.cmd(f'V{d:g}')
            t_step = self.now()
            t0, t1 = self.run(a.degrau, f'D_{i + 1}_{d:g}')
            self.step_summary(f'D_degrau_{i + 1}_duty_{d:g}', 'aberta', t_step, t1, speeds[d])
        if not a.sem_ruido:
            self.noise_block(duties)

    # -- ruído (Bloco E)
    def noise_metrics(self, name, adc, aud, rpm):
        import soi_ruido
        row = {'teste': name, 'modo': 'ruido', 'rpm_medio': rpm}
        x = np.concatenate(adc).astype(np.float64) if adc else np.zeros(0)
        a = np.concatenate(aud) if aud else np.zeros(0)
        from scipy.signal import welch
        if x.size > 4 * 65536:
            f, p = welch(x - x.mean(), fs=RAW_FS, window='hann', nperseg=65536, noverlap=32768, scaling='density')
            df = f[1] - f[0]
            band = (f >= 20) & (f <= 1000)
            row['opt_rms_20_1000Hz_adc'] = float(np.sqrt(np.sum(p[band]) * df))
            line = (f >= 24500) & (f <= 25500)
            ref = (f >= 20000) & (f <= 30000) & ~((f >= 24000) & (f <= 26000))
            if line.any() and ref.any():
                row['opt_linha_25kHz_dB'] = float(10 * np.log10(p[line].max() + 1e-30))
                row['opt_linha_25kHz_acima_fundo_dB'] = float(10 * np.log10(p[line].max() / max(np.median(p[ref]), 1e-30)))
            row['opt_rms_total_adc'] = float(x.std())
        if a.size > 8 * int(AUDIO_FS_REAL):
            f, pdb = soi_ruido.psd_db(a, AUDIO_FS_REAL)
            bg = soi_ruido.background_db(f, pdb)
            df = f[1] - f[0]
            lin = 10 ** (pdb / 10)
            band = (f >= 20) & (f <= 2000)
            row['mic_rms_20_2000Hz'] = float(np.sqrt(np.sum(lin[band]) * df))
            if rpm and rpm > 0:
                fbp = rpm * self.args.pas / 60.0
                for lab, fx in (('pas', fbp), ('2pas', 2 * fbp), ('rotacao', rpm / 60.0)):
                    m = (f >= fx * 0.98) & (f <= fx * 1.02) & (f >= 5)
                    if m.any():
                        i = np.where(m)[0][int(np.argmax(pdb[m]))]
                        row[f'mic_tom_{lab}_Hz'] = float(f[i])
                        row[f'mic_tom_{lab}_acima_fundo_dB'] = float(pdb[i] - bg[i])
            tones = soi_ruido.find_tones(f, pdb, bg)[:6]
            row['mic_tons'] = '; '.join(f'{t[0]:.1f} Hz (+{t[1]:.0f} dB)' for t in tones)
        self.summary.append(row)
        print('  ' + ', '.join(f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in row.items()), flush=True)
        return row

    def noise_block(self, duties):
        a = self.args
        print('Bloco E: ruído do STM32/ADC/microfone com a ventoinha (laser desligado, exceto na 2ª condição)…', flush=True)
        picks = [duties[0], duties[len(duties) // 2], duties[-1]]
        picks = sorted(set(picks))
        conds = [('E_fundo', 'V0', 'P0', 0), ('E_so_laser', 'V0', 'P100', 0)]
        conds += [(f'E_ventoinha_{d:g}', f'V{d:g}', 'P0', d) for d in picks]
        rows = []
        for name, v, p, d in conds:
            self.cmd(v)
            self.cmd(p)
            self.run(a.ruido_acomoda, name + '_acomoda')
            self.cap = {'adc': [], 'aud': []}
            t0, t1 = self.run(a.ruido_dur, name)
            cap, self.cap = self.cap, None
            tc = self._tach(t0, t1)
            rpm = float(tc[:, 1].mean()) if tc.shape[0] else 0.0
            rows.append(self.noise_metrics(name, cap['adc'], cap['aud'], rpm))
        base = rows[0]
        for r in rows[1:]:
            for k in ('opt_rms_20_1000Hz_adc', 'mic_rms_20_2000Hz'):
                if k in r and k in base and base[k] > 0:
                    r[k.replace('_adc', '').replace('rms', 'rms') + '_vs_fundo_dB'] = 20 * np.log10(r[k] / base[k])
        self.cmd('P100')

    # -- saída
    def save(self):
        os.makedirs(self.outdir, exist_ok=True)
        with open(os.path.join(self.outdir, 'tacometro.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Tempo_s', 'RPM', 'Duty_pct', 'Alvo_rpm', 'Modo_fechado', 'Fase'])
            w.writerows([[f'{r[0]:.2f}', r[1], f'{r[2]:.1f}', r[3], r[4], r[5]] for r in self.tach])
        with open(os.path.join(self.outdir, 'bruto.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Tempo_s', 'Frequencia_OPT_Hz', 'Amplitude_pp_ADC', 'SNR_pico_dB', 'Frequencia_tacometro_Hz', 'RPM', 'Fase'])
            w.writerows([[f'{r[0]:.2f}', f'{r[1]:.4f}', f'{r[2]:.1f}', f'{r[3]:.1f}', f'{r[4]:.4f}', r[5], r[6]]
                         for r in self.freq])
        keys = []
        for r in self.summary:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(os.path.join(self.outdir, 'resumo.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(keys)
            for r in self.summary:
                w.writerow([f'{r[k]:.5g}' if isinstance(r.get(k), (float, np.floating)) else r.get(k, '') for k in keys])
        with open(os.path.join(self.outdir, 'resumo.txt'), 'w', encoding='utf-8') as fh:
            for r in self.summary:
                fh.write(', '.join(f'{k}={v:.4g}' if isinstance(v, (float, np.floating)) else f'{k}={v}'
                                   for k, v in r.items()) + '\n')
        with open(os.path.join(self.outdir, 'parametros.txt'), 'w', encoding='utf-8') as fh:
            fh.write(f'Inicio: {datetime.now():%Y-%m-%d %H:%M:%S}\n')
            for k, v in sorted(vars(self.args).items()):
                fh.write(f'{k} = {v}\n')
            fh.write(f'tabela_duty_rpm = {getattr(self, "table", {})}\n')
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
            t = np.array([r[0] for r in self.tach])
            ax[0].plot(t, [r[1] for r in self.tach], lw=0.8)
            ax[0].set_ylabel('rpm (tacômetro)')
            fo = np.array([r[:5] for r in self.freq], dtype=float)
            if fo.size:
                ax[1].plot(fo[:, 0], fo[:, 1], lw=0.8, label='OPT101')
                ax[1].plot(fo[:, 0], fo[:, 4], lw=0.8, label='tacômetro × pás / 60')
                ax[1].legend()
            ax[1].set_ylabel('frequência (Hz)')
            ax[1].set_xlabel('tempo (s)')
            for ph, a0, a1 in self.segments:
                if ph.startswith(('A_', 'B_', 'C_', 'D_')) and not ph.endswith('acomoda'):
                    for x in ax:
                        x.axvspan(a0, a1, color='0.92' if ph[0] in 'AC' else '0.85', lw=0)
            fig.tight_layout()
            fig.savefig(os.path.join(self.outdir, 'bateria.png'), dpi=130)
        except Exception as e:      # matplotlib é opcional
            print('Figura não gerada:', e)


def main():
    ap = argparse.ArgumentParser(description='Bateria de testes da ventoinha do chopper.', epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--porta', default=None, help='porta serial (ex.: COM5); padrão: automática')
    ap.add_argument('--simulado', action='store_true', help='ventoinha/OPT101 simulados, sem placa')
    ap.add_argument('--rapido', action='store_true', help='tempos curtos (~10 min) para conferir o setup')
    ap.add_argument('--pas', type=int, default=7, help='número de pás da ventoinha (padrão 7)')
    ap.add_argument('--duties', default='35,55,70,85', help='duties (%%) dos patamares, separados por vírgula')
    ap.add_argument('--patamar', type=float, default=None, help='duração de cada patamar medido (s; padrão 120, rápido 40)')
    ap.add_argument('--acomoda', type=float, default=None, help='acomodação antes de cada patamar (s; padrão 30, rápido 15)')
    ap.add_argument('--degrau', type=float, default=None, help='duração de cada degrau (s; padrão 45, rápido 25)')
    ap.add_argument('--sonda', type=float, default=None, help='tempo em cada duty da sonda (s; padrão 10, rápido 8)')
    ap.add_argument('--sonda-max', type=float, default=None, help='tempo a 100 %% na sonda (s; padrão 12, rápido 10)')
    ap.add_argument('--sem-ruido', action='store_true', help='pula o Bloco E (ruído do STM32/ADC/microfone com a ventoinha)')
    ap.add_argument('--ruido-dur', type=float, default=None, help='duração de cada condição do Bloco E (s; padrão 24, rápido 12)')
    ap.add_argument('--ruido-acomoda', type=float, default=None, help='acomodação antes de cada condição do Bloco E (s; padrão 10, rápido 6)')
    ap.add_argument('--saida', default=None, help='pasta de saída (padrão Medidas\\Bateria_ventoinha_<data>)')
    a = ap.parse_args()
    q = a.rapido
    a.patamar = a.patamar or (40.0 if q else 120.0)
    a.acomoda = a.acomoda or (15.0 if q else 30.0)
    a.degrau = a.degrau or (25.0 if q else 45.0)
    a.ruido_dur = a.ruido_dur or (12.0 if q else 24.0)
    a.ruido_acomoda = a.ruido_acomoda or (6.0 if q else 10.0)
    a.sonda = a.sonda or (8.0 if q else 10.0)
    a.sonda_max = a.sonda_max or (10.0 if q else 12.0)
    a.duties = [float(x) for x in a.duties.split(',') if x.strip()]
    n = len(a.duties)
    est = (3 + a.sonda_max + n * a.sonda + 2 * n * (a.acomoda + a.patamar) + 6 * a.degrau + 4 * a.degrau + (0 if a.sem_ruido else 5 * (a.ruido_dur + a.ruido_acomoda))) / 60.0
    outdir = a.saida or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Medidas',
                                     f'Bateria_ventoinha_{datetime.now():%Y%m%d_%H%M%S}')
    print(f'Bateria da ventoinha: duração estimada {est:.0f} min. Saída: {outdir}')
    print('⚠ O laser fica a 100 % durante a bateria (e a ventoinha gira). Ctrl+C aborta e desliga tudo.')
    dev = SimDevice() if a.simulado else RealDevice(a.porta)
    bat = Battery(dev, a, outdir)
    try:
        bat.run_all()
    except KeyboardInterrupt:
        print('\nInterrompido: salvando o que foi medido.')
    finally:
        try:
            dev.write('P0\n')
            dev.write('V0\n')
        except Exception:
            pass
        bat.save()
        dev.close()
    print(f'Pronto. Resultados em {outdir}')


if __name__ == '__main__':
    main()
