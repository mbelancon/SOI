<img src="docs/images/soi_icone.png" alt="SOI icon" width="96" align="right">

# SOI Controller

**SOI is a portable, open photoacoustic spectrometer with a built-in lock-in.** A small microcontroller board modulates the light and reads two sensors at the same time, and the PC does the lock-in detection in software. No external lock-in amplifier is needed.

- The **STM32 Black Pill** modulates the laser, or spins a mechanical chopper.
- The **OPT101** photodiode measures the light, sampled at 200 kS/s.
- The **INMP441** digital microphone measures the photoacoustic signal at 48 kS/s, 24 bits.
- The **Python interface** runs the lock-in on both channels, frequency and power sweeps, microphone calibration, model fits and unattended series, and saves everything as CSV and PNG.

Both channels share one crystal, so amplitude and phase can be compared directly.

![Interface, OPT101 tab (simulated mode)](docs/images/interface_opt101.png)

## Quick start

**Try it without hardware.** Without a board connected, the interface runs on simulated signals.

- **Windows:** download `SOI_Controller_vX.Y.Z.exe` from the [latest Release](https://github.com/mbelancon/SOI/releases/latest) and run it. Python is not needed.
- **Windows or Linux, from source** (Python 3.10 or newer):

  ```bash
  pip install -r requirements.txt
  python interface/soi_controller.py
  ```

The interface opens in Portuguese on a Portuguese system and in English otherwise.

**With the hardware:**

1. Wire the board and sensors: [Hardware and wiring](docs/02_Hardware_and_Wiring.md).
2. Build and flash the firmware with PlatformIO and an ST-Link: [Firmware](docs/03_STM32_Firmware.md#flashing).

   ```bash
   cd firmware
   pio run -t upload
   ```
3. Connect the board over USB-C and open the interface. It finds the port by itself.
4. Calibrate the microphone with two metal samples: [Calibration](docs/07_Calibration.md).
5. Measure in the **Photoacoustics** tab. The files go to the `Medidas/` folder, next to the script or the executable.

> ⚠ Never connect PA8 directly to a laser module. Use a 1 kΩ series resistor, as shown in [Hardware and wiring](docs/02_Hardware_and_Wiring.md#laser). Wear eye protection suited to your laser.

## Connections

![System connections](docs/images/system_wiring_en.png)

The light can be modulated in three ways: by the STM32 switching the laser (**Laser**), by a PC fan with a slotted disc driven by the STM32 (**Chopper**), or by any other device (**External**).

## Documentation

| Document | Contents |
|---|---|
| [1. Materials](docs/01_Materials.md) | What you need |
| [2. Hardware and wiring](docs/02_Hardware_and_Wiring.md) | Pins, sensors, laser and chopper fan |
| [3. Firmware](docs/03_STM32_Firmware.md) | Flashing, timing, USB protocol and commands |
| [4. Interface](docs/04_Interface.md) | Every tab, sweep settings, files and command line |
| [5. Components](docs/05_Components.md) | Why the STM32, OPT101 and INMP441 |
| [6. Performance and applications](docs/06_Performance_and_Applications.md) | Time resolution; thermal lens, thermal mirror and luminescence |
| [7. Calibration](docs/07_Calibration.md) | Two-sample microphone calibration |
| [8. Measurement examples](docs/08_Measurement_Examples.md) | Real data: metals, a surface film and noise limits |

## Repository

| Folder | Contents |
|---|---|
| `interface/` | Python interface; run `soi_controller.py` |
| `firmware/` | STM32 firmware (PlatformIO, STM32Cube) |
| `binarios/` | Prebuilt firmware 2.0.0 (older than the source: see [Firmware](docs/03_STM32_Firmware.md#flashing)) |
| `hardware/` | Chopper disc drawings |
| `examples/` | Measured data and the script that makes the figures |
| `docs/` | Documentation |
| `packaging/` | Windows executable build |

Changes are listed in [CHANGELOG.md](CHANGELOG.md). Interface and firmware have separate version numbers and must share the same first number (2.x).

## License

GPL-3.0. See [LICENSE](LICENSE).

---

<img src="docs/images/logo_lctm.png" alt="LCTM logo" height="120">

Developed at LCTM (Laboratório de Ciência e Tecnologia de Materiais, Materials Science and Technology Laboratory).
