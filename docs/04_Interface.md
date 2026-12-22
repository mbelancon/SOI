# 4. PC interface: SOI Controller

File to run: [`interface/soi_controller.py`](../interface/soi_controller.py). It is built with PySide6 and pyqtgraph, and the lock-in is computed in Python ([`soi_dsp.py`](../interface/soi_dsp.py)).

**Contents:** [Installation](#installation-and-running) · [Connection](#connecting-to-the-stm32) · [Window](#window-layout) · [OPT101 tab](#opt101-tab) · [INMP441 tab](#inmp441-tab) · [Photoacoustics](#photoacoustics-tab) · [Sweep settings](#frequency-sweep-settings) · [Model fits](#model-fits) · [Measurement Series](#measurement-series-tab) · [Thermal Lens](#thermal-lens-tab) · [Modulation modes](#light-modulation-modes) · [OPT101 supply](#opt101-supply) · [Files](#generated-files) · [Command line](#command-line-headless) · [Specifications](#specifications)

The interface is bilingual. It opens in Portuguese on a Portuguese system and in English otherwise; `SOI_LANG=pt` or `SOI_LANG=en` forces one. This document uses the English labels. File names, CSV columns and header keys are in Portuguese in both languages, so any file opens in either.

## Installation and running

**From source (Windows or Linux, Python 3.10 or newer):**

```bash
pip install -r requirements.txt
python interface/soi_controller.py
```

On Linux, `rodar_interface.sh` starts the interface with the virtual environment in `~/.venvs/soi` (set `SOI_VENV` to use another one).

**Windows executable, no Python needed.** Each [Release](https://github.com/mbelancon/SOI/releases) has two versions:

- `SOI_Controller_vX.Y.Z.exe`: a single file. It takes a few seconds to open, because it unpacks itself each time.
- `SOI_Controller_vX.Y.Z_pasta.zip`: a folder. Unzip it and run `SOI_Controller.exe`. It opens faster.

The executable is not signed, so SmartScreen may warn the first time: click "More info", then "Run anyway".

**CPU.** The executable and current numpy and Qt need an x86-64-v2 CPU (SSE4.2): Intel since 2009 or AMD since 2011. On older ones (AMD Phenom II, Intel Core 2) the program stops with `ImportError: DLL load failed while importing _multiarray_umath`, and no driver or runtime fixes it.

<details>
<summary>Building the executable</summary>

GitHub Actions ([`executavel-windows.yml`](../.github/workflows/executavel-windows.yml)) builds it when a `vX.Y.Z` tag matching the interface version is pushed, and attaches it to the Release. To build it locally on Windows:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r packaging/requirements-build.txt
.venv\Scripts\pyinstaller packaging/soi_controller.spec             # single file in dist/
.venv\Scripts\pyinstaller packaging/soi_controller.spec -- --onedir # folder in dist/SOI_Controller/
```

UPX compression is off because Windows 11 Smart App Control blocks the compressed DLLs.
</details>

## Connecting to the STM32

- **The port is found automatically:** first the environment variable `TL_ARDUINO_PORT` (e.g. `COM7` or `/dev/ttyACM0`), then a USB device with VID `0x0483`, then other known boards, then the only USB port present.
- **If the connection drops,** the interface retries every 3 s and resends the frequency and the PWM.
- **Without a board** it switches to **simulated signals** after about 2 s, and the status bar shows **SIMULATION (no STM32)** in orange. It returns to the board when one is connected, and never switches to simulation during a measurement.
- **Frequency check:** if the OPT101 PLL stays unlocked for more than 5 s (or 5 periods), the interface resends the frequency and says so in the status bar.
- **Sleep:** during a sweep or a series, the interface keeps Windows from sleeping. Closing the laptop lid still interrupts the measurement. On Linux, turn automatic sleep off yourself.
- **Preferences** are saved on exit (Windows registry, or `~/.config/LCTM` on Linux). The laser power is not: the interface always opens at 5 Hz and 0.4 %.

## Window layout

![OPT101 tab in simulated mode](images/interface_opt101.png)

- **Side panel (left):** the controls, in sections that open and close with a click. **Experiment** and **Excitation** are always there; the others belong to the active tab. Drag the divider to resize or hide the panel.
- **Tabs (right):** the plots and a row of **status labels**: green is ready, amber needs attention, red is a problem. Hover over a label to read the full message. **⚙ Settings** is at the end of the tab row.
- **Status bar (bottom):** messages, progress, **SNR OPT/INMP** and the connection.

| Control | Function |
|---|---|
| **Sample** | Prefix of every saved file. |
| **Calibration**, **Use** | Microphone calibration applied to photoacoustic frequency sweeps. The list shows the `CAL_*` files in `Medidas/`, newest first; ⚠ marks one that is not verified. |
| **Finish experiment** | Zips all files saved in the session, plus the calibration in use, into `Medidas/<sample>_<date>.zip`. The originals stay. |
| **Freq (Hz)** | Modulation frequency, 0 to 5000 Hz (0 = continuous). |
| **PWM (%)** | Laser power, with one-click **0**, **10** and **100**. |

**SNR OPT/INMP** compares each lock-in output with its own noise over the last 10τ (4 to 30 s): SNR = 20·log10(\|⟨Z⟩\|/σ), with Z = X + jY.

| Colour | SNR | Expected error of a point |
|---|---|---|
| Green | ≥ 40 dB | up to about 2 % |
| Yellow | 30 to 40 dB | about 2 to 7 % |
| Red | < 30 dB | above about 7 % |

**Frequencies near the mains.** Within ±3 Hz of a multiple of 60 Hz, fixed-frequency fields show an orange warning with a **Shift** button that moves the value 5 Hz away.

## OPT101 tab

The status labels show the signal **peak** as % of the ceiling (volts in the tooltip), the **real frequency** measured by the PLL and the sample rate. *USB losses* in red means that optical samples were lost; the interface fills the gap so that time stays correct.

**Oscilloscope** (click its header to collapse it): the voltage at PA0 and the laser reference in dashed green. The window goes from 0.005 to 30 s.

**Oversampling.** The STM32 sends every ADC sample (12 bits, 200 kS/s), and the interface averages OSR of them:

| OSR | Rate | Use |
|---|---|---|
| 1 | 200 kS/s | Fast edges (5 µs per point) |
| 2 to 8 | 100 to 25 kS/s | Modulation in the kHz range |
| **16** (default) | **12.5 kS/s** | General use (80 µs per point) |
| 32, 64 | 6.25, 3.125 kS/s | Low frequency, less load on the PC |

OSR barely changes the lock-in noise, which depends on τ. Amplitude and phase are corrected for it.

**Lower plot:**

- **Lock-In:** magnitude (blue) and phase (red) over the last 4 s. **τ** is the time constant of each of the two low-pass poles. It returns to an automatic value of about 3 periods whenever the frequency changes.
- **Average:** mean waveform over 1 to 1000 pulses, aligned on the laser rising edge; ◀ ▶ move the pre-trigger. **Pause and fit** fits one or two exponentials to the *On* or *Off* part, between the two green lines.
- **FFT:** zoom around the reference (about 0.25 Hz resolution) or **Full spectrum**. Click to read a point, use the wheel to zoom and double-click to reset.

**Save** writes the lower plot as CSV and PNG.

**Sweeps** (Lock-In mode): *Signal vs f*, *vs PWM* and *vs t*, using only the OPT101. The options are the same as in [Photoacoustics](#frequency-sweep-settings). At the end a window shows the result, with log axes and a power-law or linear fit.

## INMP441 tab

Lock-in of the microphone, with its own τ. It needs no PLL: the phase comes from the audio sample number and the modulation marker sent by the firmware.

- **Plots:** **Lock-In** (R/θ or X/Y), **Noise/SNR** and **FFT**, each switched on or off.
- **Auto-phase** puts the whole signal in X, using the mean phase of the last second.
- **SNR alert** (default 10 dB) turns the SNR label red with *Low signal*. Use a window of at least 10τ.
- **Sweeps** work as in the OPT101 tab.

### Detect background noise

This window finds tones from fans, the mains and other sources so that sweeps can exclude them. The button is also in the Photoacoustics tab.

- **Detect (quick)** stops the laser, records the microphone and the OPT101 (default 20 s) and lists every peak more than 10 dB above the background from 20 Hz to 5 kHz. Recordings shorter than 10 s use a higher threshold (since 2.23.3), so keep the 20 s when you can. Harmonics are grouped in one series. From the OPT101 only mains tones are kept.
- **Comparative** records without and then with the source, and lists only what rises by at least 6 dB.
- The tones found are excluded from the next sweeps while **Exclude detected noise** is ticked, until the interface closes. **Write to Excluded bands (Hz)** makes the exclusion permanent.

## Photoacoustics tab

This tab (called **Dual Mode** before 2.24.0; its files are still named `DUPLO`) measures both lock-ins at the same time. The main result is the normalized photoacoustic signal:

- **S = R_INMP441 / R_OPT101**
- **Δφ = φ_INMP441 − φ_OPT101**

![Photoacoustics tab with the calibrated nickel sweep of the examples and a power-law fit](images/interface_photoacoustics.png)

The panel has **Open sweep…**, **Compare with…**, **Detect background noise…** and one section per task:

| Section | Purpose |
|---|---|
| **Signal vs f (Hz)** | Frequency sweep, for calibrating and for measuring |
| **Fit** | Physical models and power laws |
| **Calibration** | Two-sample microphone calibration: see [07_Calibration.md](07_Calibration.md) |
| **Signal vs PWM (%)** | Linearity of the signal with laser power (polynomial fit, degree 1 to 3) |
| **Signal vs t (s)** | S, Δφ and both amplitudes over time at fixed frequency and PWM |

Signal vs PWM and vs t need the laser modulated by the STM32.

**Working with a sweep:**

- **Click a point** to leave it out of the fit; click again, or use **Include all**, to bring it back.
- **Double-click** a plot to reset the axes. **Right-click → Plot arrangement** places S and Δφ side by side, stacked or overlaid.
- **Normalize by the OPT101** (on by default): untick it to see the microphone alone. The calibration is then not applied.
- **Show each sensor's signals** opens a second row with each sensor's amplitude and phase, which tells whether a feature comes from the light or from the sound.
- **Compare with…** keeps a saved sweep on the plot, in grey.
- The CSV and PNG are saved automatically at the end, always with **raw data**. **Save again** writes new files (`_editado`) with the current fit, exclusions and calibration.
- Hover over **⚠ measurement warning(s)** and **ℹ Results** to read the details.

**System delay.** After each frequency sweep the interface fits the slope of Δφ above 500 Hz as a pure delay (about 325 to 330 µs with the current cell). With a calibration applied it warns if the delay differs by more than 6 µs. For a bulk opaque sample, that means the cell, microphone or mounting changed.

### Frequency sweep settings

| Setting | Default | Meaning |
|---|---|---|
| Start, end, points | 4 to 2440 Hz, 35 | Logarithmic (number of points) or linear (step) |
| **Order** | Ascending | Ascending, Descending or Shuffled |
| **Adaptive τ**, **τ max** | On, 1 s | τ follows the noise of each point, never above τ max (except for the minimum of 3 periods) |
| **Precision** | 2 % | Fluctuation accepted in S; the same fraction, in radians, for Δφ |
| **Repetitions** | 1 | N sweeps combined by the point-by-point median |
| **Wait for warm-up** | Off (120 s) | Laser on before the first point |
| **Exclude detected noise** | On | Skips the tones found by the noise detection |
| **Excluded bands (Hz)** | Empty | Frequencies always avoided, separated by `;` |

**Adaptive τ.** At each point the interface measures the fluctuation of S and Δφ. Quiet points use a shorter τ and noisy ones a longer τ; a point above twice the Precision is measured again, at most twice. Each point waits 7τ + 0.3 s and averages for 2τ (at least 0.5 s). τ is never below 3 modulation periods or 0.1 s.

> **Check τ max before each sweep.** It is the same τ as in the INMP441 tab, so changing **Freq** resets it to the automatic value (for example, 0.3 s above about 6 Hz).

With adaptive τ off, each point waits 9τ and averages for 1τ.

**Repetitions** are better than a long τ. The median rejects short room sounds (doors, voices), and beyond τ ≈ 4 s the averaging stops helping because slow drift takes over. Each repetition saves its own CSV, and the `_mediana` file adds the uncertainty of S and Δφ.

**Warm-up.** After the laser turns on, its power drops by about 4 % in the first minutes and the sample heats up. Wait for the warm-up before precise work below 100 Hz.

**Shuffled order** turns slow drift into scatter instead of a false slope. The random seed is saved in the file.

**Excluded bands.** No point is measured within ±2 % (at least ±3 Hz) of an excluded frequency: the point moves to just outside the band. If no noise detection is in use, all multiples of 60 Hz are avoided as well. With warm-up on, the audio of the warm-up is also searched for tones.

**Discard stretches with room sounds** is hidden by default (Settings → Sweeps and performance). It drops the parts of a point where neighbouring frequencies rise together with the signal.

### Model fits

The **Fit** section fits magnitude, phase or both. Amplitude and phase constants are free. Apply the calibration first (**Use**), except for the cell resonance. Below, x = √(f/f₁) and f₁ = α/(πL²).

| Model | S(f) ∝ | Result |
|---|---|---|
| Range with S ∝ f⁻ⁿ | f⁻ⁿ, n within ±0.15 of the expected | Widest range that follows the expected n, in green |
| Power law | f⁻ⁿ | n |
| Two power laws | f⁻ⁿ¹ below f_b, f⁻ⁿ² above | n₁, n₂, f_b |
| Thermal diffusion (rear detection) | f⁻⁰·⁵ / [σL·sinh(σL)], σL = (1+i)x | f₁ |
| Thermoelastic bending | f⁻¹·[(1 − 1/x) + i/x] | f₁ |
| Chamber, opaque sample | f⁻¹, constant phase | Residuals |
| Chamber, transparent and thermally thick | f⁻¹·⁵, constant phase | Residuals |
| Cell resonance | Damped resonator with delay and background | f₀, Q, width, gain |

- With **Thickness L** filled in, the panel gives the thermal diffusivity α = π·f₁·L². The uncertainty shown does not include that of L.
- **Cell resonance:** the peak is found automatically, or marked with **Mark peak (2 clicks)**. Measure with **Use** unticked, because the calibration removes the resonance.

## Measurement Series tab

This tab runs a list of measurements one after the other, without supervision.

![Measurement Series tab with the example series](images/interface_series.png)

- **＋ Configure new measurement…** adds a step: frequency sweep, signal vs PWM, signal vs t, repeated averages of the transient, pause, or a notice that waits for a click (for example, to change the sample). Any of the three modes (OPT101, INMP441, Photoacoustics) can be used.
- Fields that accept a list (`37; 113; 487`) make one measurement per value. `{f}` and `{pwm}` in the step name are replaced by the value.
- Untick a step to skip it. **Base name** starts all the file names (empty = the Sample name).
- **Start at** waits for a given time with the laser stopped. **Repeat series** runs everything N times. **Laser stopped at the end** sets PWM to 0.
- **Pause after this step**, **Skip step** and **Stop** always save what was already measured.
- **Save** stores the series as a text file (`*.serie.txt`), with examples in [`interface/Series/`](../interface/Series/). The command line runs the same file with `--serie`.

## Thermal Lens tab

Time-resolved thermal lens with the OPT101 only; the microphone is not used. The STM32 laser is the excitation. In the two-beam setup, a second, continuous laser is the probe, and the OPT101 reads its center behind a pinhole; the [single-beam setup](#single-beam) needs only the SOI laser. **Schematic** shows the setup.

![Thermal Lens tab, single-beam setup, with a simulated glass sample](images/interface_thermal_lens.png)

1. **Setup.** Enter the 1/e² radii of both beams at the sample and V = z1/zc. The program computes m = (w_probe/w_exc)². Choose a similar sample and click **Use … Hz**: the suggested frequency lets the curve settle within the pulse, and the default average of 20 pulses cancels 60 Hz and its harmonics.
2. **Measurement.** Block the probe and click **Measure background**. Unblock it, click **Live** and align the pinhole for maximum signal. **Measure** waits for the steady state, averages the pulses and saves CSV + PNG.
3. **Fit.** The result shows D, θ, t_c and R². The ± is the fit error only: 5 % in the excitation radius is 10 % in D.

| Model | Use | Needs |
|---|---|---|
| Shen | \|θ\| up to ~0.1, thin sample, no fluid effect | radii and V |
| TL+TL-Fluid | larger θ, or when the heat that enters the surrounding air or water matters | also thickness, c, ρ, n, dn/dT, thermal expansion, E, Poisson, q∥, q⊥ |

- **Previous pulses.** The laser switches all the time and the sample does not cool completely. Both fits add the response to all previous pulses, assuming the periodic steady state.
- **Fluid term.** By default it follows the sample term through the dn/dT of the fluid (air −0.92 × 10⁻⁶ /K, water −1.0 × 10⁻⁴ /K). Fitting it separately is possible, but it is strongly correlated with D.
- **Excitation light on the OPT101** adds a step at the laser edge and spoils D (a 1 % step gave 70 % error in simulation). The fit warns about it.
- The first 0.1 ms after each edge (or two points, if longer) is ignored.
- In simulated data for glass in air, Shen gave D 3 to 10 % low because it ignores the air and the sample thickness.

### Single beam

**Setup ▸ Single beam** uses the SOI laser both to excite and to probe (m = 1), with no second laser, dichroic mirror or filter. Put the sample off the focus (V = ±1.73 gives the largest signal), the pinhole at the beam center and the attenuator **after** the sample.

1. Remove the sample and click **Measure reference**: it records the laser pulse itself. Later measurements at the same frequency and PWM are divided by it. The label shows how much the laser power changes during the pulse.
2. Put the sample in and click **Measure**. Only the laser-on part is fitted; the background comes from the laser-off part.
3. Repeat with the sample on the other side of the focus (change the sign of V). The result shows both D values and their mean.

- The signal is about half of the two-beam one and rises some 15 times faster, so D scatters more (2–3 % against 0.3 % in simulation).
- **Laser power drift is the main error.** Simulated with a 0.5 % exponential power drop, a signal of about 2 % and no reference, D errs by up to 40 % when t_c is about 1/3 to 3 times the laser warm-up time. The error falls to about 5 % only when the two times differ by a factor of 30 or more. A long t_c alone does not protect the measurement. The two sides of the focus err in opposite directions, and their mean stayed within 10 %. An ideal reference removes the error (below 0.1 %).

The file `LenteTermica_<f>Hz_<date>.csv` has `Tempo_s` and `ADC_Medio` in the first two columns, so TMTL2 can also open it. TMTL2 itself assumes a single pulse.

## Light modulation modes

Choose the mode in **⚙ Settings → Light modulation**. It applies to all tabs.

<img src="images/interface_settings.png" alt="Settings window, light modulation" width="440">

| Mode | What modulates the light | Reference |
|---|---|---|
| **Laser (direct PWM)**, default | The STM32 switches the laser on PA8 | STM32 square wave |
| **Chopper** | The STM32 spins a fan with a slotted disc; the laser stays on | PLL on the OPT101 signal |
| **External** | Anything outside SOI (commercial chopper, modulated LED) | PLL on the OPT101 signal |

In Chopper and External modes the **OPT101 must see the light after the modulator**.

### Chopper

Wiring: [02_Hardware_and_Wiring.md](02_Hardware_and_Wiring.md#chopper-fan). Disc: [`hardware/chopper_disc`](../hardware/chopper_disc/).

- **Freq** is the light frequency: rpm = 60·f / blades. A tachometer loop in the firmware holds the speed, and the OPT101 measures the real frequency.
- **Blades** is the number of apertures in the disc ring the beam crosses (2, 10 or 50 with the SOI disc). **Detect** finds it by comparing the light frequency with the tachometer; **Automatic** does so every 2 s outside sweeps.
- **Calibrate fan** finds the usable speed range, which limits the sweep. You can also type the range in Settings.
- **Sweeps are automatic.** Each point waits up to 20 s for the fan to settle and the PLL to lock. If it does not, the interface offers to skip the point and adjust the range, skip only the point, measure anyway, or recalibrate. After 30 s without an answer, or in unattended runs, it takes the first option.
- A warning appears if the OPT101 signal falls below 30 % of its reference value, because the measured frequency may then be wrong.
- **Fan noise is at the modulation frequency,** so it adds to the photoacoustic signal. Measure it with the beam blocked *after* the OPT101 and compare.

### External

- The interface looks for the largest OPT101 peak inside the **Optical modulation search** range (OPT101 tab, 20 to 5000 Hz by default) and follows it. If it locks on the wrong peak, narrow the range and click **Search again**.
- **Connect nothing to PA8.** The STM32 keeps it off and sends only a 1 Hz timing mark, which aligns the microphone with the OPT101.
- The Excitation section shows the detected frequency, with ● when locked. *⚠ mic* means that the microphone is not aligned yet; it takes a few seconds.
- **Sweeps are manual** and only in the Photoacoustics tab. Click **▶ Start** and change the frequency of your modulator step by step. A point is recorded each time the frequency settles, or when you click **Record point**.

## OPT101 supply

Set in **⚙ Settings → OPT101 supply**. The option only sets the scale and the warnings; the interface cannot measure the supply.

- **3.3 V (default):** the output reaches about 2.0 V, always safe for PA0.
- **5 V:** the output can reach about 3.7 V, which **can destroy the STM32**. PA0 needs the protection described in [02_Hardware_and_Wiring.md](02_Hardware_and_Wiring.md#opt101). Keep the peak below about 2.9 V.

The red dashed line in the oscilloscope, **Max OPT101 output**, marks the ceiling.

## Generated files

Files go to `Medidas/`, next to the script or the executable. Each CSV is UTF-8, starts with `#` lines that record all the settings, and has a PNG with the same name. The sample name comes first, and `<date>` is `YYYYMMDD_HHMMSS`.

| Measurement | File name |
|---|---|
| Lower plot (Save) | `LockIn_<f>Hz_<date>`, `ValorMedio_<f>Hz_<date>` |
| One sensor vs f | `OPT101_F_varredura_f<start>_f<end>_<date>` (or `INMP441_…`) |
| One sensor vs PWM | `OPT101_P_varredura_…` (or `INMP441_…`) |
| One sensor vs t | `OPT101_T_sinal_t_…` (or `INMP441_…`) |
| Photoacoustics vs f | `DUPLO_freq_<start>_<end>Hz_pwm<p>_<date>`; `…Hz_optica_<date>` in External mode |
| Photoacoustics vs PWM | `DUPLO_casada_pwm<start>_<end>_f<f>Hz_<date>` |
| Photoacoustics vs t | `DUPLO_tempo_f<f>Hz_pwm<p>_<date>` |
| Thermal lens | `LenteTermica_<f>Hz_<date>`; `LenteTermica_referencia_<f>Hz_<date>` for the single-beam reference |
| Calibration | `CAL_<A>-<B>_microfone_Camara_<start>_<end>Hz_<date>` |
| Background noise | `Ruido_fundo_<date>` (CSV and raw audio `.bin`) |

Suffixes: `_rep1`, `_rep2`… for each repetition, `_mediana` for their median and `_editado_<time>` for **Save again**.

**Main columns of a photoacoustic frequency sweep:**

| Column | Meaning |
|---|---|
| `Frequencia_Hz` | Frequency |
| `OPT101_R`, `INMP441_R` | Lock-in amplitudes; S = INMP441_R / OPT101_R |
| `OPT101_Fase_Graus`, `INMP441_Fase_Graus` | Phases, degrees |
| `…_DP` | Standard deviation during the point |
| `Tau_s`, `Tempo_ponto_s`, `Refeito` | τ used, time spent, number of times the point was redone |
| `Flutuacao_S_Pct`, `Flutuacao_Fase_Graus` | Fluctuation of S and Δφ |
| `Ordem_medida`, `Hora_ponto` | Order and time of measurement |
| `S`, `N_repeticoes`, `Incerteza_S_Pct`, `Incerteza_Fase_Graus` | Only in `_mediana`: median, repetitions used, and uncertainty (1.25·SD/√N) |

**Phase convention.** Files with `# Convencao_fase = 2` give the OPT101 phase relative to the light itself. Older files, without that line, are converted when the interface opens them, and the files on disk are not changed. If you read old files with your own code, see version 2.21.0 in the [CHANGELOG](../CHANGELOG.md).

## Command line (headless)

The same measurements run without the window. Close the interface first, because only one program can use the serial port. Without `--simulado` the laser turns on, at PWM 100 % unless `--pwm` says otherwise.

```bash
python interface/soi_controller.py --varredura --amostra Al --fmin 4 --fmax 2440 --n 35 --repeticoes 3 --aquecer 600 --desligar
python interface/soi_controller.py --sinal-t --f 113 --tau 1 --dt 5 --duracao 60 --desligar
python interface/soi_controller.py --detectar-ruido --duracao 20
python interface/soi_controller.py --serie interface/Series/exemplo_campanha_ruido.serie.txt
```

| Option | Meaning |
|---|---|
| `--tau`, `--tau-fixo`, `--precisao` | τ max (or fixed τ) and Precision |
| `--ordem crescente\|decrescente\|embaralhada`, `--semente N` | Order and random seed |
| `--excluir "170;340"` | Excluded bands |
| `--aquecer S` | Warm-up in seconds |
| `--cal FILE\|nenhuma` | Calibration |
| `--porta PORT`, `--simulado` | Serial port, or simulated signals |
| `--desligar` | PWM 0 at the end |

Anything left out uses the values saved by the interface. `--help` lists every option, and Ctrl+C stops and saves. For Chopper mode, use `chopper_headless.py --furos N` with the same options.

## Specifications

| | OPT101 | INMP441 |
|---|---|---|
| Sample rate | 200 kS/s raw, 12.5 kS/s with OSR 16 | 48 kS/s |
| Resolution | 12 bits per sample | 24 bits |
| Reference | Software PLL on the laser state bit | Sample number and start marker |
| Demodulation | Quadrature, two-pole low-pass | Same |
| Lock-in output | About 50 points/s | 20 points/s |

- **Modulation:** 0.1 to 5000 Hz, or continuous. **Laser PWM:** 5 kHz, 0 to 100 % in 0.1 % steps.
- **Lock-in filter:** the −3 dB cut-off is 0.644/(2πτ) and the noise bandwidth is 1/(8τ).
- **Averaging correction:** averaging OSR samples attenuates the OPT101 fundamental (−1 % at 1 kHz and −9 % at 3 kHz with OSR 16). The saved amplitude is already corrected.
- **Reference delay:** the delay of the averaged reference (41.7 µs with OSR 16) is already removed from the OPT101 phase.
