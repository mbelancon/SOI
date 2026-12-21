# 8. Measurement examples

Real measurements made in one morning (2026-11-17), showing what SOI can do and where its limits are.

> These data come from an **earlier version of the cell** (chamber of 2 cm × Ø 5 mm, resonance near 1 kHz) and from interface 2.3.0. The [current cell](01_Materials.md#current-cell-v2) is different.

**Conditions:** 532 nm laser modulated by the STM32 at PWM 100 %, frequency sweeps from 40 to 2440 Hz with 35 points, equalization hole closed. The aluminium and stainless steel [calibration](07_Calibration.md) was made in the same mounting. The raw files, the list of samples and the script that makes the figures are in [`examples/2026-11-17/`](../examples/2026-11-17/).

## Metals

![Raw and calibrated signal of the metals](images/metals_20261117.png)

**(a) Raw:** all curves look alike, because the cell resonance dominates. With the equalization hole open (black dots) the resonance moves, which is why each mounting needs its own calibration.

**(b) Calibrated:** the resonance disappears and each sample follows S ∝ f⁻ⁿ. For an ideal opaque, thermally thick sample, n = 1.

| Sample | n |
|---|---|
| Aluminium, 10 mm (reference) | 1.02 ± 0.01 |
| Stainless steel 316L, 3 mm (reference) | 0.98 ± 0.01 |
| Nickel, 10 mm, 25 min sweep | 0.86 ± 0.01 |
| Nickel, 10 mm, 6 min sweep | 0.87 ± 0.01 |
| Titanium, 1 mm | 0.82 ± 0.02 |
| Brass, 10 mm | 1.20 ± 0.02 |
| Kitchen aluminium foil, on the chamber floor | 1.13 ± 0.02 |

- **Repeatable:** the two nickel sweeps, with different τ settings, agree within 0.01. The short one is enough.
- The departures from n = 1 may come from the surface (oxide, roughness) or from light absorbed below it. This is still open.

## Surface film

![Nickel with and without a dark film](images/ni_film_20261117.png)

The same nickel with an electrodeposited dark film, of unknown thickness:

- The signal rises 4 times at 40 Hz and 15 to 18 times above 400 Hz, and n falls from 0.87 to 0.40.
- Above 500 Hz the phase is about 20° ahead of the bare nickel.

Higher absorption alone would give a constant gain. A gain that grows with frequency, together with the phase lead, shows that the heat is generated in a thin layer at the surface. A quantitative result needs a two-layer model and the film thickness.

## Soot is not a reference

After calibration, candle soot on glass is flat up to about 520 Hz and then falls with n ≈ 0.82, instead of following f⁻¹. The likely reason is that the porous layer is thermally thin at low frequency. This is why SOI calibrates with two metals.

## How good is a point: SNR

![Signal, noise and point error](images/snr_20261117.png)

**(a)** The microphone noise is similar for all samples, about 10⁻⁵ of full scale. What changes is the signal, which is about 10 times weaker for black acrylic and for the foil under glass.

**(b)** Deviation of each point from its neighbours, below 500 Hz:

| SNR of the point | rms deviation |
|---|---|
| < 15 dB | about 45 % |
| 15 to 20 dB | about 24 % |
| 20 to 25 dB | about 17 % |
| 25 to 30 dB | about 11 % |
| ≥ 30 dB | 6 to 7 % |

In these data the error stops falling at about 7 %, because of room noise and warm-up drift rather than the lock-in. Later tests (2026-11-26) gave smaller errors, about 2 % at 40 dB. The colours of **SNR OPT/INMP** in the interface follow them (green from 40 dB, yellow from 30 dB).

## Limits

- Weak absorbers gave only 10 to 20 dB: enough for trends, not for precise exponents.
- At low frequency the noise of the room dominates, and the microphone is specified only above 60 Hz.
- Every reassembly of the cell needs a new calibration.
