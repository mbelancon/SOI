#!/usr/bin/env python
# -*- coding: utf-8 -*-
'''Figuras de artigo da estabilidade do chopper (a partir da pasta gerada por estabilidade_chopper.py):
  python estabilidade_graficos.py <pasta>      (ou  estabilidade_chopper.py --so-graficos <pasta>)
Salva PNG (300 dpi) e PDF de cada figura na própria pasta.'''
import csv
import os
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from cycler import cycler
from mpl_toolkits.axes_grid1.inset_locator import inset_axes, mark_inset

CORES = ['dodgerblue', 'coral', 'palegreen', 'gold', 'violet', 'lightseagreen', 'sandybrown', 'skyblue', 'hotpink',
         'yellowgreen']
ESCURAS = ['royalblue', 'orangered', 'forestgreen', 'darkgoldenrod', 'darkviolet', 'teal', 'chocolate', 'steelblue',
           'mediumvioletred', 'olivedrab']
plt.rcParams.update({
    'font.family': 'serif', 'font.serif': ['Times New Roman', 'Liberation Serif', 'DejaVu Serif'], 'font.size': 12,
    'axes.prop_cycle': cycler(color=CORES), 'mathtext.fontset': 'stix', 'axes.linewidth': 1.0, 'lines.linewidth': 1.5,
    'lines.markersize': 5, 'lines.markeredgewidth': 0.8, 'xtick.direction': 'in', 'ytick.direction': 'in',
    'xtick.top': True, 'ytick.right': True, 'xtick.minor.visible': True, 'ytick.minor.visible': True,
    'legend.frameon': False, 'axes.grid': False, 'figure.dpi': 150, 'savefig.dpi': 300, 'savefig.bbox': 'tight',
})
COL1 = (3.35 * 1.25, 2.6 * 1.25)       # ~1 coluna (um pouco maior para leitura na tela)
COL2 = 6.7


def read(folder, name):
    '''CSV -> dict de colunas (float quando possível, senão texto); {} se não existir.'''
    p = os.path.join(folder, name)
    if not os.path.exists(p):
        return {}
    with open(p, newline='', encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        return {}
    out = {}
    for k in rows[0]:
        col = [r[k] for r in rows]
        try:
            out[k] = np.array([float(x) if x != '' else np.nan for x in col])
        except ValueError:
            out[k] = np.array(col)
    return out


def save(fig, folder, name):
    for ext in ('png', 'pdf'):
        fig.savefig(os.path.join(folder, f'{name}.{ext}'))
    plt.close(fig)
    print(f'  figura {name}')


def panel_label(ax, s):
    ax.text(0.02, 0.96, s, transform=ax.transAxes, va='top', ha='left', fontweight='bold')


def pick_step(st, par, sentido):
    '''Repetição de mediana de acomodação (OPT, 2 %) do par/sentido pedido.'''
    m = (st['par'] == par) & (st['sentido'] == sentido)
    idx = np.where(m)[0]
    if not idx.size:
        return None
    v = st.get('opt_acom_2pct_s', np.full(len(st['par']), np.nan))[idx]
    ok = np.isfinite(v)
    if not ok.any():
        return int(idx[0])
    order = idx[ok][np.argsort(v[ok])]
    return int(order[len(order) // 2])


def fig_degrau(folder):
    st = read(folder, 'degraus.csv')
    tc = read(folder, 'tacometro.csv')
    op = read(folder, 'serie_opt.csv')
    if not st or not tc or not op:
        return
    pares = list(dict.fromkeys(st['par']))
    par = '150-300' if '150-300' in pares else pares[len(pares) // 2]
    fig, axes = plt.subplots(1, 2, figsize=(COL2 * 1.25, 2.9), sharey=False)
    for ax, sent, lab in zip(axes, ('ida', 'volta'), ('(a)', '(b)')):
        i = pick_step(st, par, sent)
        if i is None:
            continue
        t_cmd, f0, f1 = st['t_cmd_s'][i], st['f_de_Hz'][i], st['f_para_Hz'][i]
        t_end = st['t_fim_s'][i] if 't_fim_s' in st else t_cmd + 30.0
        dur = t_end - t_cmd
        tt = (tc['Tempo_s'] >= t_cmd - 5) & (tc['Tempo_s'] <= t_end)
        oo = (op['Tempo_s'] >= t_cmd - 5) & (op['Tempo_s'] <= t_end)
        ax.step([-5, 0, dur], [f0, f1, f1], where='post', color='k', ls='--', lw=1.2, label='configurada')
        ax.plot(tc['Tempo_s'][tt] - t_cmd, tc['Frequencia_tacometro_Hz'][tt], 'o-', ms=3, lw=0.8, color='dodgerblue',
                mec='royalblue', label='tacômetro')
        ax.plot(op['Tempo_s'][oo] - t_cmd, op['Frequencia_OPT_Hz'][oo], '-', lw=1.3, color='orangered', label='OPT101')
        ax.set_xlabel('tempo após o comando (s)')
        ax.set_ylabel('frequência (Hz)')
        panel_label(ax, lab)
        lo, hi = min(f0, f1), max(f0, f1)
        ax.set_ylim(lo - 0.08 * (hi - lo), hi + 0.14 * (hi - lo))
        ax.set_xlim(-5, dur)
        if lab == '(a)':
            ax.legend(loc='center left', fontsize=8, bbox_to_anchor=(0.0, 0.62))
        # inset: a acomodação em torno da frequência final
        ins = inset_axes(ax, width='46%', height='42%', loc='lower right' if sent == 'ida' else 'upper right',
                         borderpad=1.4)
        tmax = 12.0
        ins.axhspan(f1 * 0.98, f1 * 1.02, color='0.88', lw=0)
        ins.axhline(f1, color='k', ls='--', lw=0.8)
        ins.plot(tc['Tempo_s'][tt] - t_cmd, tc['Frequencia_tacometro_Hz'][tt], 'o-', ms=2.5, lw=0.7, color='dodgerblue',
                 mec='royalblue')
        ins.plot(op['Tempo_s'][oo] - t_cmd, op['Frequencia_OPT_Hz'][oo], '-', lw=1.1, color='orangered')
        for key, c in (('tach_acom_2pct_s', 'royalblue'), ('opt_acom_2pct_s', 'orangered')):
            v = st.get(key, [np.nan] * (i + 1))[i]
            if np.isfinite(v):
                ins.axvline(v, color=c, lw=0.8, ls=':')
        ins.set_xlim(0, tmax)
        ins.set_ylim(f1 * 0.94, f1 * 1.06)
        ins.tick_params(labelsize=8)
        ins.set_title('banda de ±2 %', fontsize=8, pad=2)
    fig.tight_layout()
    save(fig, folder, 'fig1_degrau_acomodacao')


def fig_regime(folder):
    rg = read(folder, 'regime.csv')
    if not rg:
        return
    fig, ax = plt.subplots(figsize=COL1)
    for modo, mk, filled in (('fechada', 'o', True), ('aberta', 's', False)):
        m = rg['modo'] == modo
        if not m.any():
            continue
        for tag, c, e, dx in (('tach', 'dodgerblue', 'royalblue', -1.0), ('opt', 'coral', 'orangered', 1.0)):
            x = rg['f_cfg_Hz'][m] + dx
            ax.errorbar(x, rg[f'{tag}_vies_pct'][m], yerr=rg[f'{tag}_desvio_pct'][m], fmt=mk, color=c, mec=e,
                        mfc=c if filled else 'none', ecolor=e, capsize=2, lw=0.9,
                        label=f"{'tacômetro' if tag == 'tach' else 'OPT101'}, malha {modo}")
    ax.axhline(0, color='k', lw=0.6)
    ax.set_xlabel('frequência configurada (Hz)')
    ax.set_ylabel('erro relativo (%)')
    ax.legend(fontsize=8, ncol=1, loc='best')
    save(fig, folder, 'fig2_erro_regime')


def fig_acomodacao(folder):
    st = read(folder, 'degraus.csv')
    if not st:
        return
    cats = []
    for p in dict.fromkeys(st['par']):
        a, b = p.split('-')
        cats += [(p, 'ida', f'{a}→{b}'), (p, 'volta', f'{b}→{a}')]
    fig, axes = plt.subplots(1, 2, figsize=(COL2 * 1.1, 2.7), sharex=True)
    for ax, tol, lab in zip(axes, ('2', '1'), ('(a) a 2 %', '(b) a 1 %')):
        for j, (tag, c, e, off, name) in enumerate((('tach', 'dodgerblue', 'royalblue', -0.12, 'tacômetro'),
                                                    ('opt', 'coral', 'orangered', 0.12, 'OPT101'))):
            key = f'{tag}_acom_{tol}pct_s'
            if key not in st:
                continue
            for k, (p, sent, _l) in enumerate(cats):
                v = st[key][(st['par'] == p) & (st['sentido'] == sent)]
                v = v[np.isfinite(v)]
                if v.size:
                    ax.plot(np.full(v.size, k + off), v, 'o', ms=3, color=c, mec=e, alpha=0.8,
                            label=name if k == 0 else None)
                    ax.hlines(np.median(v), k + off - 0.1, k + off + 0.1, color=e, lw=2)
        ax.set_xticks(range(len(cats)))
        ax.set_xticklabels([c[2] for c in cats], rotation=35, ha='right', fontsize=9)
        ax.set_xlabel('degrau de frequência (Hz)')
        ax.set_ylabel('tempo de acomodação (s)')
        panel_label(ax, lab)
    for ax in axes:
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi + 0.22 * (hi - lo))
    axes[0].legend(loc='upper right', fontsize=9, ncol=2)
    fig.tight_layout()
    save(fig, folder, 'fig3_tempo_acomodacao')


def fig_allan_psd(folder):
    rg = read(folder, 'regime.csv')
    op = read(folder, 'serie_opt.csv')
    tc = read(folder, 'tacometro.csv')
    if not rg or not op:
        return
    m = rg['modo'] == 'fechada'
    taus = [0.5, 1, 2, 5, 10, 30, 60]
    fig, axes = plt.subplots(1, 2, figsize=(COL2 * 1.1, 2.9))
    ax = axes[0]
    fs = rg['f_cfg_Hz'][m]
    sel = [i for i in range(len(fs))]
    pick = sorted(set([0, len(fs) // 2, len(fs) - 1])) if len(fs) > 3 else sel
    for n, i in enumerate(pick):
        idx = np.where(m)[0][i]
        for tag, ls in (('opt', '-'), ('tach', '--')):
            y = [rg.get(f'{tag}_allan_{t:g}s_pct', np.full(len(m), np.nan))[idx] for t in taus]
            ax.loglog(taus, y, ls, marker='o' if tag == 'opt' else 's', ms=3, color=ESCURAS[n % 10],
                      label=f'{rg["f_cfg_Hz"][idx]:g} Hz, ' + ('OPT101' if tag == 'opt' else 'tacômetro'))
    ax.set_xlabel(r'$\tau$ (s)')
    ax.set_ylabel('desvio de Allan (%)')
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * 2.2)
    ax.legend(fontsize=6.5, ncol=2, loc='upper right')
    panel_label(ax, '(a)')
    ax = axes[1]
    from scipy.signal import welch
    for n, i in enumerate(pick):
        f = rg['f_cfg_Hz'][np.where(m)[0][i]]
        ph = f'R1_fechada_{f:g}'
        mo = op['Fase'] == ph
        if mo.sum() > 64:
            y = op['Frequencia_OPT_Hz'][mo]
            y = y[np.isfinite(y)]
            y = (y - y.mean()) / y.mean() * 100.0
            fr, p = welch(y, fs=10.0, nperseg=min(256, y.size))
            ax.loglog(fr[1:], p[1:], color=ESCURAS[n % 10], label=f'{f:g} Hz, OPT101')
        mt = tc['Fase'] == ph if tc else np.zeros(0, bool)
        if mt.sum() > 64:
            y = tc['Frequencia_tacometro_Hz'][mt]
            y = (y - y.mean()) / y.mean() * 100.0
            fr, p = welch(y, fs=4.0, nperseg=min(128, y.size))
            ax.loglog(fr[1:], p[1:], '--', color=ESCURAS[n % 10], label=f'{f:g} Hz, tacômetro')
    ax.set_xlabel('frequência da flutuação (Hz)')
    ax.set_ylabel(r'DEP de f (%$^2$/Hz)')
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * 30)
    ax.legend(fontsize=6.5, ncol=2, loc='upper right')
    panel_label(ax, '(b)')
    fig.tight_layout()
    save(fig, folder, 'fig4_allan_jitter')


def fig_longo(folder):
    lg = read(folder, 'longo.csv')
    op = read(folder, 'serie_opt.csv')
    tc = read(folder, 'tacometro.csv')
    if not lg or not op:
        return
    mo = op['Fase'] == 'L4_longo'
    if mo.sum() < 10:
        return
    f_cfg = float(op['Frequencia_configurada_Hz'][mo][0])
    t0 = op['Tempo_s'][mo][0]
    fig, axes = plt.subplots(2, 1, figsize=(COL1[0] * 1.3, COL1[1] * 1.6), sharex=True)
    ax = axes[0]
    t = (op['Tempo_s'][mo] - t0) / 60.0
    y = (op['Frequencia_OPT_Hz'][mo] / f_cfg - 1) * 100.0
    ax.plot(t, y, '.', ms=1.5, color='coral', alpha=0.35, rasterized=True)
    k = max(1, int(60 / 0.1))
    if y.size > 2 * k:
        sm = np.convolve(np.nan_to_num(y), np.ones(k) / k, mode='valid')
        ax.plot(t[k // 2:k // 2 + sm.size], sm, color='orangered', lw=1.3, label='OPT101 (média de 1 min)')
    mt = tc['Fase'] == 'L4_longo' if tc else np.zeros(0, bool)
    if mt.sum() > 10:
        tt = (tc['Tempo_s'][mt] - t0) / 60.0
        yt = (tc['Frequencia_tacometro_Hz'][mt] / f_cfg - 1) * 100.0
        kk = max(1, int(60 / 0.25))
        if yt.size > 2 * kk:
            sm = np.convolve(yt, np.ones(kk) / kk, mode='valid')
            ax.plot(tt[kk // 2:kk // 2 + sm.size], sm, color='royalblue', lw=1.3, label='tacômetro (média de 1 min)')
    ax.axhline(0, color='k', lw=0.6, ls='--')
    ax.set_ylabel('(f − f$_{cfg}$)/f$_{cfg}$ (%)')
    ax.legend(fontsize=8, loc='best')
    panel_label(ax, '(a)')
    ax = axes[1]
    j = np.array([str(x).startswith('janela_') for x in lg['teste']])
    if j.any():
        tj = (lg['t_ini_s'][j] + 0.5 * lg['janela_s'][j]) / 60.0
        ax.plot(tj, lg['opt_desvio_pct'][j], 'o-', color='coral', mec='orangered', label='OPT101')
        ax.plot(tj, lg['tach_desvio_pct'][j], 's-', color='dodgerblue', mec='royalblue', label='tacômetro')
        ax.legend(fontsize=8)
    ax.set_xlabel('tempo (min)')
    ax.set_ylabel('desvio padrão por janela (%)')
    panel_label(ax, '(b)')
    fig.tight_layout()
    save(fig, folder, 'fig5_longo_prazo')


def fig_partida(folder):
    pt = read(folder, 'partida.csv')
    op = read(folder, 'serie_opt.csv')
    tc = read(folder, 'tacometro.csv')
    if not pt or not op:
        return
    fig, ax = plt.subplots(figsize=COL1)
    for n in range(len(pt['teste'])):
        t_cmd, f1 = pt['t_cmd_s'][n], pt['f_para_Hz'][n]
        mo = (op['Tempo_s'] >= t_cmd - 3) & (op['Tempo_s'] <= t_cmd + 40)
        mt = (tc['Tempo_s'] >= t_cmd - 3) & (tc['Tempo_s'] <= t_cmd + 40)
        c = CORES[n % 10]
        ax.plot(op['Tempo_s'][mo] - t_cmd, op['Frequencia_OPT_Hz'][mo], '-', color=ESCURAS[n % 10], lw=1.2,
                label=f'OPT101, ciclo {n + 1}')
        ax.plot(tc['Tempo_s'][mt] - t_cmd, tc['Frequencia_tacometro_Hz'][mt], ':', color=c, lw=1.2,
                label=f'tacômetro, ciclo {n + 1}' if n == 0 else None)
    ax.axhspan(f1 * 0.98, f1 * 1.02, color='0.9', lw=0)
    ax.axhline(f1, color='k', ls='--', lw=0.8)
    ax.set_xlabel('tempo após o comando (s)')
    ax.set_ylabel('frequência (Hz)')
    ax.legend(fontsize=7, loc='lower right')
    save(fig, folder, 'fig6_partida_a_frio')


def fig_varredura(folder):
    sw = read(folder, 'varredura.csv')
    if not sw:
        return
    fig, axes = plt.subplots(1, 2, figsize=(COL2 * 1.1, 2.7))
    for sent, mk, c, e in (('subida', 'o', 'dodgerblue', 'royalblue'), ('descida', 's', 'coral', 'orangered')):
        m = sw['sentido'] == sent
        if not m.any():
            continue
        f = sw['f_cfg_Hz'][m]
        for ax, key, lab in ((axes[0], 'opt_acom_2pct_s', 'tempo de acomodação a 2 % (s)'),
                             (axes[1], 'opt_vies_final_pct', 'erro final do OPT101 (%)')):
            if key in sw:
                ax.plot(f, sw[key][m], mk + '-', ms=4, lw=0.8, color=c, mec=e, label=sent)
                ax.set_ylabel(lab)
    for ax, l in zip(axes, ('(a)', '(b)')):
        ax.set_xlabel('frequência configurada (Hz)')
        panel_label(ax, l)
    axes[0].legend(fontsize=9)
    fig.tight_layout()
    save(fig, folder, 'fig7_varredura_pontos')


def make_all(folder):
    print(f'Figuras de {folder}')
    for fn in (fig_degrau, fig_regime, fig_acomodacao, fig_allan_psd, fig_longo, fig_partida, fig_varredura):
        try:
            fn(folder)
        except Exception as e:        # uma figura que falha não impede as outras
            print(f'  {fn.__name__}: {type(e).__name__}: {e}')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    make_all(sys.argv[1])
