# 5. Components

Why SOI uses these three parts. The sensor values are typical datasheet figures.

## STM32F401 Black Pill

A microcontroller runs a single program with predictable timing, which a PC cannot do. This one modulates the light and samples both sensors in step, and leaves the numerical work to the PC. What matters here:

- **ADC with timer and DMA:** samples are taken at 200 kS/s with no jitter and no load on the processor. The ADC itself goes up to 2.4 MS/s.
- **I2S input with its own PLL:** reads the digital microphone at exactly 48 kS/s, 24 bits.
- **One crystal for everything:** both channels share the same time base, so their phases can be compared.
- **Timers:** laser PWM, modulation from 0.1 to 5000 Hz, and the chopper fan.
- **Native USB:** carries both raw streams (about 550 kB/s) with no converter.

## OPT101: light reference

A 2.29 × 2.29 mm photodiode and its amplifier in one package, which avoids the noise picked up by the wire between them.

| Property | Value |
|---|---|
| Nonlinearity | ±0.01 % of full scale |
| Bandwidth | 14 kHz with the internal 1 MΩ resistor |
| Responsivity | 0.45 A/W at 650 nm (0.45 V/µW) |
| Spectral range | About 300 to 1100 nm |
| Supply | 2.7 to 36 V, 120 µA |

Its output is proportional to the light power, so dividing the microphone signal by it removes variations of the laser.

## INMP441: photoacoustic signal

A MEMS microphone with amplifier and converter in the same package. The output is already digital, so the wires to the board pick up no analog noise.

| Property | Value |
|---|---|
| Signal-to-noise ratio | 61 dBA |
| Sensitivity | −26 dBFS at 94 dB SPL, ±1 dB |
| Maximum level | 120 dB SPL |
| Response | About 60 Hz to 15 kHz |
| Supply | 1.8 to 3.3 V, 1.4 mA |

It also works below 60 Hz, with falling sensitivity. The [two-sample calibration](07_Calibration.md) corrects the response of the microphone and the cell together.
