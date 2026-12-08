#!/usr/bin/env python3
"""Centering bushing for the chopper disc, as stacked laser-cut rings (SVG + DXF, mm) + assembly PNG.

Stack, bottom to top, all rings with the same bore (hub OD + clearance), glued together:
  flange rings (N_FL)  : OD = 2*(mount_r+3), with the disc mounting holes; the disc sits on top of them
  pilot rings  (N_PI)  : OD = disc centre hole - 0.1; pass through the disc hole -> centres the disc
The bore grips the fan hub from outside (press/slip fit). Cut the disc with --hub-hole = pilot OD (printed below).
Usage: python centering_bushing.py --hub-od 30 --thickness 3 [--wall 2.5 --clearance 0.1 --flange-layers 1 --pilot-layers 1 ...]
"""
import argparse, math, os
import ezdxf

def geometry(a):
    bore = a.hub_od + a.clearance
    pilot_od = bore + 2 * a.wall
    disc_hole = pilot_od + 0.1                 # sliding fit in the disc
    mount_r = pilot_od / 2 + a.screw_d / 2 + 2.0
    flange_od = 2 * (mount_r + a.screw_d / 2 + 2.0)
    return bore, pilot_od - 0.0, disc_hole, mount_r, flange_od

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hub-od", type=float, default=30.0, help="OUTER diameter of the fan hub (mm) - PLACEHOLDER, measure it")
    p.add_argument("--hub-height", type=float, default=8.0, help="usable hub height to grip (mm)")
    p.add_argument("--thickness", type=float, default=3.0, help="sheet thickness (mm)")
    p.add_argument("--clearance", type=float, default=0.1, help="bore clearance over hub OD (mm); laser kerf ~0.1-0.2 already removes material")
    p.add_argument("--wall", type=float, default=2.5)
    p.add_argument("--screw-d", type=float, default=2.7)
    p.add_argument("--mount-holes", type=int, default=4)
    p.add_argument("--flange-layers", type=int, default=1)
    p.add_argument("--pilot-layers", type=int, default=1)
    p.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    a = p.parse_args()
    bore, pilot_od, disc_hole, mr, fl_od = geometry(a)
    # a hub taller than the stack is fine; a shorter hub: add layers
    n_total = a.flange_layers + a.pilot_layers
    if n_total * a.thickness < min(a.hub_height, 6):
        print("note: stack is thinner than the hub grip; consider more layers")
    doc = ezdxf.new("R2010"); doc.units = 4
    doc.layers.add("CORTE", color=1)
    msp = doc.modelspace()
    dx = 0.0; svg = []; pitch = fl_od + 4
    def ring(cx, od, holes):
        msp.add_circle((cx, 0), od / 2, dxfattribs={"layer": "CORTE"})
        msp.add_circle((cx, 0), bore / 2, dxfattribs={"layer": "CORTE"})
        svg.append(f'<circle cx="{cx:.3f}" cy="0" r="{od/2:.3f}"/><circle cx="{cx:.3f}" cy="0" r="{bore/2:.3f}"/>')
        if holes:
            for k in range(a.mount_holes):
                t = 2 * math.pi * k / a.mount_holes
                x, y = cx + mr * math.cos(t), mr * math.sin(t)
                msp.add_circle((x, y), a.screw_d / 2, dxfattribs={"layer": "CORTE"})
                svg.append(f'<circle cx="{x:.3f}" cy="{-y:.3f}" r="{a.screw_d/2:.3f}"/>')
    items = [(fl_od, True)] * a.flange_layers + [(pilot_od - 0.1, False)] * a.pilot_layers
    for i, (od, h) in enumerate(items):
        ring(i * pitch, od, h)
    W = len(items) * pitch; H = fl_od + 4
    open(os.path.join(a.out, "centering_bushing.svg"), "w").write(
        f'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{W:g}mm" height="{H:g}mm" '
        f'viewBox="{-fl_od/2-2:g} {-H/2:g} {W:g} {H:g}"><g fill="none" stroke="#ff0000" stroke-width="0.1">'
        + "".join(svg) + "</g></svg>\n")
    doc.saveas(os.path.join(a.out, "centering_bushing.dxf"))
    # assembly cross-section
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    t = a.thickness; disc_t = 1.5
    fig, ax = plt.subplots(figsize=(8, 5.5), dpi=150)
    hub_h = max(a.hub_height, n_total * t) + 4
    for s in (-1, 1):   # hub (grey), both halves of the section
        x0 = bore / 2 if s > 0 else -bore / 2 - 6
        ax.add_patch(Rectangle((x0, -hub_h), 6, hub_h + n_total * t, fc="#bbbbbb", ec="k", lw=0.6)) if False else None
    ax.add_patch(Rectangle((-a.hub_od / 2 - 0.0, -hub_h), a.hub_od, hub_h + n_total * t - 0.0, fc="#cfcfcf", ec="k", lw=0.8))
    z = 0
    for i, (od, h) in enumerate(items):
        for s in (-1, 1):
            x0 = s * bore / 2 if s > 0 else -od / 2
            ax.add_patch(Rectangle((bore / 2, z) if s > 0 else (-od / 2, z), (od - bore) / 2, t, fc="#e8b04a", ec="k", lw=0.8))
        z += t
    zfl = a.flange_layers * t
    for s in (-1, 1):
        x0 = disc_hole / 2 if s > 0 else -fl_od / 2 - 0  # disc sits on the flange
    R = fl_od / 2 + 12
    ax.add_patch(Rectangle((disc_hole / 2, zfl), R - disc_hole / 2, disc_t, fc="#333", ec="k"))
    ax.add_patch(Rectangle((-R, zfl), R - disc_hole / 2, disc_t, fc="#333", ec="k"))
    ax.text(R - 1, zfl + 2.2, "disc (1.5-3 mm)", ha="right", fontsize=8)
    ax.annotate("pilot rings: pass through the\ndisc hole -> centre it", (pilot_od / 2 - .6, zfl + disc_t + 0.5), (R * .25, zfl + 9), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.annotate("flange rings: carry the disc,\nscrew holes on r=%.1f mm" % mr, (fl_od / 2 - 0.5, zfl / 2), (R * .25, -hub_h * .35), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.annotate("fan hub (blades removed)\nbore = hub OD + %.1f mm" % a.clearance, (-a.hub_od / 2 + 1, -hub_h * .6), (-R, -hub_h * .9), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.set_xlim(-R - 2, R + 2); ax.set_ylim(-hub_h - 3, n_total * t + 14); ax.set_aspect("equal")
    ax.set_title(f"Centering bushing (cross-section, mm): hub OD {a.hub_od:g}, pilot OD {pilot_od-0.1:g}, disc hole {disc_hole:g}", fontsize=9)
    fig.savefig(os.path.join(a.out, "centering_bushing_assembly.png")); plt.close(fig)
    print(f"bore {bore:.2f}  pilot OD {pilot_od-0.1:.2f}  DISC CENTRE HOLE {disc_hole:.2f}  flange OD {fl_od:.1f}  mount circle r {mr:.1f}")
    print(f"regenerate the disc:  python chopper_disc.py --hub-hole {disc_hole:.2f} --mount-holes {a.mount_holes} --mount-circle {mr:.2f} --mount-d {a.screw_d}")
main()
