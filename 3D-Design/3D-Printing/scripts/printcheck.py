import sys, struct, numpy as np
raw = open(sys.argv[1], "rb").read(); n = struct.unpack("<I", raw[80:84])[0]
dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
V = np.frombuffer(raw, dt, n, 84)["v"].astype(float)
fn = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); A = np.linalg.norm(fn, axis=1) / 2
k = A > 1e-9; V, fn, A = V[k], fn[k], A[k]
lo, hi = V.min((0, 1)), V.max((0, 1)); size = hi - lo
vol = np.einsum("ij,ij->i", V[:, 0], np.cross(V[:, 1], V[:, 2])).sum() / 6000
print("size mm", size.round(1), "fits bed" if size.max() <= 250 else "TOO BIG for the 256 mm bed")
print(f"volume {vol:.1f} cm3, PLA if solid {vol * 1.24:.0f} g")
bad = (fn[:, 2] / (2 * A) < -0.72) & (V[:, :, 2].min(1) > lo[2] + 0.7)
print(f"overhang steeper than 45 deg: {A[bad].sum():.0f} mm2")
h, e = np.histogram(V[bad].mean(1)[:, 2] - lo[2], bins=8, range=(0, size[2]), weights=A[bad])
for a, b, c in zip(e, e[1:], h):
    if c > 1: print(f"  z {a:.0f}-{b:.0f} mm: {c:.0f} mm2")
