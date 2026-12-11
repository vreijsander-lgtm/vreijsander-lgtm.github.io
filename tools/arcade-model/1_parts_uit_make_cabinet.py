import sys, struct, os
sys.path.insert(0, sys.argv[2])  # de map raspberry-arcade/cabinet
import make_cabinet as mc
out = sys.argv[1]
for name, mesh, place in mc.assembly():
    tris = mc.placed(mesh, place)
    with open(os.path.join(out, name), "wb") as f:
        f.write(b"\0"*80); f.write(struct.pack("<I", len(tris)))
        for t in tris:
            f.write(struct.pack("<3f", 0, 0, 0))
            for p in t: f.write(struct.pack("<3f", *p))
            f.write(b"\0\0")
    xs=[p[0] for t in tris for p in t]; ys=[p[1] for t in tris for p in t]; zs=[p[2] for t in tris for p in t]
    print("%-26s %6d tris  x %.0f..%.0f  y %.0f..%.0f  z %.0f..%.0f" % (name, len(tris), min(xs),max(xs),min(ys),max(ys),min(zs),max(zs)))
print("joy", mc.JOY_X, "buttons", mc.BUTTON_X, mc.BUTTON_DS, "deck", mc.FRONT_H, mc.DECK_BACK, "face", mc.FACE_TILT, mc.FACE_LEN, "screen", mc.SCREEN_W, mc.SCREEN_L, mc.SCREEN_BOTTOM, "ctrl_s", mc.CONTROL_S, "W/D", mc.WIDTH, mc.DEPTH)
