# -*- coding: utf-8 -*-
'''Modo Duplo: painéis, abrir varredura salva e ajuste de modelos.

Métodos da janela principal (LockInWindow em soi_controller.py), separados por assunto.'''
from soi_comum import *  # noqa: F401,F403
from soi_i18n import tr


class DualPanelsMixin:
    def set_display_mode(self, average):
        '''Botões Lock-In / Valor Médio da aba OPT101.'''
        if average != self.average_mode:
            self.toggle_display_mode()
        (self.btn_mode_avg if self.average_mode else self.btn_mode_li).setChecked(True)

    def on_audio_sweeps_panel(self, checked):
        self.btn_audio_sweeps.setText('Varreduras ▾' if checked else 'Varreduras ▸')

    def on_dual_sweeps_panel(self, checked):
        '''Painel "Executar varreduras" do Modo Duplo (quadros das varreduras casada e em frequência).'''
        self.btn_dual_sweeps_panel.setText('Calibração ' + ('▾' if checked else '▸'))
        self.btn_dual_cal_panel.setChecked(checked)

    def _fit_dual_cal_scroll(self):
        '''Altura da área do painel Calibração = altura do conteúdo (+ barra horizontal, se aparecer).'''
        sc = self.dual_cal_scroll
        if sc is None or not sc.isVisible():      # 2.5.0: sem a área própria (painel lateral)
            return
        panel = self.dual_sweeps_panel
        w = max(sc.viewport().width(), panel.minimumSizeHint().width())
        # Os textos com quebra de linha informam no sizeHint a altura para uma largura estreita, o que deixava um
        # espaço cinza grande sob os passos; a altura certa é a da largura real do painel
        h = panel.heightForWidth(w) if panel.hasHeightForWidth() else -1
        if h <= 0:
            h = panel.sizeHint().height()
        if panel.minimumSizeHint().width() > sc.viewport().width():
            h += sc.horizontalScrollBar().sizeHint().height()
        # Teto de ~40 % da altura da tela (com barra de rolagem vertical): numa janela estreita os textos quebram e o
        # painel crescia até a janela passar da tela (o Windows só acertava ao restaurar e maximizar de novo)
        scr = self.screen() or QtWidgets.QApplication.primaryScreen()
        if scr is not None:
            h = min(h, max(150, int(0.4 * scr.availableGeometry().height())))
        if sc.height() != h + 2:
            sc.setFixedHeight(h + 2)

    def on_dual_pwm_panel(self, checked):
        '''Painel "Varreduras" do Modo Duplo (medidas: em frequência e casada em PWM).'''
        self.btn_dual_pwm_panel.setText('Sinal x f (Hz) ' + ('▾' if checked else '▸'))

    def open_dual_sweep(self):
        '''Carrega um CSV do Modo Duplo salvo e o exibe como se a varredura tivesse acabado de rodar.'''
        if self.dual_active or self.sweep_active:
            self.flash('Termine ou cancele a varredura em andamento antes de abrir outra.')
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Abrir varredura de fotoacústica', MEDIDAS_DIR,
            'Varreduras de fotoacústica (*DUPLO*.csv);;Todos os CSV (*.csv)')
        if path:
            self.load_dual_sweep(path)

    def open_dual_reference(self):
        '''Botão "Comparar com…": abre uma varredura salva como curva de comparação (cinza), que fica no gráfico
        enquanto se mede outra (também durante a varredura). Com a comparação aberta, o botão a remove.'''
        if getattr(self, 'dual_ref', None) is not None:
            self.dual_ref = None
            self._dual_draw_ref()
            self._dual_sync_ref_button()
            return
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, 'Comparar com varredura salva', MEDIDAS_DIR,
            'Varreduras de fotoacústica (*DUPLO*.csv);;Todos os CSV (*.csv)')
        if not path:
            return
        try:
            kind, rows, params = load_dual_csv(path)
        except (OSError, ValueError, IndexError) as e:
            QtWidgets.QMessageBox.warning(self, 'Comparar', f'Não foi possível abrir {os.path.basename(path)}:\n{e}')
            return
        if kind != 'F' or not rows:
            QtWidgets.QMessageBox.warning(self, 'Comparar', 'A comparação precisa de uma varredura em frequência.')
            return
        self.dual_ref = {'path': path, 'rows': rows, 'optica': params.get('mod') == 'optica'}
        self._dual_draw_ref()
        self._dual_sync_ref_button()
        self.flash(f'Comparando com {os.path.basename(path)} (cinza).', 6.0)

    def _dual_sync_ref_button(self):
        ref = getattr(self, 'dual_ref', None)
        self.btn_dual_ref.setText('Remover comparação' if ref else 'Comparar com…')
        self.btn_dual_ref.setToolTip(
            f'Comparação aberta: {os.path.basename(ref["path"])} (curvas cinza, aparecem nos dois gráficos).\n'
            'Clique para remover.' if ref else
            'Abre uma varredura em frequência já salva como curva de comparação (cinza). Ela fica no gráfico\n'
            'enquanto você mede ou abre outra. Segue "Normalizar pelo OPT101" e "Usar" (calibração) da tela;\n'
            'não leva a correção do τ do sensor nem entra nos ajustes.')

    def _dual_draw_ref(self):
        '''Curvas de comparação (S e Δφ da varredura aberta com "Comparar com…"), na mesma escala do gráfico.'''
        if not hasattr(self, 'c_dual_ref_a'):          # a janela ainda está sendo montada
            return
        ref = getattr(self, 'dual_ref', None)
        ca, cb = self.c_dual_ref_a, self.c_dual_ref_b
        if ref is None or getattr(self, 'dual_kind', 'F') != 'F':
            ca.setData([], [])
            cb.setData([], [])
            return
        x, ro, ro_e, ra, ra_e, pa, pa_e, po, po_e = np.array(ref['rows'], dtype=float).reshape(-1, 9).T
        if not ref['optica']:
            x = np.array([actual_mod_freq(v) for v in x])
        ok = (ro > 0) & (ra > 0)
        norm = self.chk_dual_norm.isChecked()
        s = np.where(ok, ra / np.where(ok, ro, 1.0), np.nan) if norm else np.where(ok, ra, np.nan)
        order = np.argsort(x)
        dphi = np.empty_like(x)
        dphi[order] = np.degrees(np.unwrap(np.radians(wrap_deg(pa - po if norm else pa)[order])))
        if norm and self.chk_mic_cal.isChecked():
            c = load_mic_calibration(self.cmb_mic_cal.currentData())
            if c is not None:
                lf, lc = np.log(np.maximum(x, 1e-9)), np.log(c['f'])
                ok &= (x >= c['f'][0] * 0.999) & (x <= c['f'][-1] * 1.001)
                s = s / np.exp(np.interp(lf, lc, np.log(c['sens'])))
                dphi = dphi - np.interp(lf, lc, c['phase'])
        ca.setData(x[ok][np.argsort(x[ok])], s[ok][np.argsort(x[ok])])
        cb.setData(x[ok][np.argsort(x[ok])], dphi[ok][np.argsort(x[ok])])

    def load_dual_sweep(self, path):
        try:
            kind, rows, params = load_dual_csv(path)
        except (OSError, ValueError, IndexError) as e:
            QtWidgets.QMessageBox.warning(self, 'Abrir varredura', f'Não foi possível abrir {os.path.basename(path)}:\n{e}')
            return
        self._dual_clear_measure()
        self.dual_kind = self.dual_src = kind
        self.dual_results = rows
        self.dual_pinfo = params.pop('pinfo', [])
        self.dual_params = params
        self.dual_excluded = set()
        self.dual_ref_cfg = []          # cortes do OPT101 em cada ponto não ficam no CSV: sem diagnóstico do τ óptico
        self.dual_fit = None
        self.dual_last_csv = path
        self._setup_dual_plots(kind)
        self._show_dual_results()
        self.btn_dual_resave.setEnabled(True)
        what = 'em frequência' if kind == 'F' else 'casada em PWM'
        self._dual_say(f'Aberta: {os.path.basename(path)}', None, f'Varredura aberta ({what}, {len(rows)} pontos)\n{path}')

    def on_dual_model_panel(self, checked):
        '''Painel "Ajuste com modelos" do Modo Duplo; fechado, nenhum modelo é ajustado.'''
        self.dual_model_box.setVisible(checked)
        self.btn_dual_model_panel.setText('Ajuste ' + ('▾' if checked else '▸'))   # botão escondido (sempre ligado)
        self._show_dual_results()

    def _on_dual_model(self, _=None):
        model = self.cmb_dual_model.currentData()
        self.cmb_dual_model.setToolTip(FREQ_MODEL_TIPS.get(model, 'Escolha um modelo para ajustar à varredura em frequência.'))
        self.cmb_dual_model_target.setEnabled(model not in (None, 'pow', 'pow2', 'band'))   # leis de potência: só magnitude
        self.lbl_dual_model_n.setVisible(model == 'band')
        self.sp_dual_model_n.setVisible(model == 'band')
        self.btn_dual_peak.setEnabled(model == 'res')
        for w in self._dual_range_widgets:                 # faixa início–fim só serve ao ajuste da ressonância
            w.setVisible(model == 'res')
        if model != 'res':
            self.btn_dual_peak.setChecked(False)
        self._show_dual_results()

    def _on_dual_peak_mode(self, checked):
        '''Liga a captura de dois cliques no gráfico da esquerda (faixa do ajuste da ressonância).'''
        self.dual_peak_clicks = [] if checked else None
        if checked:
            self.flash('Marcar pico: clique no gráfico da esquerda um pouco abaixo e depois um pouco acima do pico.', 8.0)

    def _on_dual_plot_clicked(self, ev):
        if self.dual_peak_clicks is None or ev.button() != QtCore.Qt.MouseButton.LeftButton:
            return
        vb = self.pw_dual_a.getPlotItem().vb
        if not vb.sceneBoundingRect().contains(ev.scenePos()):
            return
        xv = vb.mapSceneToView(ev.scenePos()).x()
        f = 10.0 ** xv if self.pw_dual_a.getPlotItem().ctrl.logXCheck.isChecked() else xv
        self.dual_peak_clicks.append(float(f))
        if len(self.dual_peak_clicks) < 2:
            self.flash(f'Marcar pico: {f:.4g} Hz; agora clique do outro lado do pico.', 8.0)
            return
        lo, hi = sorted(self.dual_peak_clicks)
        for sp, v in ((self.sp_dual_model_f0, lo), (self.sp_dual_model_f1, hi)):
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)
        self.btn_dual_peak.setChecked(False)
        self.flash(f'Faixa da ressonância: {lo:.4g} a {hi:.4g} Hz.', 5.0)
        self._show_dual_results()

    def _fit_dual_model(self, f, s, s_rel, dphi, dphi_e):
        '''Ajusta o modelo escolhido no painel aos pontos da varredura em frequência (já calibrados, se "Usar")
        e desenha as curvas em verde. Recebe só os pontos que entram no ajuste.'''
        self.c_dual_a_model.setData([], [])
        self.c_dual_b_model.setData([], [])
        self.ln_dual_break.setVisible(False)
        for t in self.txt_dual_seg:
            t.setVisible(False)
        for reg in getattr(self, 'reg_dual', ()):
            reg.setVisible(False)
        self.dual_model_txt = None
        self.lbl_dual_model.setToolTip('')
        self._update_model_nocal()
        self.txt_dual_fit.setVisible(False)
        model = self.cmb_dual_model.currentData()
        # 2.16.0: sem modelo escolhido, a varredura em frequência em andamento mostra o ajuste S ∝ f⁻ⁿ ao vivo
        live = model is None and self.dual_active and getattr(self, 'dual_kind', 'F') == 'F'
        if live:
            model = 'pow'
        if not self.btn_dual_model_panel.isChecked() or model is None:
            self.lbl_dual_model.setText('')
            self.lbl_dual_model.setToolTip('')
            return
        target = 'mag' if model in ('pow', 'pow2') else self.cmb_dual_model_target.currentData()
        # 0 = sem limite; fora do modelo de ressonância a faixa (oculta) não vale
        lo, hi = (self.sp_dual_model_f0.value(), self.sp_dual_model_f1.value()) if model == 'res' else (0.0, 0.0)
        if model == 'res':
            self._fit_dual_resonance(f, s, s_rel, dphi, dphi_e, target, lo, hi)
            return
        if model == 'band':
            self._fit_dual_band(f, s, dphi, lo, hi)
            return
        sel = (f >= lo) & ((f <= hi) if hi > 0 else True)
        f, s, s_rel, dphi, dphi_e = f[sel], s[sel], s_rel[sel], dphi[sel], dphi_e[sel]
        need = 5 if model == 'pow2' else 4
        if model == 'pow2':
            r = fit_broken_power(f, s, s_rel) if f.size >= need else None
        else:
            r = fit_freq_model(f, s, s_rel, dphi, dphi_e, model, target) if f.size >= need else None
        if r is None:
            self.lbl_dual_model.setText(f'São necessários pelo menos {need} pontos válidos.'
                                        if f.size < need else 'O ajuste não convergiu.')
            return
        ff = np.geomspace(float(f.min()), float(f.max()), 300)
        z = r['func'](ff)
        if target in ('mag', 'both'):
            self.c_dual_a_model.setData(ff, np.abs(z))
        if target in ('phase', 'both'):
            pz = np.degrees(np.unwrap(np.angle(z)))
            # o modelo é definido a menos de 360°: alinha com a fase desenrolada dos dados
            pz += 360.0 * np.round(np.mean(dphi - np.interp(np.log(f), np.log(ff), pz)) / 360.0)
            self.c_dual_b_model.setData(ff, pz)
        what = {'phase': 'fase', 'mag': 'magnitude', 'both': 'fase e magnitude'}[target]
        parts = [f'<b>{FREQ_MODELS[model]}{" (ao vivo)" if live else ""}</b> (ajuste da {what}, {r["n"]} pontos, '
                 f'{f.min():g}–{f.max():g} Hz):']
        n_head = len(parts)
        if model == 'pow':
            parts.append(f'n = {r["shape"]:.3f} ± {r["shape_err"]:.2g}')
            self._dual_fit_label(f'S ∝ f<sup>{(-r["shape"]):+.2f}</sup> (n = {r["shape"]:.2f} ± {r["shape_err"]:.2g}'
                                 + (', ao vivo)' if live else ')'))
        elif model == 'pow2':
            # os expoentes vão sobre cada trecho da reta no gráfico (ver _dual_seg_labels), não no texto do painel
            parts.append(f'<b>quebra fb = {r["fb"]:.3g} ± {r["fb_err"]:.2g} Hz</b>')
            self.ln_dual_break.setPos(np.log10(r['fb']))      # eixo X em escala log
            self.ln_dual_break.setVisible(True)
            self._dual_seg_labels(r, ff, f)
        elif model in FREQ_MODELS_FIXED:
            parts.append(f'expoente fixo n = {FREQ_MODELS_FIXED[model]:g} (sem parâmetro de forma)')
            self._dual_fit_label(f'S ∝ f<sup>−{FREQ_MODELS_FIXED[model]:g}</sup> (n fixo)')
        else:
            f1, e1 = r['shape'], r['shape_err']
            parts.append(f'f1 = α/(πL²) = {f1:.3g} ± {e1:.2g} Hz')
            parts.append(f'L²/α = 1/(π·f1) = {1e3 / (np.pi * f1):.3g} ms')
            L = self.sp_dual_thick.value() * 1e-6
            if L > 0:
                a = np.pi * f1 * L * L
                parts.append(f'<b>α = {a:.3g} ± {a * e1 / f1:.2g} m²/s</b> (L = {L * 1e6:g} µm; '
                             'sem incluir o erro de L, que conta em dobro)')
            else:
                parts.append('informe L para obter α')
        values = [p.split(' (L = ')[0].split(' (sem ')[0] for p in parts[n_head:]]
        res = []
        if target in ('mag', 'both'):
            parts.append(f'resíduo rms da magnitude {100 * r["rms_mag"]:.0f} %')
            res.append(f'{100 * r["rms_mag"]:.0f} %')
        if target in ('phase', 'both'):
            parts.append(f'resíduo rms da fase {r["rms_phase"]:.1f}°')
            res.append(f'{r["rms_phase"]:.1f}°')
        txt = ' &nbsp; '.join(parts)
        if self.dual_cal is None:
            why = ('"Usar" desmarcado' if self.chk_dual_norm.isChecked()
                   else 'sinal sem normalização pelo OPT101')
            txt += (f'<br><span style="color:#d00000;">⚠ Sem calibração aplicada ({why}): magnitude e fase '
                    'incluem a resposta do microfone/célula e o atraso do sistema.</span>')
        self._show_model(FREQ_MODELS[model] + (' (ao vivo)' if live else ''), values,
                         f'{r["n"]} pontos, resíduo {" e ".join(res)}', full=txt)
        self.dual_model_txt = self._plain(txt.replace(' &nbsp; ', '; ').replace('<br>', ' '))

    def _show_model(self, title, values, small='', notes=(), full=''):
        '''Quadro Ajuste: um valor por linha; o texto completo (faixa, resíduos, explicações) fica no balão.'''
        lines = [f'<b>{title}</b>', *values]
        if small:
            lines.append(f'<span style="color:#606060;">{small}</span>')
        lines += [f'<span style="color:#b35c00;">⚠ {t}</span>' for t in notes]
        self.lbl_dual_model.setText('<span style="color:#2e7d32;">' + '<br>'.join(lines) + '</span>')
        self.lbl_dual_model.setToolTip(self._plain(full.replace(' &nbsp; ', '\n').replace('<br>', '\n')))

    def _dual_seg_labels(self, r, ff, f):
        '''Expoente de cada trecho da lei de potência com quebra, em cima do trecho (no meio, em escala log).'''
        fb = float(r['fb'])
        segs = ((float(f.min()), fb, r['n1'], r['n1_err']), (fb, float(f.max()), r['n2'], r['n2_err']))
        for t, (a, b, n, e) in zip(self.txt_dual_seg, segs):
            if not (b > a > 0):
                continue
            fm = float(np.sqrt(a * b))
            y = float(np.abs(r['func'](np.array([fm]))[0]))
            t.setHtml(tr(f'<span style="color:#2e7d32;font-size:11pt;"><b>S ∝ f<sup>{-n:+.2f}</sup></b>'
                         f'<span style="font-size:9pt;"> (±{e:.2g})</span></span>'))
            t.setPos(np.log10(fm), np.log10(y) + 0.04)          # os dois eixos em escala log; acima da reta
            t.setVisible(True)

    def _dual_fit_label(self, html):
        '''Texto do ajuste no canto superior direito do gráfico de S (acompanha o redimensionamento).'''
        self.txt_dual_fit.setHtml(tr(f'<span style="color:#2e7d32;font-size:11pt;"><b>{html}</b></span>'))
        vb = self.pw_dual_a.getPlotItem().vb
        self.txt_dual_fit.setPos(vb.width() - 8, 6)
        self.txt_dual_fit.setVisible(True)

    def _fit_dual_band(self, f, s, dphi, lo, hi):
        '''Modelo "Faixa com S ∝ f⁻ⁿ": maior faixa em que a amostra segue o n esperado (find_ref_band).'''
        n_exp = self.sp_dual_model_n.value()
        sel = (f >= lo) & ((f <= hi) if hi > 0 else True)
        r = find_ref_band(f[sel], s[sel], dphi[sel], n_exp) if sel.sum() >= 5 else None
        self.dual_band = r if r is not None and r['ok'] else None
        if r is None:
            self.lbl_dual_model.setText('São necessários pelo menos 5 pontos válidos.')
            return
        ff = np.geomspace(r['f_lo'], r['f_hi'], 100)
        self.c_dual_a_model.setData(ff, np.exp(r['lnA']) * ff ** -n_exp)
        self._dual_fit_label(f'S ∝ f<sup>−{n_exp:g}</sup>, {r["f_lo"]:.4g}–{r["f_hi"]:.4g} Hz')
        dec = np.log10(r['f_hi'] / r['f_lo'])
        nums = (f'n = {r["n"]:.2f} ± {r["n_err"]:.2f}, desvio de f<sup>−{n_exp:g}</sup> {r["rms_db"]:.1f} dB rms, '
                f'fase ± {r["rms_deg"]:.0f}° rms ({r["npts"]} pontos)')
        if r['ok']:
            for reg in self.reg_dual:
                reg.setRegion((np.log10(r['f_lo']), np.log10(r['f_hi'])))
                reg.setVisible(True)
            txt = (f'<b>S ∝ f<sup>−{n_exp:g}</sup> de {r["f_lo"]:.4g} a {r["f_hi"]:.4g} Hz</b> ({dec:.1f} década(s)): {nums}.')
        else:
            txt = (f'<span style="color:#b35c00;"><b>Nenhuma faixa segue f<sup>−{n_exp:g}</sup></b> (critério: n ± 0,15, '
                   f'≤ 1,5 dB rms, fase ± 10° rms). Mais próxima: {r["f_lo"]:.4g}–{r["f_hi"]:.4g} Hz, {nums}.</span>')
        if self.dual_cal is None:
            txt += ('<br><span style="color:#d00000;">⚠ Sem calibração aplicada: a forma inclui a resposta do '
                    'microfone/célula.</span>')
        span = f'{r["f_lo"]:.4g} a {r["f_hi"]:.4g} Hz'
        self._show_model(f'S ∝ f<sup>−{n_exp:g}</sup>' if r['ok'] else f'Nenhuma faixa segue f<sup>−{n_exp:g}</sup>',
                         [span if r['ok'] else f'Mais próxima: {span}', f'n = {r["n"]:.2f} ± {r["n_err"]:.2f}'],
                         f'{r["npts"]} pontos, resíduo {r["rms_db"]:.1f} dB e {r["rms_deg"]:.0f}°', full=txt)
        self.dual_model_txt = self._plain(txt.replace('<br>', ' '))

    def _fit_dual_resonance(self, f, s, s_rel, dphi, dphi_e, target, lo, hi):
        '''Modelo "Ressonância": f0, Q, largura e ganho do pico (fit_resonance). Faixa vazia = pico automático.'''
        window = None if lo <= 0 and hi <= 0 else (lo if lo > 0 else float(f.min()), hi if hi > 0 else float(f.max()))
        r = fit_resonance(f, s, s_rel, dphi, dphi_e, target, window) if f.size >= 6 else None
        if r is None:
            self.lbl_dual_model.setText('Nenhum pico claro: use "Marcar pico".' if window is None else 'O ajuste não convergiu nesta faixa.')
            self.lbl_dual_model.setToolTip('São necessários pelo menos 6 pontos na faixa. Em "Marcar pico", clique dos dois lados do pico.')
            return
        ff = np.linspace(*r['window'], 600)
        z = r['func'](ff)
        if target in ('mag', 'both'):
            self.c_dual_a_model.setData(ff, np.abs(z))
        if target in ('phase', 'both'):
            pz = np.degrees(np.unwrap(np.angle(z)))
            sel = (f >= r['window'][0]) & (f <= r['window'][1])
            pz += 360.0 * np.round(np.mean(dphi[sel] - np.interp(f[sel], ff, pz)) / 360.0)
            self.c_dual_b_model.setData(ff, pz)
        self.ln_dual_break.setPos(np.log10(r['f0']))
        self.ln_dual_break.setVisible(True)
        what = {'phase': 'fase', 'mag': 'magnitude', 'both': 'fase e magnitude'}[target]
        src = 'pico achado automaticamente' if window is None else 'faixa escolhida'
        parts = [f'<b>{FREQ_MODELS["res"]}</b> (ajuste da {what}, {r["n"]} pontos, '
                 f'{r["window"][0]:.4g}–{r["window"][1]:.4g} Hz, {src}):',
                 f'<b>f0 = {r["f0"]:.4g} ± {r["f0_err"]:.2g} Hz</b>',
                 f'<b>Q = {r["q"]:.3g} ± {r["q_err"]:.2g}</b>',
                 f'largura (f0/Q) = {r["fwhm"]:.3g} ± {r["fwhm_err"]:.2g} Hz',
                 f'ganho do pico sobre o fundo = {r["gain_db"]:.1f} dB (máximo em {r["f_peak"]:.4g} Hz)']
        if target in ('mag', 'both'):
            parts.append(f'resíduo rms da magnitude {100 * r["rms_mag"]:.0f} %')
        if target in ('phase', 'both'):
            parts.append(f'resíduo rms da fase {r["rms_phase"]:.1f}°; atraso τ = {r["tau"] * 1e6:.0f} µs')
        txt = ' &nbsp; '.join(parts)
        notes = []
        if r['n'] < 10:
            notes.append('Poucos pontos no pico')
            txt += ('<br><span style="color:#b35c00;">Poucos pontos no pico: para f0 e Q confiáveis, faça uma varredura '
                    'linear em volta dele (passo ≤ largura/5).</span>')
        if self.dual_cal is not None:
            notes.append('Desmarque "Usar" para medir a célula')
            txt += ('<br><span style="color:#d00000;">⚠ Com a calibração aplicada ("Usar"), a ressonância da célula é '
                    'removida dos dados: desmarque "Usar" para medir a ressonância da célula.</span>')
        self._show_model(FREQ_MODELS['res'], [f'<b>f0 = {r["f0"]:.4g} ± {r["f0_err"]:.2g} Hz</b>', f'<b>Q = {r["q"]:.3g} ± {r["q_err"]:.2g}</b>',
                                              f'largura = {r["fwhm"]:.3g} ± {r["fwhm_err"]:.2g} Hz'],
                         f'{r["n"]} pontos, ganho {r["gain_db"]:.1f} dB', notes, txt)
        self.dual_model_txt = self._plain(txt.replace(' &nbsp; ', '; ').replace('<br>', ' '))

    def on_dual_cal_panel(self, checked):
        '''Painel "Calibração do microfone" do Modo Duplo; fechado, o fit do padrão não é aplicado.'''
        self.btn_dual_cal_panel.setText('Calibração do microfone ' + ('▾' if checked else '▸'))
        self._show_dual_results()

    def _on_dual_fspace(self, idx, kind='F'):
        '''Logarítmico: número de pontos; Linear: passo em Hz.'''
        log = idx == 0
        spn, lbl = self.dual_fw[kind][3], self.dual_fw[kind][4]
        lbl.setText('N pontos:' if log else 'Passo:')
        spn.setSuffix('' if log else ' Hz')
        spn.setDecimals(0 if log else 2)
