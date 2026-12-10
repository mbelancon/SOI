# Chopper disc, 84 mm, rings of 2 / 10 / 50 apertures

Laser-cut disc for the PC-fan mechanical chopper (rotor Ø 37.5 mm). Each ring has N symmetric apertures (50 % duty);
move the beam to the ring you want: `f_mod = N × rev/s` (2 → 33–193 Hz, 10 → 167–967 Hz, 50 → 833–4833 Hz at 1000–5800 rpm).

Files: `chopper_disc_84.svg` / `.dxf` (mm, 1:1, single cut layer `CORTE`), `chopper_disc_84.png` (preview),
`chopper_disc.py` (parametric generator; needs `ezdxf`, plus `matplotlib` for the PNG).

Geometry: Ø 84 mm, 3 mm rim; rings 4 mm wide at r = 22–26 (2), 28.5–32.5 (10), 35–39 mm (50), 2.5 mm webs.
The 50-ring apertures are 2.2–2.45 mm wide (beam ~0.9 mm). The centre is solid, with a Ø 1.5 mm alignment pilot hole and
3 mounting holes Ø 3 mm in a triangle on a 12 mm radius (`--mount-circle`, `--mount-d`).

Regenerate:
`python chopper_disc.py --diameter 84 --counts 2 10 50 --ring-radii 22 28.5 35 --hub-hole 1.5 --mount-holes 3 --mount-circle 12 --mount-d 3 --kerf 0.1 --name chopper_disc_84`
(`--kerf` shrinks the drawn centre/mounting holes to compensate the laser kerf.)
