# 2. Hardware and wiring

![System connections: Black Pill, INMP441, OPT101, laser driver, chopper fan, supplies and USB](images/system_wiring_en.png)

The dashed parts at the laser input are recommended but not installed in the prototype. Vector versions, in English and Portuguese, are in [`docs/images`](images/) (`system_wiring_*`).

## Pins

| Pin | Function | Connected to |
|---|---|---|
| **PA0** | Analog input | OPT101 output |
| **PA8** | Laser PWM, 5 kHz | Laser driver input, through **1 kΩ** |
| **PB12** | I2S WS | INMP441 WS |
| **PB13** | I2S clock | INMP441 SCK |
| **PB15** | I2S data | INMP441 SD |
| **PA2** | Fan PWM, 25 kHz | Chopper fan PWM, through 330 Ω |
| **PA1** | Tachometer input | Chopper fan tachometer, with 10 kΩ to 3.3 V |
| **PB0** | Laser state (1 = on) | Oscilloscope trigger, optional. Never connect a fan here |
| PA13, PA14 | SWDIO, SWCLK | ST-Link |

All signals are **3.3 V**, and all grounds must be connected together. Use the pin names above: the Arduino-style names "D12/D13/D15" are other pins.

## INMP441

| INMP441 | Black Pill |
|---|---|
| VDD | 3V3 |
| GND | GND |
| SCK | PB13 |
| WS | PB12 |
| SD | PB15 |
| L/R | **GND** |

- Keep the wires short: the clock runs at 3.072 MHz. If CRC errors appear in the INMP441 tab, shorten them or improve the ground.
- With L/R on 3V3 the interface receives only zeros.

## OPT101

| OPT101 (DIP-8) | Connection |
|---|---|
| Pin 1 (V+) | 3V3 |
| Pins 3 and 8 | GND |
| Pins 4 and 5 | Joined, to use the internal 1 MΩ resistor |
| Pin 5 (output) | **PA0** |

Powered from 3.3 V, the output stops at about 2.0 V, which is safe for the ADC.

> ⚠ **With 5 V the output can reach about 3.7 V and destroy the STM32,** because PA0 does not tolerate 5 V. If you use 5 V, put 1 kΩ in series between the OPT101 and PA0 and a BAT54 Schottky diode from PA0 to 3.3 V. Then select 5 V in the interface ([OPT101 supply](04_Interface.md#opt101-supply)).

## Laser

PA8 carries the 5 kHz PWM that sets the power, switched on and off at the modulation frequency. It is only a logic signal, so it always needs a driver.

> ⚠ **Never connect PA8 directly to the TTL/PWM input of a laser module.** Two drivers were damaged this way. These inputs have an internal pull-up above 3.3 V and send noise back into the pin.

- **Required:** 1 kΩ in series between PA8 and the module input, and a common ground.
- **Recommended:** a 5 kΩ pull-down and a 1 to 10 nF capacitor at the module input. The pull-down keeps the laser off while the STM32 starts.
- Power the STM32 before the laser.
- If the interface closes or stops responding, the firmware turns the laser off after 5 s (firmware 2.6.0 or newer).

## Chopper fan

A 4-wire PC fan turns a [slotted disc](../hardware/chopper_disc/) in the beam. The light frequency is **f = rpm × N / 60**, where N is the number of apertures.

| Fan wire | Connection |
|---|---|
| PWM (usually blue) | PA2, through 330 Ω |
| Tachometer (usually green) | PA1, with 10 kΩ to **3.3 V** |
| +12 V (usually yellow) | Its own 12 V supply |
| GND (usually black) | Supply ground, joined to the Black Pill GND |

- ⚠ Never pull the tachometer up to 12 V. Check that this wire stays below 5 V, since some fans have an internal pull-up.
- Power the STM32 before the 12 V, or the fan runs at full speed until the board starts.
- The OPT101 must see the light **after** the disc.
- Wire colours vary between manufacturers: check the fan's datasheet.

## ST-Link programmer

| ST-Link | Black Pill |
|---|---|
| SWDIO | DIO |
| SWCLK | CLK |
| GND | GND |
| 3.3V | 3V3, only if the board is not on USB |
