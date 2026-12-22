# 6. Performance and applications of the optical channel

The OPT101 channel can also be used alone, to follow light in time. This page gives its limits and estimates three applications: **thermal lens**, **thermal mirror** and **luminescence decay**.

> These are design estimates from the firmware and datasheet values, not validated measurements. Before publishing results, check the system response with a sample of known time constant.

## Time response

| Stage | Limit |
|---|---|
| ADC | 200 kS/s: one sample every 5 µs, with no jitter |
| Oversampling | Each point averages OSR × 5 µs (80 µs with the default OSR 16) |
| OPT101 with 1 MΩ | 14 kHz bandwidth, about 28 µs rise time |
| Laser PWM | Below 100 %, the light carries a 200 µs ripple (5 kHz) |

**Intensity scale:** with the 1 MΩ resistor, one ADC step (0.8 mV) is about 1.8 nW at 650 nm, and the 2.0 V maximum is about 4.4 µW.

## Measuring a time constant

**In time (Average mode of the OPT101 tab).** The interface averages up to 1000 pulses and fits one or two exponentials.

| Time constant τ | With OSR 16 |
|---|---|
| 0.5 ms to 1 s | Direct measurement |
| 0.1 to 0.5 ms | Possible: use a smaller OSR and skip the first 0.1 to 0.2 ms after the edge |
| Below 0.1 ms | Too fast for this mode |

- Use **PWM = 100 %**, to avoid the ripple.
- Choose f ≤ 1/(10τ), so that the decay ends within the half-period.
- Prefer a period that is a multiple of the point spacing (e.g. 25, 50 or 125 Hz with OSR 16). The edge then falls on the same point in every pulse.
- Measure the laser alone first, to know the response of the whole chain.

**In frequency (lock-in sweep).** For a first-order process, tan φ = 2πfτ. With modulation up to 5 kHz, this could reach τ of a few tens of µs (30 µs gives φ ≈ 43° at 5 kHz). It has not been validated yet.

## Thermal lens

The characteristic time is t_c = w²/(4D), where w is the beam radius in the sample and D the thermal diffusivity.

| Sample | D (10⁻⁷ m²/s) | w = 50 µm | w = 100 µm | w = 200 µm |
|---|---|---|---|---|
| Water | 1.4 | 4.5 ms | 18 ms | 71 ms |
| Ethanol | 0.9 | 7 ms | 28 ms | 110 ms |
| PMMA | 1.1 | 6 ms | 23 ms | 90 ms |
| Optical glass | 4–6 | 1–1.6 ms | 4–6 ms | 17–25 ms |

**Measurable.** Use 1 to 20 Hz. The laser of the SOI is the excitation beam, and the OPT101 reads the centre of the probe beam behind a pinhole. The [Thermal Lens tab](04_Interface.md#thermal-lens-tab) measures and fits the transient. It also has a single-beam setup, in which the SOI laser is the probe too; there the signal rises faster and the best frequency is higher.

## Thermal mirror

The same t_c applies, with D of the opaque or surface-absorbing sample.

| Sample | D (m²/s) | w = 100 µm | w = 500 µm |
|---|---|---|---|
| Glasses and polymers | 1–6 × 10⁻⁷ | 4–25 ms | 0.1–0.6 s |
| Silicon | 8.8 × 10⁻⁵ | 28 µs | 0.7 ms |
| Aluminium | 9.7 × 10⁻⁵ | 26 µs | 0.6 ms |

**Measurable for glasses and polymers.** For metals and semiconductors, use a beam of 0.5 mm or more.

## Luminescence decay

The laser excites the sample, a filter blocks the laser light, and the decay is read while the laser is off.

| Emitter | Lifetime | Wavelength | Measurable? |
|---|---|---|---|
| Eu³⁺ | 0.5–2 ms | 612 nm | Yes |
| Tb³⁺ | 1–3 ms | 545 nm | Yes |
| Cr³⁺ (ruby) | 3 ms | 694 nm | Yes |
| Mn²⁺ | 1–20 ms | 500–650 nm | Yes |
| Yb³⁺ | 0.5–2 ms | 980 nm | Yes, with less sensitivity |
| Nd³⁺ | 0.1–0.4 ms | 880, 1064 nm | At the limit |
| Er³⁺ | 2–10 ms | 1530 nm | No: beyond silicon |
| Dyes, quantum dots | ns | Visible | No: too fast |

**Works for lifetimes from about 0.2 ms to 1 s, up to about 1000 nm.** Signals of a few nW need many averages, or a larger feedback resistor on the OPT101, which reduces its bandwidth. Below about 30 µs a faster detector would be needed.
