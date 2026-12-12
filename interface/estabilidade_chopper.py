#!/usr/bin/env python
# -*- coding: utf-8 -*-
'''Estabilidade do chopper mecânico (ventoinha) para artigo: frequência configurada no aplicativo × tacômetro × OPT101.
Firmware 2.7.1 ou mais novo (PID ajustado). SEM janela: FECHE a interface antes (a porta serial é de um programa só).

Setup: ventoinha ligada (PA2 PWM, PA1 tacômetro, 12 V, GND comum), pás cortando o feixe do laser que chega ao OPT101.
O laser fica a 100 % (modo Chopper: B0, P100, farol F1) e é desligado no fim. Ctrl+C aborta, salva o que foi medido e
deixa laser e ventoinha parados. O que foi medido é salvo ao fim de cada bloco.

Blocos (--blocos 1,2,3,4,5,6; duração total ~2 h 20 min):
 1  Regime permanente: 7 frequências em malha fechada (R) e 3 em malha aberta (V) × 3 min.
 2  Degraus de frequência: 3 pares (100↔150, 150↔300, 90↔320 Hz), 5 repetições em cada sentido, 30 s por patamar.
 3  Varredura simulada: 20 pontos de 90 a 320 Hz, 30 s cada, subida e descida.
 4  Longo prazo: 200 Hz fixos por 60 min.
 5  Partida a frio: 3 ciclos de parar e ligar.
 6  Ruído (Bloco E da bateria_ventoinha) com o isolamento atual.
 7  (fora da bateria padrão: --blocos 7) Fundo acústico da ventoinha com o laser DESLIGADO em cada frequência da grade
    (--grade f1,f2,... ou 20 pontos de 90 a 320 Hz): amplitude do tom das pás no microfone, na unidade do R do microfone.

Frequência instantânea do OPT101: FFT de janela de 0,5 s (Hann, interpolação parabólica) a cada 0,1 s; o instante é o
centro da janela. O tacômetro chega a 4 Hz (resolução temporal de 0,25 s).

Uso:   python estabilidade_chopper.py
       python estabilidade_chopper.py --simulado --escala 0.03     (sem placa: confere o script em poucos minutos)
       python estabilidade_chopper.py --so-graficos <pasta>        (refaz as figuras de uma medida)

Saída em Medidas\\Estabilidade_chopper_AAAAMMDD_HHMMSS\\: serie_opt.csv (0,1 s), tacometro.csv (4 Hz), eventos.csv
(comandos), regime.csv, degraus.csv, varredura.csv, longo.csv, partida.csv, resumo.csv (ruído), parametros.txt e as figuras.
'''
import argparse
import csv
import os
import sys
import time
from datetime import datetime

os.environ.setdefault('SOI_SERIAL_THREAD', '1')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from soi_const import RAW_FS, AUDIO_FS_REAL  # noqa: E402
from bateria_ventoinha import (Battery, RealDevice, SimDevice, allan, settle_time, slope_pct_min,  # noqa: E402
                               SAMPLE_DT)

WIN_S = 0.5               # janela da frequência instantânea do OPT101
HOP_S = 0.1
ALLAN_TAUS = (0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0)
TOLS = (0.05, 0.02, 0.01)


class FastMeter:
    '''Frequência do OPT101 a cada HOP_S, pela FFT dos últimos WIN_S s.'''
    def __init__(self):
        self.buf = np.zeros(0, dtype=np.float32)
        self.n_total = 0
        self.next_at = int(WIN_S * RAW_FS)

    def push(self, adc):
        if adc.size:
            self.buf = np.concatenate([self.buf, adc.astype(np.float32)])
            self.n_total += adc.size
            keep = int((WIN_S + 0.5) * RAW_FS)
            if self.buf.size > keep:
                self.buf = self.buf[-keep:]

    def ready(self):
        return self.n_total >= self.next_at

    def estimate(self, f_expected=None):
        '''(f Hz, SNR do pico dB) ou (nan, nan).'''
        self.next_at += int(HOP_S * RAW_FS)
        n = int(WIN_S * RAW_FS)
        if self.buf.size < n:
            return float('nan'), float('nan')
        x = self.buf[-n:].astype(np.float64)
        x -= x.mean()
        sp = np.abs(np.fft.rfft(x * np.hanning(n), 1 << 18))
        fr = np.fft.rfftfreq(1 << 18, 1.0 / RAW_FS)
        if f_expected and f_expected > 3:
            lo, hi = 0.65 * f_expected, 1.35 * f_expected
        else:
            lo, hi = 5.0, 1500.0
        idx = np.where((fr >= lo) & (fr <= hi))[0]
        if idx.size < 3:
            return float('nan'), float('nan')
        k = idx[int(np.argmax(sp[idx]))]
        d = 0.0
        if 1 <= k < sp.size - 1:
            a, b, c = np.log(sp[k - 1] + 1e-12), np.log(sp[k] + 1e-12), np.log(sp[k + 1] + 1e-12)
            den = a - 2 * b + c
            d = 0.5 * (a - c) / den if den != 0 else 0.0
        floor = float(np.median(sp[idx]))
        return float(fr[k] + d * (fr[1] - fr[0])), float(20 * np.log10(sp[k] / max(floor, 1e-12)))


def transition(t, y, t_cmd, f_from, f_to):
    '''Métricas de um degrau: tempos de acomodação (5, 2, 1 %), ultrapassagem (% do degrau) e subida 10-90 %.'''
    t, y = np.asarray(t, float), np.asarray(y, float)
    m = (t >= t_cmd) & np.isfinite(y)
    out = {}
    for tol in TOLS:
        out[f'acom_{tol * 100:g}pct_s'] = settle_time(t, y, t_cmd, f_to, tol)
    if m.sum() < 3 or f_to == f_from:
        out.update(ultrapassagem_pct=float('nan'), subida_10_90_s=float('nan'))
        return out
    tt, yy = t[m] - t_cmd, y[m]
    s = np.sign(f_to - f_from)
    out['ultrapassagem_pct'] = float(max(0.0, np.max(s * (yy - f_to)) / abs(f_to - f_from) * 100.0))
    frac = (yy - f_from) / (f_to - f_from)
    try:
        t10 = tt[np.where(frac >= 0.1)[0][0]]
        t90 = tt[np.where(frac >= 0.9)[0][0]]
        out['subida_10_90_s'] = float(t90 - t10)
    except IndexError:
        out['subida_10_90_s'] = float('nan')
    return out


class Estab(Battery):
    def __init__(self, dev, args, outdir):
        super().__init__(dev, args, outdir)
        self.fm = FastMeter()
        self.f_cfg = float('nan')
        self.events = []          # (t, comando, f_cfg, fase)
        self.regime, self.steps, self.sweep, self.longo, self.starts, self.background = [], [], [], [], [], []
        self.t_start = time.monotonic()

    # ---- comandos
    def sc(self, seconds):
        return max(1.0, seconds * self.args.escala)

    def _log(self, text):
        self.cmd(text)
        self.events.append((self.now(), text, self.f_cfg, self.phase))

    def set_freq(self, f):
        '''Como o aplicativo no modo Chopper: R<rpm> com rpm = f × 60 / pás.'''
        self.f_cfg = float(f)
        self._log(f'R{round(f * 60.0 / self.args.pas)}')

    def set_duty(self, d, f_aim):
        self.f_cfg = float(f_aim)
        self._log(f'V{d:g}')

    def stop_fan(self):
        self.f_cfg = 0.0
        self._log('R0')

    # ---- aquisição
    def run(self, seconds, phase, label=None):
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
                    self.tach.append((t, st[0], st[1], st[2], st[3], phase, self.f_cfg))
            if t - self._hb >= 1.0:
                self._hb = t
                self.dev.heartbeat()
            if self.fm.ready():
                f_exp = (self.last_rpm * self.args.pas / 60.0) if self.last_rpm else None
                f, snr = self.fm.estimate(f_exp)
                f_t = (self.last_rpm * self.args.pas / 60.0) if self.last_rpm is not None else float('nan')
                self.freq.append((t - WIN_S / 2, f, float('nan'), snr, f_t,
                                  self.last_rpm if self.last_rpm is not None else float('nan'), phase, self.f_cfg))
            time.sleep(0.01)
        self.segments.append((phase, t_ini, self.now()))
        return t_ini, self.now()

    # ---- cortes
    def f_tach(self, t0, t1):
        a = np.array([(r[0], r[1] * self.args.pas / 60.0) for r in self.tach if t0 <= r[0] <= t1], dtype=float)
        return a.reshape(-1, 2)

    def f_opt(self, t0, t1):
        a = np.array([(r[0], r[1]) for r in self.freq if t0 <= r[0] <= t1], dtype=float)
        return a.reshape(-1, 2)

    def duty_of(self, t0, t1):
        return np.array([r[2] for r in self.tach if t0 <= r[0] <= t1], dtype=float)

    def stats(self, t0, t1, f_cfg, name, bloco, modo):
        '''Estatísticas de regime (tacômetro e OPT101) no intervalo [t0, t1].'''
        row = {'bloco': bloco, 'teste': name, 'modo': modo, 'f_cfg_Hz': f_cfg, 'duracao_s': t1 - t0}
        series = {}
        for tag, a, dt in (('tach', self.f_tach(t0, t1), SAMPLE_DT), ('opt', self.f_opt(t0, t1), 0.1)):
            y = a[:, 1] if a.size else np.zeros(0)
            y = y[np.isfinite(y)]
            series[tag] = y
            if y.size < 4:
                continue
            mu = float(y.mean())
            row[f'{tag}_media_Hz'] = mu
            row[f'{tag}_vies_pct'] = (mu / f_cfg - 1.0) * 100.0 if f_cfg else float('nan')
            row[f'{tag}_desvio_pct'] = float(y.std() / mu * 100.0)
            row[f'{tag}_pp_pct'] = float((y.max() - y.min()) / mu * 100.0)
            for tau, v in allan(y, ALLAN_TAUS, dt).items():
                row[f'{tag}_allan_{tau:g}s_pct'] = v * 100.0
        if series['tach'].size >= 4 and series['opt'].size >= 4:
            row['razao_opt_tach'] = row['opt_media_Hz'] / row['tach_media_Hz']
        d = self.duty_of(t0, t1)
        if d.size:
            row['duty_medio_pct'] = float(d.mean())
            row['duty_desvio_pct'] = float(d.std())
        return row

    def trans_row(self, name, bloco, t_cmd, t_end, f_from, f_to, extra=None):
        row = {'bloco': bloco, 'teste': name, 'f_de_Hz': f_from, 'f_para_Hz': f_to, 't_cmd_s': t_cmd, 't_fim_s': t_end}
        row.update(extra or {})
        for tag, a in (('tach', self.f_tach(t_cmd - 0.5, t_end)), ('opt', self.f_opt(t_cmd - 0.5, t_end))):
            if a.size < 4:
                continue
            for k, v in transition(a[:, 0], a[:, 1], t_cmd, f_from, f_to).items():
                row[f'{tag}_{k}'] = v
            late = a[(a[:, 0] >= t_end - 10.0) & np.isfinite(a[:, 1])]
            if late.size:
                row[f'{tag}_vies_final_pct'] = float((late[:, 1].mean() / f_to - 1.0) * 100.0) if f_to else float('nan')
        return row

    # ---- blocos
    def block1(self):
        a = self.args
        print(f'Bloco 1: regime permanente, {len(a.freqs)} frequências em malha fechada e {len(a.aberta)} em malha aberta…', flush=True)
        for f in a.freqs:
            self.set_freq(f)
            self.run(self.sc(a.acomoda), f'R1_acomoda_{f:g}')
            t0, t1 = self.run(self.sc(a.regime), f'R1_fechada_{f:g}')
            row = self.stats(t0, t1, f, f'fechada_{f:g}Hz', 1, 'fechada')
            self.regime.append(row)
            self._show(row)
            if f in a.aberta:
                d = self.duty_of(t1 - 0.4 * (t1 - t0), t1)
                duty = float(d.mean()) if d.size else float('nan')
                if not np.isfinite(duty) or duty <= 0:
                    continue
                self.set_duty(duty, f)
                self.run(self.sc(a.acomoda), f'R1_acomoda_aberta_{f:g}')
                t0, t1 = self.run(self.sc(a.regime), f'R1_aberta_{f:g}')
                row = self.stats(t0, t1, f, f'aberta_{f:g}Hz', 1, 'aberta')
                self.regime.append(row)
                self._show(row)

    def block2(self):
        a = self.args
        print(f'Bloco 2: degraus de frequência, {len(a.pares)} pares × {a.reps} repetições de ida e volta…', flush=True)
        for fa, fb in a.pares:
            self.set_freq(fa)
            self.run(self.sc(a.patamar), f'D2_inicio_{fa:g}_{fb:g}')
            for i in range(a.reps):
                for (f0, f1, sent) in ((fa, fb, 'ida'), (fb, fa, 'volta')):
                    t_cmd = self.now()
                    self.set_freq(f1)
                    _, t_end = self.run(self.sc(a.patamar), f'D2_{fa:g}_{fb:g}_{sent}{i}')
                    row = self.trans_row(f'{fa:g}-{fb:g}_{sent}{i}', 2, t_cmd, t_end, f0, f1,
                                         {'par': f'{fa:g}-{fb:g}', 'sentido': sent, 'repeticao': i})
                    self.steps.append(row)
            print(f'  par {fa:g}↔{fb:g} Hz: ' + self._steps_text(f'{fa:g}-{fb:g}'), flush=True)

    def _steps_text(self, par):
        r = [x for x in self.steps if x.get('par') == par]
        v = np.array([x.get('opt_acom_2pct_s', np.nan) for x in r], float)
        w = np.array([x.get('tach_acom_2pct_s', np.nan) for x in r], float)
        return (f'acomodação a 2 %: OPT {np.nanmedian(v):.2f} s, tacômetro {np.nanmedian(w):.2f} s (medianas)'
                if r and np.isfinite(v).any() and np.isfinite(w).any() else 'sem acomodação medida')

    def sweep_points(self):
        a = self.args
        pts = []
        for f in np.geomspace(a.fmin, a.fmax, a.pontos):
            best, dist = f, 0.0
            for _ in range(60):                       # afasta de múltiplos de 60 Hz e da série de 170 Hz
                bad = abs(best / 60.0 - round(best / 60.0)) * 60.0 < 2.0 or \
                      abs(best / 170.2 - round(best / 170.2)) * 170.2 < 3.0
                if not bad:
                    break
                dist += 0.5
                best = f + (dist if int(dist * 2) % 2 else -dist)
            pts.append(round(best, 1))
        return sorted(set(pts))

    def block3(self):
        a = self.args
        pts = self.sweep_points()
        print(f'Bloco 3: varredura simulada, {len(pts)} pontos de {pts[0]:g} a {pts[-1]:g} Hz, {a.dwell:g} s cada (subida e descida)…', flush=True)
        prev = None
        for sent, seq in (('subida', pts), ('descida', pts[::-1])):
            for i, f in enumerate(seq):
                f0 = prev if prev is not None else f
                t_cmd = self.now()
                self.set_freq(f)
                _, t_end = self.run(self.sc(a.dwell), f'S3_{sent}_{i}')
                row = self.trans_row(f'{sent}_{i}_{f:g}Hz', 3, t_cmd, t_end, f0, f,
                                     {'sentido': sent, 'ponto': i})
                row['f_cfg_Hz'] = f
                self.sweep.append(row)
                prev = f
            done = [x for x in self.sweep if x['sentido'] == sent]
            v = np.array([x.get('opt_acom_2pct_s', np.nan) for x in done], float)
            print(f'  {sent}: acomodação a 2 % (OPT) mediana {np.nanmedian(v):.2f} s' if np.isfinite(v).any()
                  else f'  {sent}: sem acomodação medida', flush=True)

    def block4(self):
        a = self.args
        print(f'Bloco 4: longo prazo, {a.f_longo:g} Hz por {a.longo / 60:.0f} min…', flush=True)
        self.set_freq(a.f_longo)
        self.run(self.sc(a.acomoda * 2), 'L4_acomoda')
        t0, t1 = self.run(self.sc(a.longo), 'L4_longo')
        row = self.stats(t0, t1, a.f_longo, 'longo_prazo', 4, 'fechada')
        for tag, arr in (('tach', self.f_tach(t0, t1)), ('opt', self.f_opt(t0, t1))):
            if arr.size > 4:
                row[f'{tag}_deriva_pct_min'] = slope_pct_min(arr[:, 0], arr[:, 1])
        self.longo.append(row)
        self._show(row)
        w = max(60.0, 300.0 * a.escala)
        k = 0
        while t0 + (k + 1) * w <= t1 + 1e-6:
            r = self.stats(t0 + k * w, t0 + (k + 1) * w, a.f_longo, f'janela_{k}', 4, 'fechada')
            r['janela_s'] = w
            r['t_ini_s'] = t0 + k * w - t0
            self.longo.append(r)
            k += 1

    def block5(self):
        a = self.args
        print(f'Bloco 5: partida a frio, {a.partidas} ciclos…', flush=True)
        for i in range(a.partidas):
            self.stop_fan()
            self.run(self.sc(25.0), f'P5_parada_{i}')
            t_cmd = self.now()
            self.set_freq(a.f_longo)
            _, t_end = self.run(self.sc(60.0), f'P5_partida_{i}')
            row = self.trans_row(f'partida_{i}', 5, t_cmd, t_end, 0.0, a.f_longo, {'ciclo': i})
            self.starts.append(row)
            print(f'  partida {i}: ' + ', '.join(f'{k}={v:.2f}' for k, v in row.items()
                                                  if k.startswith('opt_acom') and np.isfinite(v)), flush=True)

    def block7(self):
        '''Fundo acústico da ventoinha com o laser desligado: amplitude (pico) do tom das pás e do 2º harmônico no
        microfone, em cada frequência da grade, na unidade do R do microfone (fração da escala completa). É o que
        entra no sinal da varredura por acoplamento mecânico/acústico, coerente com a modulação.'''
        a = self.args
        pts = a.grade or self.sweep_points()
        print(f'Bloco 7: fundo acústico com o laser desligado, {len(pts)} frequências de {pts[0]:g} a {pts[-1]:g} Hz…', flush=True)
        self.cmd('P0')
        for f in pts:
            self.set_freq(f)
            self.run(self.sc(a.fundo_acomoda), f'F7_acomoda_{f:g}')
            self.cap = {'adc': [], 'aud': []}
            t0, t1 = self.run(self.sc(a.fundo_dur), f'F7_{f:g}')
            cap, self.cap = self.cap, None
            row = self.acoustic_row(f, t0, t1, cap)
            self.background.append(row)
            print('  ' + ', '.join(f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in row.items()
                                   if k in ('f_cfg_Hz', 'f_tach_Hz', 'A_pico_FS', 'acima_ruido_dB', 'A2_pico_FS')), flush=True)
        self.cmd('P100')

    def acoustic_row(self, f, t0, t1, cap):
        row = {'bloco': 7, 'teste': f'fundo_{f:g}Hz', 'f_cfg_Hz': f}
        ft = self.f_tach(t0, t1)
        if ft.size:
            row['f_tach_Hz'] = float(ft[:, 1].mean())
            row['f_tach_desvio_pct'] = float(ft[:, 1].std() / ft[:, 1].mean() * 100.0)
        x = np.concatenate(cap['aud']) if cap and cap['aud'] else np.zeros(0)
        fs = AUDIO_FS_REAL
        if x.size < 4 * fs or not ft.size:
            return row
        x = x - x.mean()
        w = np.hanning(x.size)
        spec = np.fft.rfft(x * w)
        psd = 2.0 * np.abs(spec) ** 2 / (fs * np.sum(w ** 2))           # densidade unilateral (contagens²/Hz)
        fr = np.fft.rfftfreq(x.size, 1.0 / fs)
        df = fr[1] - fr[0]
        fT = row['f_tach_Hz']
        FS = 8388608.0                                                  # R do lock-in: fração da escala completa (24 bits)
        for tag, f0 in (('', fT), ('2', 2 * fT)):
            band = (fr >= f0 * 0.985) & (fr <= f0 * 1.015)
            side = ((fr >= f0 * 0.90) & (fr <= f0 * 0.96)) | ((fr >= f0 * 1.04) & (fr <= f0 * 1.10))
            if not band.any() or not side.any():
                continue
            p_band = float(psd[band].sum() * df)
            p_noise = float(np.median(psd[side]) * band.sum() * df)
            row[f'A{tag}_pico_contagens'] = float(np.sqrt(2.0 * max(p_band - p_noise, 0.0)))
            row[f'A{tag}_pico_FS'] = row[f'A{tag}_pico_contagens'] / FS
            row[f'{"acima_ruido" if not tag else "acima_ruido_2"}_dB'] = float(10 * np.log10(max(p_band, 1e-30) / max(p_noise, 1e-30)))
        m = (fr >= 20) & (fr <= 2000)
        row['rms_20_2000Hz_FS'] = float(np.sqrt(psd[m].sum() * df)) / FS
        return row

    def block6(self):
        a = self.args
        self.cmd('V0')
        self.noise_block(a.duties)

    def _show(self, row):
        print('  ' + ', '.join(f'{k}={v:.4g}' if isinstance(v, (float, np.floating)) else f'{k}={v}'
                                for k, v in row.items() if k in ('teste', 'f_cfg_Hz', 'tach_vies_pct', 'tach_desvio_pct',
                                                                 'opt_vies_pct', 'opt_desvio_pct', 'razao_opt_tach',
                                                                 'tach_deriva_pct_min', 'opt_deriva_pct_min')), flush=True)

    # ---- saída
    @staticmethod
    def _write_rows(path, rows):
        if not rows:
            return
        keys = []
        for r in rows:
            for k in r:
                if k not in keys:
                    keys.append(k)
        with open(path, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(keys)
            for r in rows:
                w.writerow([f'{r[k]:.6g}' if isinstance(r.get(k), (float, np.floating)) else r.get(k, '') for k in keys])

    def save(self):
        o = self.outdir
        os.makedirs(o, exist_ok=True)
        with open(os.path.join(o, 'tacometro.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Tempo_s', 'RPM', 'Frequencia_tacometro_Hz', 'Frequencia_configurada_Hz', 'Duty_pct', 'Alvo_rpm',
                        'Modo_fechado', 'Fase'])
            w.writerows([[f'{r[0]:.3f}', r[1], f'{r[1] * self.args.pas / 60.0:.4f}', f'{r[6]:.3f}', f'{r[2]:.1f}', r[3],
                          r[4], r[5]] for r in self.tach])
        with open(os.path.join(o, 'serie_opt.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Tempo_s', 'Frequencia_OPT_Hz', 'SNR_pico_dB', 'Frequencia_configurada_Hz', 'Fase'])
            w.writerows([[f'{r[0]:.3f}', f'{r[1]:.4f}', f'{r[3]:.1f}', f'{r[7]:.3f}', r[6]] for r in self.freq])
        with open(os.path.join(o, 'eventos.csv'), 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['Tempo_s', 'Comando', 'Frequencia_configurada_Hz', 'Fase'])
            w.writerows([[f'{e[0]:.3f}', e[1], f'{e[2]:.3f}', e[3]] for e in self.events])
        for name, rows in (('regime', self.regime), ('degraus', self.steps), ('varredura', self.sweep),
                           ('longo', self.longo), ('partida', self.starts), ('fundo_acustico', self.background),
                           ('resumo', self.summary)):
            self._write_rows(os.path.join(o, name + '.csv'), rows)
        with open(os.path.join(o, 'parametros.txt'), 'w', encoding='utf-8') as fh:
            fh.write(f'Inicio: {datetime.now():%Y-%m-%d %H:%M:%S}\n')
            for k, v in sorted(vars(self.args).items()):
                fh.write(f'{k} = {v}\n')


def parse_pairs(text):
    out = []
    for p in text.split(','):
        if p.strip():
            a, b = p.split(':')
            out.append((float(a), float(b)))
    return out


def estimate_min(a):
    s = lambda x: max(1.0, x * a.escala)
    t = 5.0
    if 1 in a.blocos:
        t += len(a.freqs) * (s(a.acomoda) + s(a.regime)) + len(a.aberta) * (s(a.acomoda) + s(a.regime))
    if 2 in a.blocos:
        t += len(a.pares) * (1 + 2 * a.reps) * s(a.patamar)
    if 3 in a.blocos:
        t += 2 * a.pontos * s(a.dwell)
    if 4 in a.blocos:
        t += s(2 * a.acomoda) + s(a.longo)
    if 5 in a.blocos:
        t += a.partidas * (s(25) + s(60))
    if 6 in a.blocos:
        t += 5 * (a.ruido_dur + a.ruido_acomoda)
    if 7 in a.blocos:
        t += (len(a.grade) or a.pontos) * (s(a.fundo_acomoda) + s(a.fundo_dur))
    return t / 60.0


def main():
    ap = argparse.ArgumentParser(description='Estabilidade do chopper mecânico (para artigo).', epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--porta', default=None)
    ap.add_argument('--simulado', action='store_true', help='ventoinha/OPT101 simulados, sem placa')
    ap.add_argument('--escala', type=float, default=1.0, help='multiplica todos os tempos (ex.: 0.03 para conferir o script)')
    ap.add_argument('--pas', type=int, default=7)
    ap.add_argument('--blocos', default='1,2,3,4,5,6')
    ap.add_argument('--freqs', default='90,110,140,200,230,270,320', help='Bloco 1: frequências em malha fechada (Hz)')
    ap.add_argument('--aberta', default='110,200,270', help='Bloco 1: dessas, as medidas também em malha aberta')
    ap.add_argument('--regime', type=float, default=180.0, help='Bloco 1: duração de cada ponto (s)')
    ap.add_argument('--acomoda', type=float, default=30.0, help='acomodação antes de cada ponto de regime (s)')
    ap.add_argument('--pares', default='100:150,150:300,90:320', help='Bloco 2: pares de frequências do degrau (Hz)')
    ap.add_argument('--reps', type=int, default=5, help='Bloco 2: repetições de ida e volta')
    ap.add_argument('--patamar', type=float, default=30.0, help='Bloco 2: duração de cada patamar (s)')
    ap.add_argument('--pontos', type=int, default=20, help='Bloco 3: pontos da varredura')
    ap.add_argument('--fmin', type=float, default=90.0)
    ap.add_argument('--fmax', type=float, default=320.0)
    ap.add_argument('--dwell', type=float, default=30.0, help='Bloco 3: tempo em cada ponto (s)')
    ap.add_argument('--longo', type=float, default=3600.0, help='Bloco 4: duração (s)')
    ap.add_argument('--f-longo', type=float, default=200.0, dest='f_longo', help='Blocos 4 e 5: frequência (Hz)')
    ap.add_argument('--partidas', type=int, default=3, help='Bloco 5: ciclos de parar e ligar')
    ap.add_argument('--grade', default='', help='Bloco 7: frequências (Hz) separadas por vírgula; padrão: a grade do Bloco 3')
    ap.add_argument('--fundo-dur', type=float, default=20.0, dest='fundo_dur', help='Bloco 7: duração em cada frequência (s)')
    ap.add_argument('--fundo-acomoda', type=float, default=12.0, dest='fundo_acomoda', help='Bloco 7: acomodação em cada frequência (s)')
    ap.add_argument('--duties', default='35,55,70,85', help='Bloco 6: duties candidatos (usa o menor, o do meio e o maior)')
    ap.add_argument('--ruido-dur', type=float, default=24.0, dest='ruido_dur')
    ap.add_argument('--ruido-acomoda', type=float, default=10.0, dest='ruido_acomoda')
    ap.add_argument('--saida', default=None)
    ap.add_argument('--so-graficos', default=None, metavar='PASTA', dest='so_graficos')
    a = ap.parse_args()
    if a.so_graficos:
        import estabilidade_graficos
        estabilidade_graficos.make_all(a.so_graficos)
        return
    a.blocos = [int(x) for x in a.blocos.split(',') if x.strip()]
    a.freqs = [float(x) for x in a.freqs.split(',') if x.strip()]
    a.aberta = [float(x) for x in a.aberta.split(',') if x.strip()]
    a.pares = parse_pairs(a.pares)
    a.duties = [float(x) for x in a.duties.split(',') if x.strip()]
    a.grade = [float(x) for x in a.grade.split(',') if x.strip()]
    outdir = a.saida or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Medidas',
                                     f'Estabilidade_chopper_{datetime.now():%Y%m%d_%H%M%S}')
    print(f'Estabilidade do chopper: duração estimada {estimate_min(a):.0f} min. Saída: {outdir}')
    print('⚠ O laser fica a 100 % durante a bateria (e a ventoinha gira). Ctrl+C aborta e desliga tudo.')
    dev = SimDevice() if a.simulado else RealDevice(a.porta)
    if a.simulado:
        dev.BLADES = a.pas          # o simulado gira com o mesmo número de furos/pás dos argumentos
    bat = Estab(dev, a, outdir)
    try:
        bat.prepare()
        for n, fn in ((1, bat.block1), (2, bat.block2), (3, bat.block3), (4, bat.block4), (5, bat.block5), (6, bat.block6),
                      (7, bat.block7)):
            if n in a.blocos:
                fn()
                bat.save()
                print(f'  [{(time.monotonic() - bat.t_start) / 60:.1f} min decorridos]', flush=True)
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
    try:
        import estabilidade_graficos
        estabilidade_graficos.make_all(outdir)
    except Exception as e:
        print('Figuras não geradas:', e)
    print(f'Pronto. Resultados em {outdir}')


if __name__ == '__main__':
    main()
