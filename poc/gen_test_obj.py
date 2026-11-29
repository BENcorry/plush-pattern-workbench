"""生成 POC-1 用的球体 + 两条缝线 OBJ（带 vt 分岛）。"""
from pathlib import Path

import numpy as np
import trimesh

OUT = Path(__file__).parent / "data/sphere_seam.obj"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    verts = np.asarray(mesh.vertices)
    faces = np.asarray(mesh.faces)

    # UV 按 x 符号分到两个岛：左岛 u∈[0,0.45]，右岛 u∈[0.55,1]
    # 用球面经纬度映射后平移，使左右两半各自紧凑
    uv_per_vertex = []
    for v in verts:
        u = 0.5 + np.arctan2(v[2], v[0]) / (2 * np.pi)
        vv = 0.5 + np.arcsin(np.clip(v[1], -1, 1)) / np.pi
        if u < 0.5:
            u = 0.05 + u * 0.8
        else:
            u = 0.55 + (u - 0.5) * 0.8
        uv_per_vertex.append((u, vv))

    # 按面中心 x 归属半球；同顶点同半球共享 vt，形成 2 个连通岛
    lines = ["# sphere with two UV islands for POC-1"]
    for v in verts:
        lines.append(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}")
    vt_cache = {}
    vt_list = []
    def get_vt(vi, side):
        key = (int(vi), side)
        if key not in vt_cache:
            u, vv = uv_per_vertex[vi]
            if side == 0:
                u = min(u, 0.48)
            else:
                u = max(u, 0.52)
            vt_cache[key] = len(vt_list) + 1
            vt_list.append((u, vv))
        return vt_cache[key]
    face_vts = []
    for f in faces:
        cx = sum(verts[vi][0] for vi in f) / 3
        side = 0 if cx < 0 else 1
        face_vts.append(tuple(get_vt(vi, side) for vi in f))
    for u, vv in vt_list:
        lines.append(f"vt {u:.6f} {vv:.6f}")
    for (f, vt) in zip(faces, face_vts):
        lines.append(f"f {f[0]+1}/{vt[0]} {f[1]+1}/{vt[1]} {f[2]+1}/{vt[2]}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written {OUT}  verts={len(verts)} faces={len(faces)}")


if __name__ == "__main__":
    main()
