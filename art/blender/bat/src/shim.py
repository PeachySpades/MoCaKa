# numpy/OpenVDB stand-ins for the two scipy/skimage calls the sculpt study uses
import numpy as np
def gaussian_filter(a, sigma):
    a = np.asarray(a, np.float32); r = max(1, int(round(3 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float32); k = np.exp(-0.5 * (x / sigma) ** 2); k /= k.sum()
    out = a
    for ax in range(a.ndim):
        pad = [(0, 0)] * a.ndim; pad[ax] = (r, r)
        p = np.pad(out, pad, mode='symmetric'); acc = np.zeros_like(out)
        n = out.shape[ax]
        for i, w in enumerate(k):
            sl = [slice(None)] * a.ndim; sl[ax] = slice(i, i + n); acc += w * p[tuple(sl)]
        out = acc
    return out
def marching_cubes(d, level=0.0, spacing=(1.0, 1.0, 1.0)):
    import openvdb as vdb
    g = vdb.FloatGrid(1.0); g.copyFromArray(np.ascontiguousarray(d, np.float32)); g.transform = vdb.createLinearTransform(voxelSize=float(spacing[0]))
    pts, tris, quads = g.convertToPolygons(isovalue=float(level), adaptivity=0.0)
    f = np.concatenate([tris.reshape(-1, 3), quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]) if len(quads) else tris
    return pts.astype(np.float64), f.astype(np.int64), None, None
