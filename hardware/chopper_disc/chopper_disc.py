#!/usr/bin/env python3
"""Parametric multi-ring chopper disc for laser cutting (SVG + DXF in mm, PNG preview).

Rings of 2, 4, 8 and 16 symmetric apertures (50 % duty cycle), one ring per radius, so the
modulation frequency is chosen by moving the beam to a ring: f_mod = apertures x rev/s.

Usage:  python chopper_disc.py [--diameter 80] [--hub-hole 4] [--mount-holes 4 --mount-circle 6 --mount-d 2.7]
                               [--ring-width 4] [--margin 3] [--counts 2 4 8 16] [--out .] [--name chopper_disc]
Needs: ezdxf, matplotlib (PNG only).  Everything below is a cut-through (single layer "CORTE").
Geometry: ring k has N_k open sectors, each spanning 180/N_k degrees, between radii r_in..r_out.
The ring with the most apertures is outermost (largest arc length per aperture).
"""
import argparse, math, os

def build(diameter=80.0, ring_width=4.0, margin=3.0, counts=(2, 4, 8, 16), gap=1.5,
          hub_hole=4.0, mount_holes=4, mount_circle=6.0, mount_d=2.7, inner_radii=None):
    R = diameter / 2
    n = len(counts)
    rings = []   # (N, r_in, r_out), outermost = last count
    pitch = ring_width + gap
    for i, N in enumerate(sorted(counts)):
        r_out = R - margin - (n - 1 - i) * pitch
        rings.append((N, r_out - ring_width, r_out))
    if inner_radii:   # explicit inner radius per ring (same order as sorted counts)
        rings = [(N, ri, ri + ring_width) for N, ri in zip(sorted(counts), inner_radii)]
        assert rings[-1][2] <= R - 1, "outermost ring leaves no rim: raise diameter"
    inner = rings[0][1]
    assert inner > hub_hole / 2 + 2 and (mount_holes == 0 or inner > mount_circle + mount_d / 2 + 2), "hub/mount holes collide with the innermost ring: raise diameter or lower mount circle"
    circles = [(0, 0, hub_hole / 2)]
    for k in range(mount_holes):
        a = 2 * math.pi * k / mount_holes
        circles.append((mount_circle * math.cos(a), mount_circle * math.sin(a), mount_d / 2))
    slots = []   # (r_in, r_out, a0, a1) radians, CCW
    for N, ri, ro in rings:
        step = 2 * math.pi / N
        for k in range(N):
            slots.append((ri, ro, k * step, k * step + step / 2))
    return R, rings, circles, slots

def pt(r, a):
    return r * math.cos(a), r * math.sin(a)

def write_dxf(path, R, circles, slots):
    import ezdxf
    doc = ezdxf.new("R2010", setup=True)
    doc.units = 4  # mm
    doc.layers.add("CORTE", color=1)
    msp = doc.modelspace()
    for ri, ro, a0, a1 in slots:
        b = math.tan((a1 - a0) / 4)
        msp.add_lwpolyline([(*pt(ro, a0), 0, 0, b), (*pt(ro, a1), 0, 0, 0),
                            (*pt(ri, a1), 0, 0, -b), (*pt(ri, a0), 0, 0, 0)],
                           format="xyseb", close=True, dxfattribs={"layer": "CORTE"})
    for x, y, r in circles:
        msp.add_circle((x, y), r, dxfattribs={"layer": "CORTE"})
    msp.add_circle((0, 0), R, dxfattribs={"layer": "CORTE"})  # outline last
    doc.saveas(path)

def write_svg(path, R, circles, slots):
    m = 2.0
    S = 2 * R + 2 * m
    f = lambda x, y: f"{x - 0 :.4f},{-y:.4f}"
    d = []
    for ri, ro, a0, a1 in slots:
        large = 1 if (a1 - a0) > math.pi else 0
        d.append(f"M{f(*pt(ro, a0))} A{ro:.4f},{ro:.4f} 0 {large} 0 {f(*pt(ro, a1))} "
                 f"L{f(*pt(ri, a1))} A{ri:.4f},{ri:.4f} 0 {large} 1 {f(*pt(ri, a0))} Z")
    el = [f'<circle cx="{x:.4f}" cy="{-y:.4f}" r="{r:.4f}"/>' for x, y, r in circles]
    el.append(f'<circle cx="0" cy="0" r="{R:.4f}"/>')
    el.append(f'<path d="{" ".join(d)}"/>')
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{S:g}mm" height="{S:g}mm" '
           f'viewBox="{-S/2:g} {-S/2:g} {S:g} {S:g}">\n'
           f'<g fill="none" stroke="#ff0000" stroke-width="0.1">\n' + "\n".join(el) + "\n</g>\n</svg>\n")
    open(path, "w").write(svg)

def write_png(path, R, rings, circles, slots):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, Wedge
    fig, ax = plt.subplots(figsize=(7, 7), dpi=150)
    ax.add_patch(Circle((0, 0), R, fc="#d9d9d9", ec="k", lw=1))
    for ri, ro, a0, a1 in slots:
        ax.add_patch(Wedge((0, 0), ro, math.degrees(a0), math.degrees(a1), width=ro - ri, fc="white", ec="k", lw=0.6))
    for x, y, r in circles:
        ax.add_patch(Circle((x, y), r, fc="white", ec="k", lw=0.6))
    for N, ri, ro in rings:
        ax.text((ri + ro) / 2, -1.2, f"{N}", fontsize=7, ha="center", va="top", color="C3")
    ax.set_xlim(-R - 3, R + 3); ax.set_ylim(-R - 6, R + 3); ax.set_aspect("equal")
    ax.set_xlabel("mm")
    ax.set_title(f"Chopper disc Ø{2*R:g} mm — rings " + "/".join(str(r[0]) for r in rings) +
                 f" apertures (radius {rings[0][1]:g}–{rings[-1][2]:g} mm)", fontsize=9)
    fig.savefig(path); plt.close(fig)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--diameter", type=float, default=80.0)
    p.add_argument("--ring-width", type=float, default=4.0, help="radial width of each aperture ring (mm)")
    p.add_argument("--gap", type=float, default=1.5, help="solid radial web between rings (mm)")
    p.add_argument("--margin", type=float, default=3.0, help="solid rim outside the outer ring (mm)")
    p.add_argument("--counts", type=int, nargs="+", default=[2, 4, 8, 16])
    p.add_argument("--hub-hole", type=float, default=4.0, help="central hole diameter (mm)")
    p.add_argument("--mount-holes", type=int, default=4)
    p.add_argument("--mount-circle", type=float, default=6.0, help="radius of the mounting-hole circle (mm)")
    p.add_argument("--mount-d", type=float, default=2.7, help="mounting hole diameter (mm)")
    p.add_argument("--ring-radii", type=float, nargs="+", help="inner radius of each ring, ascending counts (mm)")
    p.add_argument("--kerf", type=float, default=0.0, help="laser kerf (mm): hub/mount holes are drawn this much smaller, outline/slots unchanged")
    p.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    p.add_argument("--name", default="chopper_disc")
    a = p.parse_args()
    R, rings, circles, slots = build(a.diameter, a.ring_width, a.margin, a.counts, a.gap,
                                     a.hub_hole - a.kerf, a.mount_holes, a.mount_circle, a.mount_d - a.kerf, a.ring_radii)
    base = os.path.join(a.out, a.name)
    write_dxf(base + ".dxf", R, circles, slots)
    write_svg(base + ".svg", R, circles, slots)
    write_png(base + ".png", R, rings, circles, slots)
    for N, ri, ro in rings:
        print(f"{N:>2} apertures: r = {ri:.1f}..{ro:.1f} mm (centre {(ri+ro)/2:.1f} mm); "
              f"f_mod = {N} x rev/s (e.g. {N*50} Hz at 50 rev/s = 3000 rpm)")
