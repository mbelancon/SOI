#!/usr/bin/env python3
"""Fit test coupon: small discs with centre holes 37.2..37.9 mm (drawn size, kerf already applied by you in --kerf)."""
import ezdxf, sys
kerf = float(sys.argv[1]) if len(sys.argv) > 1 else 0.15
sizes = [37.2, 37.4, 37.5, 37.6, 37.8, 37.9]
doc = ezdxf.new("R2010"); doc.units = 4; doc.layers.add("CORTE", color=1); m = doc.modelspace()
svg = []
for i, d in enumerate(sizes):
    x = i * 48
    m.add_circle((x, 0), 22, dxfattribs={"layer": "CORTE"}); m.add_circle((x, 0), (d - kerf) / 2, dxfattribs={"layer": "CORTE"})
    svg.append(f'<circle cx="{x}" cy="0" r="22"/><circle cx="{x}" cy="0" r="{(d-kerf)/2:.3f}"/><text x="{x}" y="19" font-size="2" fill="red" text-anchor="middle">{d}</text>')
    m.add_text(str(d), height=2, dxfattribs={"layer": "CORTE", "insert": (x - 3, -20)})
doc.saveas("hub_test_piece.dxf")
open("hub_test_piece.svg", "w").write('<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="48mm" viewBox="-24 -24 %d 48"><g fill="none" stroke="red" stroke-width="0.1">%s</g></svg>' % (48*len(sizes), 48*len(sizes), "".join(svg)))
