# Test procedure

A quick check after installing or changing the interface or the firmware. Note any loss, freeze or odd value.

**Without the board**

1. Run `python interface/soi_controller.py`. After about 2 s the status bar shows **SIMULATION (no STM32)**.
2. Open each tab. Both lock-ins should be running.
3. In the Photoacoustics tab, run a short sweep (10 points, 100 to 1000 Hz). A CSV and a PNG appear in `Medidas/`.
4. Open the sweep with **Open sweep…** and fit a power law.
5. Close and reopen the interface: the sweep fields keep their values, and the laser is back at 0.4 %.

**With the board**

1. The status bar shows the STM32 connected, and **⚙ Settings → STM32** shows the firmware version.
2. Leave it running for 5 minutes: no *USB losses* in the OPT101 tab.
3. Change **Oversampling** from 16x to 1x and 64x: the lock-in amplitude stays the same.
4. At a fixed frequency, the phase of the microphone lock-in is stable.
5. With the laser on, close the interface: the laser turns off within 5 s (firmware 2.6.0 or newer).
6. Repeat a sweep of a known sample and compare it with an older one using **Compare with…**.

**Window size.** `python docs/tests/check_window_size.py` checks that the window fits a 1366×768 screen with any combination of open sections.
