# -*- coding: utf-8 -*-
'''Lente térmica no tempo, medida só com o OPT101: modelos em onda quadrada, ajuste, leitura e gravação.

As expressões dos modelos (Shen e TL+TL-Fluid) vêm do TMTL2 (tlfit_models.py). Lá a amostra parte do equilíbrio e recebe um
pulso só. No SOI o laser liga e desliga sem parar, então aqui a fase é a soma das respostas a todos os pulsos anteriores:

    f(t) = soma em n de [F(t + nT) - F(t + nT - T_on)],   F = resposta ao laser ligado em t = 0 (zero antes disso)

A fase é linear na temperatura, por isso a soma é exata no TL+TL-Fluid. No de Shen ela é feita dentro do termo de primeira
ordem em θ, a mesma aproximação do modelo. Sem Qt: dá para usar e testar fora da interface.'''
import os
import re

import numpy as np
from scipy.optimize import least_squares, minimize_scalar

from tlfit_models import Accuracy, Model, PhaseCache, TLLAM, TLShen

N_PULSES = 12            # pulsos anteriores somados um a um; o resto vira uma integral (regra do ponto médio)
N_CHEB = 16              # nós em que a soma dos pulsos anteriores é calculada (varia devagar dentro do ciclo)
N_BINS = 90              # pontos do ajuste em cada meio período (espaçamento logarítmico a partir da borda)
MAINS_HZ = 60.0
SKIP_S = 1e-4            # s ignorados depois de cada borda (subida do OPT101 e posição da borda no bloco do OSR)
D_MIN, D_MAX = 1e-9, 1e-4
LEAK_MIN = 0.002         # degrau na borda (fração do sinal) a partir do qual se avisa que a excitação chega ao OPT101
SHEN, LLAM = 'tlshen', 'tllam'
TITLES = {SHEN: 'Shen', LLAM: 'TL+TL-Fluid'}

_shen, _llam = TLShen(), TLLAM()
LLAM_DEFAULTS = _llam.defaults()
FLUIDS = {k: v['values'] for k, v in _llam.presets.items()}
FLUID_DNDT = {'Ar': -0.92e-6, 'Água': -1.0e-4}       # 1/K, ~20 a 25 °C no visível (ar: -(n - 1)/T a 1 atm)
# Difusividades típicas (m²/s), só para sugerir a frequência (docs/06_Performance_and_Applications.md)
SAMPLES = (('Água', 1.4e-7), ('Etanol', 0.9e-7), ('Polímero (PMMA)', 1.1e-7), ('Vidro óptico', 5e-7))


def t_char(w, d):
    '''t_c = w²/(4D), em s (w = raio do feixe de excitação na amostra, em m).'''
    return w * w / (4.0 * d)


def t_signal(w, d, m, v):
    '''Tempo em que o sinal chega à metade do valor final no modelo de Shen (bem maior que t_c quando m é grande).'''
    a = (1 + 2 * m) ** 2 + v * v
    b = 1 + 2 * m + v * v
    half = 2 * m * v / np.tan(0.5 * np.arctan(2 * m * v / b))
    return a * t_char(w, d) / (2.0 * (half - b))


def suggest_freq(w, d, m, v, fmax=50.0):
    '''Frequência em que o laser fica ligado por ~5 tempos de meia subida, entre 0,1 e 50 Hz. O período tem k + 3/20 ciclos da
    rede: em 20 pulsos a média cancela 60 Hz e os harmônicos (em 1,5 Hz, por exemplo, 60 Hz se repete igual e fica).'''
    f = float(np.clip(1.0 / (10.0 * t_signal(w, d, m, v)), 0.1, fmax))
    if f > 40.0 and fmax > 50.0:        # feixe único: perto ou acima da rede, a frequência mais próxima que a cancela
        g = np.round(np.arange(0.8 * f, 1.2 * f, 0.05), 2)
        return float(min((x for x in g if mains_left(x, 20) < 0.03), key=lambda x: abs(x - f), default=round(f, 2)))
    f = MAINS_HZ / (max(1.0, round(MAINS_HZ / f)) + 0.15)
    if f > 2.0:
        return round(f, 3)
    # Abaixo disso o campo (0,001 Hz) é grosso para essa conta: o melhor valor a até 5 % dali
    return min((round(x, 3) for x in np.arange(max(0.1, 0.95 * f), 1.05 * f + 0.001, 0.001)), key=lambda x: mains_left(x, 20))


def mains_left(f, pulses):
    '''Fração da interferência da rede (60, 120 ou 180 Hz, a pior) que sobra na média de n pulsos na frequência f.'''
    k = np.arange(max(1, int(pulses)))
    return float(max(abs(np.exp(2j * np.pi * h * MAINS_HZ / f * k).mean()) for h in (1, 2, 3)))


def _train(F, F_inf, t, ton, period, n=N_PULSES):
    '''Regime permanente da onda quadrada para uma resposta F(t) qualquer (F = 0 para t <= 0).'''
    # Os pulsos anteriores variam devagar com t: calculados em poucos nós de Chebyshev e interpolados
    x = 0.5 * period * (1.0 - np.cos(np.pi * (np.arange(N_CHEB) + 0.5) / N_CHEB))
    xs = x.reshape((-1,) + (1,) * (np.ndim(t) - 1))
    past = ton / period * (F_inf - F(xs + (n - 0.5) * period - 0.5 * ton))
    for k in range(1, n):
        past = past + F(xs + k * period) - F(xs + k * period - ton)
    bw = (-1.0) ** np.arange(N_CHEB) * np.sin(np.pi * (np.arange(N_CHEB) + 0.5) / N_CHEB)
    d = np.ravel(t)[:, None] - x[None, :]
    d[d == 0.0] = 1e-300
    B = bw / d
    B /= B.sum(axis=1, keepdims=True)
    return F(t) - F(t - ton) + (B @ past).reshape(np.broadcast_shapes(np.shape(t), past.shape[1:] and (1,) + past.shape[1:]))


def _train_exp(b, t, ton, period):
    '''O mesmo para F = 1 - exp(-b t), em forma fechada.'''
    rest = -np.expm1(-b * ton) / -np.expm1(-b * period)
    on = -np.expm1(-b * np.minimum(t, ton)) + np.exp(-b * (t + period - ton)) * rest
    return np.where(t < ton, on, np.exp(-b * np.maximum(t - ton, 0.0)) * rest)


class ShenTrain(Model):
    '''Lente de Shen com o laser em onda quadrada.'''
    def __init__(self, ton, period):
        super().__init__(SHEN, _shen.title, _shen.description, _shen.params)
        self.ton, self.period = ton, period

    def shape(self, t, p):
        '''Termo que multiplica θ/2 em I = (1 - θ/2 · f)².'''
        q = dict(p, th=-2.0, scale=1.0)
        return _train(lambda x: np.sqrt(_shen.intensity(x, q)) - 1.0,
                      np.sqrt(_shen.intensity(np.array([1e12]), q))[0] - 1.0, t, self.ton, self.period)

    def intensity(self, t, p, acc=None, info=None):
        return (1.0 - 0.5 * p['th'] * self.shape(np.asarray(t, float), p)) ** 2 * p.get('scale', 1.0)


class LlamTrain(Model):
    '''Lente térmica com acoplamento amostra-fluido com o laser em onda quadrada.'''
    linear = ('ths', 'thf')

    def __init__(self, ton, period, dndtf=None):
        super().__init__(LLAM, _llam.title, _llam.description, _llam.params)
        self.ton, self.period = ton, period
        self.dndtf = dndtf              # dn/dT do fluido (1/K): prende o θ do fluido ao da amostra; None = independente
        if dndtf is not None:
            self.linear = ('ths',)

    def kernel(self, t, a, p, acc):
        if self.dndtf is not None:
            p = dict(p, thf=tied_thf(p, self.dndtf))
        K = np.zeros(np.broadcast_shapes(t.shape, a.shape))
        if p['ths'] != 0:
            amp = _llam.kernel(np.array([[1e30]]), a, dict(p, thf=0.0), acc)       # 1 - exp(-D α² t) = 1
            K = K + amp * _train_exp(p['d'] * a * a, t, self.ton, self.period)
        if p['thf'] != 0:
            # O termo do fluido é exp(-α²w²/8)/α² · G(α² t): uma tabela de G serve para todos os α, t e pulsos
            dm = max(p['d'], p['df'])
            s = np.geomspace(1e-9 / dm, 1e10 / min(p['d'], p['df']), 6000)
            q = dict(p, ths=0.0, thf=1.0, w0=0.0)
            g = _llam.kernel(s[:, None], np.array([[1.0]]), q, acc)[:, 0]
            x = np.log(s)

            def G(tt):
                with np.errstate(divide='ignore'):
                    return np.interp(np.log(np.maximum(tt, 0.0) * a * a), x, g, left=0.0)
            K = K + p['thf'] * np.exp(-(a * p['w0']) ** 2 / 8.0) / (a * a) * _train(G, g[-1], t, self.ton, self.period)
        return K


def tied_thf(p, dndtf):
    '''θ do fluido que corresponde ao θ da amostra: θ_fluido/θ_amostra = 2·10⁶ k_s dn_f/dT.'''
    return p['ths'] * 2e6 * p['d'] * p['cs'] * p['dens'] * dndtf


def make_model(key, ton, period, dndtf=None):
    return ShenTrain(ton, period) if key == SHEN else LlamTrain(ton, period, dndtf)


def curve(key, t, p, ton, period):
    '''Intensidade no centro do feixe de prova, com 1 = sem lente térmica (amostra fria).'''
    return make_model(key, ton, period).intensity(np.asarray(t, float), p, Accuracy())


# ---------------------------------------------------------------------------------------------- dados

def _binned(x, v, start, skip, ton):
    '''Médias em intervalos logarítmicos a partir da borda: (t, y, amostras por ponto).'''
    k = np.searchsorted(np.geomspace(skip, ton, N_BINS + 1), x, side='right')
    n = np.bincount(k, minlength=N_BINS + 2)
    ok = n > 0
    return start + np.bincount(k, x, N_BINS + 2)[ok] / n[ok], np.bincount(k, v, N_BINS + 2)[ok] / n[ok], n[ok]


def _pulse(t, y, freq):
    '''Feixe único: (seleção do trecho útil com o laser ligado, y sem o fundo). O fundo é o próprio sinal com o laser desligado.'''
    ton = 0.5 / freq
    dt = float(np.median(np.diff(t)))
    off = ((t < -2 * dt) & (t > -0.5 * ton)) | ((t > 1.5 * ton) & (t < 2 * ton - 2 * dt))
    sel = (t >= max(SKIP_S, 2.0 * dt)) & (t < ton - 2 * dt)
    if off.sum() < 2 or sel.sum() < 10:
        raise ValueError('Poucos pontos por ciclo: use uma sobreamostragem menor.')
    return sel, y - float(y[off].mean())


def prepare_single(t, y, freq, ref=None):
    '''Como prepare, para o feixe único: só o trecho com o laser ligado. ref: (t, y) do mesmo pulso sem a amostra; o sinal é
    dividido por ele, o que desconta a queda e a subida do laser.'''
    t, y = np.asarray(t, float), np.asarray(y, float)
    sel, v = _pulse(t, y, freq)
    if ref is not None:
        tr, yr = (np.asarray(a, float) for a in ref)
        sr, vr = _pulse(tr, yr, freq)
        level = float(vr[sr].mean())
        if not level > 0:
            raise ValueError('A referência não tem sinal: meça de novo, sem a amostra.')
        sel = sel & (t >= tr[sr][0]) & (t <= tr[sr][-1])
        v = v / np.interp(t, tr[sr], vr[sr] / level)
    ton = 0.5 / freq
    x = t[sel]
    bt, by, bn = _binned(x, v[sel], 0.0, float(x[0]) * 0.999, ton)
    level = float(by[:max(1, len(by) // 10)].mean())
    if not level > 0:
        raise ValueError('Sem sinal com o laser ligado.')
    return dict(t=bt, y=by / level, n=bn, ton=ton, period=2 * ton, ref=level, full=(t, np.where(sel, v / level, np.nan)), single=True,
                referenced=ref is not None)


def prepare(t, y, freq, dark=0.0):
    '''Um ciclo pronto para o ajuste. t (s, 0 = laser liga) e y (contagens) são a forma de onda média; dark é o nível com o
    feixe de prova bloqueado. O sinal é dividido pelo valor antes do pulso (fim do meio período desligado).
    Devolve dict com t, y, n (amostras por ponto), ton, period, ref (contagens) e full (curva inteira normalizada).'''
    t, y = np.asarray(t, float), np.asarray(y, float) - dark
    period = 1.0 / freq
    ton = 0.5 * period
    m = t >= 0
    tc, yc = t[m], y[m]
    before = np.concatenate([y[(t < 0) & (t >= -0.1 * ton)], yc[(tc > 0.9 * period) & (tc < period)]])
    if len(tc) < 40 or len(before) < 2:
        raise ValueError('Poucos pontos por ciclo: use uma sobreamostragem menor.')
    ref = float(before.mean())
    if not ref > 0:
        raise ValueError('Sem sinal do feixe de prova antes do pulso.')
    dt = float(np.median(np.diff(tc)))
    skip = max(SKIP_S, 2.0 * dt)
    out_t, out_y, out_n = [], [], []
    for start in (0.0, ton):
        x = tc - start
        sel = (x >= skip) & (x < ton - dt)
        x, v = x[sel], yc[sel]
        if len(x) < 10:
            raise ValueError('Poucos pontos por ciclo: use uma sobreamostragem menor.')
        for out, a in zip((out_t, out_y, out_n), _binned(x, v, start, skip, ton)):
            out.append(a)
    return dict(t=np.concatenate(out_t), y=np.concatenate(out_y) / ref, n=np.concatenate(out_n), ton=ton, period=period,
                ref=ref, full=(t, y / ref))


# --------------------------------------------------------------------------------------------- ajuste

def fit(key, data, params, dndtf=None, stop=None):
    '''Ajusta D, θ (e o θ do fluido) e a escala. Para cada D o resto é resolvido por dentro; D é varrido em toda a faixa e
    refinado, então o resultado não depende de um chute inicial. params: m, v, w0 e, no TL+TL-Fluid, as propriedades.
    dndtf: dn/dT do fluido (1/K), que prende o θ do fluido ao da amostra; None ajusta os dois separados.
    Devolve dict com params, sigma (1σ), r2, curve, leak (degrau na borda) e avisos (lista de textos).'''
    t, y, w = data['t'], data['y'], np.sqrt(data['n'] / data['n'].mean())
    if key == SHEN:
        dndtf = None
    model = make_model(key, data['ton'], data['period'], dndtf)
    names = ['th'] if key == SHEN else list(model.linear)
    base = dict(model.defaults(), **params)
    acc = Accuracy().search()

    def inner(ld, start=None, acc=acc, tol=1e-11, nfev=60):
        if stop is not None and stop():
            raise InterruptedError
        p = dict(base, d=float(np.exp(ld)))
        if key == SHEN:
            f = model.shape(t, p)

            def val(th):
                a = 1.0 - 0.5 * th[0] * f
                return a * a, (-a * f)[:, None]
            unit = [1.0]
        else:
            pc = PhaseCache(model, t, p, names, acc)
            unit = [1.0 / u for u in pc.unit_phase()]

            def val(th):
                i, J = pc.intensity(th, 1.0, jac=True)
                return i, J[:, :len(names)]
        unit = np.array(unit)

        def fun(z):
            i, J = val(z[:-1] * unit)
            fun.J = np.column_stack([J * unit * z[-1], i]) * w[:, None]
            return (i * z[-1] - y) * w
        best = None
        # Dois sentidos (lente convergente e divergente) além do resultado do D vizinho
        s0 = [np.r_[0.02 * s, np.zeros(len(names) - 1), 1.0] for s in (1, -1)] if start is None else [np.r_[start[0] / unit, start[1]]]
        for z0 in s0:
            r = least_squares(fun, z0, jac=lambda z: fun(z) is None or fun.J, xtol=tol, ftol=tol, max_nfev=nfev)
            if best is None or r.cost < best.cost:
                best = r
        return best.cost, best.x[:-1] * unit, best.x[-1]

    grid = np.linspace(np.log(D_MIN), np.log(D_MAX), 30)
    res = [inner(x, tol=1e-5, nfev=12) for x in grid]        # só para achar a região do mínimo
    k = int(np.argmin([r[0] for r in res]))
    lo, hi = grid[max(k - 1, 0)], grid[min(k + 1, len(grid) - 1)]
    start = res[k][1:]
    ld = minimize_scalar(lambda x: inner(x, start, tol=1e-9)[0], bounds=(lo, hi), method='bounded', options=dict(xatol=1e-5)).x
    cost, th, scale = inner(ld, start, Accuracy())
    at_edge = min(ld - grid[0], grid[-1] - ld) < 0.05

    def full(z):
        p = dict(base, d=float(np.exp(z[0])), scale=float(z[-1]), **dict(zip(names, map(float, z[1:-1]))))
        return model.intensity(t, p, Accuracy()), p
    z = np.r_[ld, th, scale]
    c, p = full(z)
    J = np.empty((len(t), len(z)))
    for i in range(len(z)):
        h = 1e-4 if i in (0, len(z) - 1) else 1e-4 * max(abs(z[i]), 1e-3 * (1 + abs(th).max()))
        a, b = z.copy(), z.copy()
        a[i] += h
        b[i] -= h
        J[:, i] = (full(a)[0] - full(b)[0]) / (2 * h)
    r = (y - c) * w
    Jw = J * w[:, None]
    s2 = float(r @ r) / max(1, len(t) - len(z))
    sig = np.sqrt(np.clip(np.diag(np.linalg.pinv(Jw.T @ Jw)) * s2, 0, None))
    # Degrau que acompanha o laser (excitação chegando ao OPT101): coluna extra na conta linearizada em volta do mínimo
    leak = leak_s = 0.0
    if not data.get('single'):              # no feixe único não há trecho desligado para comparar
        A = np.column_stack([Jw, (t < data['ton']) * w])
        q = np.linalg.pinv(A.T @ A)
        leak = float((q @ (A.T @ r))[-1])
        r2 = r - A @ (q @ (A.T @ r))
        leak_s = float(np.sqrt(max(q[-1, -1], 0) * (r2 @ r2) / max(1, len(t) - len(z) - 1)))
    sigma = dict(d=float(sig[0] * p['d']), scale=float(sig[-1]), **dict(zip(names, map(float, sig[1:-1]))))
    ss = float(np.sum((w * (y - np.average(y, weights=w * w))) ** 2))
    out = dict(key=key, params=p, sigma=sigma, names=names, r2=1.0 - float(r @ r) / ss if ss > 0 else float('nan'),
               curve=c, tc=t_char(p['w0'], p['d']), leak=leak, leak_s=leak_s, warnings=[])
    amp = float(c.max() - c.min())
    noise = np.sqrt(s2)
    if dndtf is not None:
        p['thf'] = tied_thf(p, dndtf)
    W = out['warnings']
    if at_edge:
        W.append('D parou no limite da faixa de busca: confira a montagem, os raios dos feixes e a frequência.')
    if amp < 4 * noise:
        W.append('O sinal da lente mal sai do ruído: aumente a potência de excitação ou o número de pulsos.')
    if abs(leak) > max(LEAK_MIN, 5 * leak_s) and abs(leak) > 0.05 * amp:
        W.append(f'Degrau de {100 * leak:.1f} % na borda do laser: a luz de excitação pode estar chegando ao OPT101 (confira o filtro). D sai errado.')
    if key == SHEN and abs(p['th']) > 0.1:
        W.append('|θ| acima de 0,1: a fórmula de Shen começa a errar; prefira o TL+TL-Fluid.')
    if data.get('single') and not data['referenced']:
        W.append('Sem referência: se a potência do laser cair durante o pulso, D sai errado.')
    if sigma['d'] > 0.2 * p['d'] and not at_edge:
        W.append('D mal determinado: mude a frequência para a curva dobrar dentro do pulso.')
    return out


def fluid_dndt(p):
    '''dn/dT do fluido (1/K) que os dois θ do TL+TL-Fluid implicam: θ_fluido/θ_amostra = 2·10⁶ k_s dn_f/dT.'''
    ks = p['d'] * p['cs'] * p['dens']
    return p['thf'] / (p['ths'] * 2e6 * ks) if p['ths'] and ks else float('nan')


def model_on(result, data, t):
    '''Curva ajustada em tempos quaisquer (s) de um ciclo; antes da borda vale o fim do ciclo anterior.'''
    t = np.mod(np.asarray(t, float), data['period'])
    return make_model(result['key'], data['ton'], data['period']).intensity(np.maximum(t, 1e-7), result['params'], Accuracy())


# ------------------------------------------------------------------------------------------- arquivos

HEAD = '# Lente termica (OPT101)'


def save_csv(path, when, t, y, info, result=None, data=None):
    '''Tempo_s e ADC_Medio nas duas primeiras colunas (o TMTL2 abre direto). info: chaves do cabeçalho em português.'''
    lines = [f'{HEAD} - {when}\n'] + [f'# {k} = {v}\n' for k, v in info.items()]
    cols = 'Tempo_s,ADC_Medio'
    fitv = None
    if result is not None:
        lines.append(f"# Ajuste = {TITLES[result['key']]} (onda quadrada, com os pulsos anteriores)\n")
        for n in ['d'] + result['names'] + ['scale']:
            lines.append(f"# Ajuste_{n} = {result['params'][n]:.6g} +- {result['sigma'][n]:.2g}\n")
        lines.append(f"# Ajuste_tc_s = {result['tc']:.6g}\n# Ajuste_R2 = {result['r2']:.6f}\n")
        cols += ',Intensidade_Norm,Ajuste'
        fitv = np.interp(t, *dense(result, data), left=np.nan, right=np.nan) if data.get('single') else np.interp(t, *dense(result, data))
    lines.append(cols + '\n')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.writelines(lines)
        if fitv is None:
            f.writelines(f'{a:.6f},{b:.4f}\n' for a, b in zip(t, y))
        else:
            f.writelines(f'{a:.6f},{b:.4f},' + (f'{c:.6f},{d:.6f}\n' if np.isfinite(c + d) else ',\n')
                         for a, b, c, d in zip(t, y, data['full'][1], fitv))


def dense(result, data):
    '''Curva ajustada numa malha fina perto das bordas e larga no resto, para desenhar e interpolar.'''
    g = np.r_[0.0, np.geomspace(1e-5 * data['ton'], data['ton'] * (1 - 1e-6), 160)]
    if data.get('single'):
        return g, model_on(result, data, g)
    pre = np.linspace(-data['ton'], -1e-6 * data['ton'], 80)
    t = np.concatenate([pre, g, data['ton'] + g])
    return t, model_on(result, data, t)


def load_csv(path):
    '''Abre um CSV de lente térmica ou do Valor Médio da aba OPT101. Devolve (t, y, freq, info).'''
    info, rows, freq = {}, [], None
    with open(path, encoding='utf-8') as f:
        for ln in f:
            if ln.startswith('#'):
                k, sep, v = ln[1:].partition(' = ')
                if sep:
                    info[k.strip()] = v.strip()
                m = re.search(r'Freq(?:uencia_Hz)?\s*=\s*([\d.]+)', ln)
                if m and freq is None:
                    freq = float(m.group(1))
                continue
            c = ln.split(',')
            try:
                rows.append((float(c[0]), float(c[1])))
            except (ValueError, IndexError):
                continue
    if len(rows) < 40 or not freq:
        raise ValueError(f'{os.path.basename(path)}: não parece um CSV de lente térmica ou de Valor Médio.')
    a = np.array(rows)
    return a[:, 0], a[:, 1], freq, info
