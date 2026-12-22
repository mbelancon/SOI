# 7. Microphone calibration

The microphone and the cell do not respond equally at all frequencies: the cell has a resonance, and small leaks reduce the signal at low frequency. The calibration measures this **system response** and removes it from the frequency sweeps. SOI does it with **two reference samples** measured in the same mounting, so the calibration checks itself.

## Principle

For an opaque, thermally thick sample in the chamber,

  S(f) = K · H(f) · f⁻¹,

where K depends only on the sample and H(f) is the response of the microphone and the cell.

- **Check:** for two samples in the same mounting, H(f) cancels, and S_A/S_B = K_A/K_B must be constant in amplitude and phase. No theoretical curve is needed.
- **Calibration:** M(f) = √(S_A·S_B)·f, normalized to its flat range.
- **System phase:** the mean of the two Δφ(f), minus its average in the flat range.

With a single reference you could not tell a sample that departs from f⁻¹ from a system that is not flat.

## Choosing the samples

Use two metals whose thermal diffusivity α differs by **at least 3 times**; otherwise a constant ratio proves little. **Aluminium and stainless steel** (24 times) is the recommended pair. In the list of sample B, ✓ marks the good partners of sample A.

| Material | α (10⁻⁶ m²/s) |
|---|---|
| Graphite | 100 |
| Aluminium | 97 |
| Brass | 34 |
| Nickel | 23 |
| Titanium | 9.3 |
| Stainless steel 304/316 | 4.0 |

- **Thickness:** at least 2μ at the lowest frequency, where μ = √(α/πf). The interface checks the value you type. At 4 Hz this means 5.6 mm for aluminium and 1.1 mm for stainless steel.
- **Do not use** soot, black paint, tape, glass or plastics as references. Their signal does not follow f⁻¹.

## Procedure

In the **Photoacoustics** tab, open the **Calibration** section.

1. Untick **Use**, set PWM to 100 % and set the sweep range. The calibration only holds inside this range.
2. Choose **Sample A** and its thickness, mount it and click **▶ Measure A**. Use **Wait for warm-up** on the first sweep.
3. Change only the sample: keep the laser, focus, window, equalization hole and sample height. Choose **Sample B** and click **▶ Measure B**.
4. Click **Generate calibration**. The file `CAL_<A>-<B>_microfone_Camara_….csv` is saved in `Medidas/` and selected.

**Use current** takes the sweep on the screen, and **Open…** loads a saved one.

### When it is accepted

The calibration is **verified** if, over at least one decade of frequency, the ratio S_A/S_B has:

- a slope of at most 0.15 in log-log,
- an amplitude deviation of at most 1.5 dB rms,
- a phase deviation of at most 10° rms.

Otherwise it is saved with ⚠ and warns whenever it is used.

## Using it

Select it in **Calibration** (Experiment section) and tick **Use**. Plots and fits then show S/M(f) and Δφ minus the system phase.

- **Saved data stay raw.** The file header names the calibration that was applied. You can apply another one later with **Open sweep…**.
- Points outside the calibrated range appear hollow and are left out of the fits.
- **Calibrate again whenever the cell is reassembled.** The resonance changes with the mounting: in one day, opening the equalization hole moved it from 1047 to 1504 Hz.

## Example

![Calibration of 2026-11-17](images/calibration_20261117.png)

Aluminium (10 mm) and stainless steel (3 mm), measured with an earlier version of the cell.

- **(a)** The signal of each sample rises about 80 times towards the cell resonance, but their ratio stays flat from 40 to 2440 Hz: slope −0.05, 0.8 dB rms and 4° rms.
- **(b)** The calibration obtained. The phase falls by about 550°, because of the resonance and the 0.35 ms delay of the microphone's digital filter.

The files are in [`examples/2026-11-17/`](../examples/2026-11-17/).

## Good practice

- Same height for all samples, with the whole beam on the sample and away from the edges.
- Always the same face of each reference: the two faces of one stainless steel plate differed by almost a factor of 2.
- Equalization hole closed in the same way every time.
- Clean window: dust and grease absorb light and add signal.

## Thin foils (OPC configuration)

In the open photoacoustic cell (OPC) configuration, the sample itself closes the chamber and the light arrives from outside. With the current cell:

1. Turn the cell **upside down**, so that the open end of the chamber faces up.
2. Place a **silicone sheet** around the opening. An O-ring slightly larger than the chamber also works, a little worse.
3. Lay the foil on the silicone and press it with a **glass slide**.

An aluminium foil mounted this way gave n ≈ 1.40 in two separate assemblies (the ideal value is 1.5). The interface has no separate calibration for this configuration, and a chamber calibration is not strictly valid for it.

## Calibration file

| Column | Meaning |
|---|---|
| `Frequencia_Hz` | Frequency |
| `Sensibilidade_Rel`, `Sensibilidade_Rel_DP` | M(f) and its standard deviation |
| `Fase_Sistema_Graus`, `Fase_DP` | System phase and its standard deviation |
| `Valido` | 1 = enough signal and not excluded |
| `Concorda` | 1 = inside the range where the ratio is constant |

`Sensibilidade_Fit`, `Faixa_Plana` and `No_Ajuste` exist for compatibility with older versions. The header records the samples, their files and thicknesses, the verification and the resonance frequency.
