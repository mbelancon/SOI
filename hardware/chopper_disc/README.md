# Multi-ring chopper disc (2 / 4 / 8 / 16 apertures)

Laser-cut disc to replace the blades of the 4-wire PC fan used as mechanical chopper. Each ring has N symmetric
apertures (50 % duty cycle); move the beam to the ring you want: `f_mod = N × rev/s`.

Files: `chopper_disc.svg` / `chopper_disc.dxf` (mm, single cut layer `CORTE`, 1:1), `chopper_disc.png` (preview),
`chopper_disc.py` (parametric generator; needs `ezdxf`, plus `matplotlib` for the PNG).

## Default geometry (assumptions, to be confirmed against the real fan)
- Ø 80 mm (fits 80–92 mm fan frames; `--diameter` to change), 3 mm solid rim.
- Rings 4 mm wide with 1.5 mm webs: 2 → r 16.5–20.5, 4 → 22–26, 8 → 27.5–31.5, 16 → 33–37 mm.
- Central hole Ø 4 mm + 4 holes Ø 2.7 mm on a 6 mm radius: **placeholders**, they depend on the fan hub.
- Material: 1.5–3 mm opaque, matte black (e.g. black acrylic or painted/anodised sheet); a thicker disc adds inertia
  and weight on the fan bearing. Re-balance if the disc wobbles.
- Fixation: glue/screw to the hub after removing the blades, or to a printed adapter. Disc must be centred on the shaft.

Example: `python chopper_disc.py --diameter 85 --hub-hole 6 --mount-holes 3 --mount-circle 8`

## Centering bushing (`centering_bushing.py`)
Stacked laser-cut rings: the bore grips the fan hub, flange rings carry the disc, pilot rings pass through the disc's
centre hole and centre it. Generates `centering_bushing.svg/.dxf` and `centering_bushing_assembly.png`, and prints the
`chopper_disc.py` command with the matching centre hole. Default hub OD 30 mm is a placeholder: measure the hub.

## Hub-mounted 2/10/50 disc (`chopper_disc_50.*`)
Rotor Ø 37.5 mm (3.7-3.8 cm) fits directly in the hollow centre, no bushing.
`python chopper_disc.py --diameter 84 --counts 2 10 50 --ring-radii 22 28.5 35 --hub-hole 37.5 --kerf 0.15 --mount-holes 0 --name chopper_disc_50`
Apertures in the 50 ring are 2.2-2.45 mm wide (beam ~0.9 mm). Cut `hub_test_piece.svg/.dxf` first (holes 37.2-37.9 mm)
and pass the best fit to `--hub-hole`. `--kerf` shrinks the drawn hub hole to compensate the laser kerf.
