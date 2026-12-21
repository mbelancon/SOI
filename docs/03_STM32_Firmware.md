# 3. STM32 firmware

Code: [`firmware/src/main.c`](../firmware/src/main.c), current version **2.7.1**. It uses STM32Cube (ST HAL and the ST USB Device library), not Arduino.

The firmware only generates the modulation and streams raw samples. All processing is done on the PC, so new analysis features rarely need a new firmware.

## Flashing

1. Connect the ST-Link to the board ([wiring](02_Hardware_and_Wiring.md#st-link-programmer)).
2. In a terminal, or with **Upload** in the PlatformIO extension of VS Code:

   ```bash
   cd firmware
   pio run -t upload
   ```
3. Connect the board to the PC over USB-C. A serial port appears (VID 0483, PID 5740).
4. Open the interface. **⚙ Settings → STM32** shows the firmware version and the chip.

> **Prebuilt binary.** `binarios/soi_firmware_v2.0.0.bin` can be flashed at address `0x08000000` with STM32CubeProgrammer. It works with the current interface, but it is older than the source: it has **no chopper control, no laser watchdog and no version identification**. Build from source to get them.

Firmware and interface must share the same first version number (2.x), because the USB protocol changes with it.

## Clocks

| Domain | Frequency | Source |
|---|---|---|
| Crystal | 25 MHz | WeAct board |
| CPU and timers | 84 MHz | Main PLL |
| ADC | 21 MHz | PCLK2 / 4 |
| I2S | 76.8 MHz | PLLI2S: 25 MHz / 25 × 384 / 5 |
| USB | 48 MHz | Main PLL |

The HAL leaves PLLI2SM at 0 on this chip, so the firmware writes M = 25 directly into `RCC->PLLI2SCFGR`.

## Peripherals

### Laser (TIM1, TIM4)

- **PWM:** 5 kHz on PA8, 0 to 100 % in 0.1 % steps.
- **Modulation:** 50 % square wave from the TIM4 interrupt, 0.1 to 5000 Hz. `F0` gives continuous light.
- **Resolution:** 95 ns ticks from 100 Hz up, 1 µs below. The interface reproduces the same rounding (`actual_mod_freq`).
- **PB0** repeats the modulation state.
- **At power-up:** 5 Hz, 0.4 %.
- **Watchdog:** with no valid command for 5 s, the laser power goes to 0. The interface resends the power every second, and the next `P` restores it.

Above about 1 kHz each half-period has few PWM cycles, so use PWM = 100 % there.

### Optical channel (ADC1, TIM3, DMA2)

- PA0, 12 bits, **200 kS/s**, triggered by TIM3. Sampling time: 84 cycles (4 µs).
- Bit 15 of each sample holds the laser state at that instant.
- Ring buffer of 8192 samples (41 ms). If the PC falls behind, the oldest samples are lost and the sequence number shows the gap.

If you change `ADC_RATE_HZ`, also change `RAW_FS` in the Python code.

### Microphone (I2S2, DMA1)

- I2S master, Philips format, 24 bits in a 64-bit frame, left slot only.
- **Exactly 48 kHz**, with a bit clock of 3.072 MHz.
- Ring buffer of 2048 samples (43 ms).

### Synchronization between channels

The ADC and the I2S run from the same crystal, so their rates never drift apart. When the frequency changes, the firmware starts the modulation exactly at the beginning of an audio frame and sends the number of that frame to the PC (the **modulation marker**). Both lock-ins therefore share the same phase origin, the laser rising edge.

### Chopper fan (TIM9, TIM5)

- **PWM:** 25 kHz on PA2, 0.1 % steps.
- **Tachometer:** PA1, 2 pulses per revolution.
- **Speed control:** PID every 250 ms, with a minimum duty of 5 %.

### Interrupt priorities

| Interrupt | Priority |
|---|---|
| TIM4 (laser edge) | 0 (highest) |
| DMA2 Stream0 (ADC) | 1 |
| DMA1 Stream3 (I2S) | 2 |
| USB | 3 |
| TIM5 (tachometer) | 3 |

Copying the audio buffer masks only priorities 2 and below, so the laser edge is never delayed.

## Commands (PC → STM32)

ASCII text ending in `\n`, up to 23 characters. Invalid commands are ignored.

| Command | Range | Effect |
|---|---|---|
| `F<hz>` | 0, or 0.1 to 5000 | Modulation frequency; restarts the square wave and sends a marker |
| `P<pct>` | 0 to 100 | Laser power |
| `B<0\|1>` | 0, 1 | `B1` (default): the modulation switches the laser. `B0`: the laser stays on at `P`, and only PB0, bit 15 and the marker follow `F` |
| `V<pct>` | 0 to 100 | Fan duty, open loop |
| `R<rpm>` | 0 to 20000 | Fan speed, closed loop; `R0` stops it |
| `I0` | | Asks for the identification packet |

Examples: `F137.5\n`, `P40\n`.

## USB protocol (STM32 → PC)

One byte stream over USB CDC, about 550 kB/s (the baud rate is ignored). All values are little-endian. Each packet has a 4-byte header, the data and a CRC-16/CCITT-FALSE (polynomial 0x1021, initial value 0xFFFF) of the bytes between the header and the CRC.

**Optical packet**, about 390 per second

| Bytes | Content |
|---|---|
| 0–3 | `A5 5A 4F 50` ("OP") |
| 4–7 | Index of the first sample (uint32) |
| 8–9 | N, 64 to 512 (uint16) |
| 10 … 9+2N | N words: bits 0–11 = ADC, bit 15 = laser state |
| last 2 | CRC |

**Audio packet** (780 bytes), 187.5 per second

| Bytes | Content |
|---|---|
| 0–3 | `A5 5A 49 32` ("I2") |
| 4–7 | Index of the first sample (uint32) |
| 8–9 | N = 256 (uint16) |
| 10 … 9+3N | Signed 24-bit samples |
| last 2 | CRC |

**Modulation marker** (10 bytes), at every start of the modulation

| Bytes | Content |
|---|---|
| 0–3 | `A5 5A 4D 4B` ("MK") |
| 4–7 | Audio sample at the rising edge (uint32) |
| 8–9 | CRC |

**Fan status** (13 bytes), 4 per second after the first `V` or `R`

| Bytes | Content |
|---|---|
| 0–3 | `A5 5A 46 4E` ("FN") |
| 4–5 | Measured rpm (uint16) |
| 6–7 | Duty, tenths of % (uint16) |
| 8–9 | Target rpm (uint16) |
| 10 | 0 = open loop, 1 = closed loop |
| 11–12 | CRC |

**Identification** (27 bytes), answer to `I0`

| Bytes | Content |
|---|---|
| 0–3 | `A5 5A 49 44` ("ID") |
| 4–6 | Firmware version |
| 7–8 | Chip model, DEV_ID (0x423 = F401xB/C, 0x431 = F411) |
| 9–10 | Chip revision |
| 11–12 | Flash size, KB |
| 13–24 | Unique chip ID |
| 25–26 | CRC |

When the port is closed on the PC, the firmware discards the data and keeps running.
