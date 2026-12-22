# 1. Materials

## Hardware

| Item | Notes |
|---|---|
| **WeAct Black Pill, STM32F401CCU6** | With the **25 MHz** crystal, which the firmware assumes. An F411 board has the same pins, but the project is configured for the F401. |
| **ST-Link V2** (or clone) | To flash the firmware. |
| **USB-C data cable** | A charge-only cable does not work. |
| **OPT101** | Photodiode with amplifier. Powered from 3.3 V. |
| **INMP441 module** | I2S MEMS microphone. Powered from 3.3 V. |
| **Laser with driver** | Needs a TTL/PWM input. The SOI prototype uses 532 nm. |
| **Resistor, 1 kΩ** | In series with the laser input. **Required.** |
| **Photoacoustic cell** | Holds the sample, the window and the microphone (see below). |
| **Two calibration samples** | Two metals with different thermal diffusivity, e.g. aluminium and stainless steel. See [Calibration](07_Calibration.md). |

**For the mechanical chopper (optional):** a 4-wire PC fan with its 12 V supply, one 330 Ω and one 10 kΩ resistor, and a [slotted disc](../hardware/chopper_disc/).

**Optional:** an oscilloscope, to watch the laser state on PB0.

### Current cell (V2)

- Sample chamber: Ø 5 mm × 16 mm.
- Channel to the microphone: Ø 1 mm × 8 mm.
- Window: 1 mm glass slide. Seals: silicone sheet.
- Pressure-equalization hole closed during measurements.

## Software

| Item | Use |
|---|---|
| Windows 10/11 or Linux (used on Ubuntu) | Runs the interface. No serial driver is needed. |
| x86-64-v2 CPU | Intel since 2009 or AMD since 2011. |
| Python 3.10 or newer, with the packages in [`requirements.txt`](../requirements.txt) | Not needed for the Windows executable. |
| [PlatformIO](https://platformio.org/) (VS Code extension or command line) | Builds and flashes the firmware. |

On Linux, your user needs access to the serial port. On Ubuntu, run the command below once, then log out and back in:

```bash
sudo usermod -aG dialout $USER
```
