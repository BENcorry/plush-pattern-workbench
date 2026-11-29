"""POC-1 / T-030：从带 UV(vt) 的 OBJ 还原每个 UV 岛的闭合裁片轮廓。

算法：
1. 解析 v / vt / f，把每个面映射为 vt 索引三元组
2. 以 vt 点为节点、面边为边建图，连通分量 = UV 岛
3. 统计边频次，出现 1 次的为岛边界
4. 边界边首尾相接成环 → shapely Polygon
"""
from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon


def parse_obj_uv(path: Path) -> tuple[list[tuple[float, float]], list[tuple[int, int, int]]]:
    """返回 (uv 坐标列表索引从0, 每面的 vt 索引三元组列表)。"""
    uvs: list[tuple[float, float]] = []
    faces: list[tuple[int, int, int]] = []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "vt":
                uvs.append((float(parts[1]), float(parts[2])))
            elif parts[0] == "f":
                vts = []
                for token in parts[1:]:
                    seg = token.split("/")
                    if len(seg) < 2 or not seg[1]:
                        raise ValueError(f"面缺少 vt 索引: {line}")
                    vts.append(int(seg[1]) - 1)  # OBJ 1-based
                if len(vts) != 3:
                    raise ValueError(f"仅支持三角面: {line}")
                faces.append((vts[0], vts[1], vts[2]))
    return uvs, faces


def _islands(faces: list[tuple[int, int, int]]) -> list[set[int]]:
    adj: dict[int, set[int]] = defaultdict(set)
    for a, b, c in faces:
        for u, v in ((a, b), (b, c), (c, a)):
            adj[u].add(v)
            adj[v].add(u)
    seen: set[int] = set()
    result: list[set[int]] = []
    for start in adj:
        if start in seen:
            continue
        queue = deque([start])
        seen.add(start)
        comp: set[int] = set()
        while queue:
            node = queue.popleft()
            comp.add(node)
            for nb in adj[node]:
                if nb not in seen:
                    seen.add(nb)
                    queue.append(nb)
        result.append(comp)
    return result


def _boundary_loop(comp: set[int], faces: list[tuple[int, int, int]]) -> list[int]:
    edge_count: dict[tuple[int, int], int] = defaultdict(int)
    for a, b, c in faces:
        if a not in comp:
            continue
        for u, v in ((a, b), (b, c), (c, a)):
            key = (min(u, v), max(u, v))
            edge_count[key] += 1
    boundary = [e for e, n in edge_count.items() if n == 1]
    if not boundary:
        return []
    adjacency: dict[int, list[int]] = defaultdict(list)
    for u, v in boundary:
        adjacency[u].append(v)
        adjacency[v].append(u)
    if any(len(nbs) != 2 for nbs in adjacency.values()):
        raise ValueError("边界存在非二度节点，UV 岛可能自交或含孔洞，无法简单成环")
    start = min(adjacency)
    loop = [start]
    prev, cur = -1, start
    while True:
        nxts = [n for n in adjacency[cur] if n != prev]
        if not nxts:
            break
        nxt = nxts[0]
        if nxt == start:
            break
        loop.append(nxt)
        prev, cur = cur, nxt
        if len(loop) > len(adjacency) + 1:
            raise ValueError("边界环异常，可能存在多个不连通边界")
    return loop


def extract_polygons(path: Path, scale: float = 10.0) -> dict:
    """返回 islands: [{id, vertex_count, area_2d, area_3d, polygon_wkt}]。

    scale: UV 坐标 (0..1) → 毫米的比例，默认 10（UV 1.0 = 100mm）。
    """
    uvs, faces = parse_obj_uv(path)
    islands = _islands(faces)
    out = []
    for i, comp in enumerate(sorted(islands, key=lambda s: -len(s))):
        loop = _boundary_loop(comp, faces)
        if len(loop) < 3:
            continue
        coords = [(uvs[n][0] * scale, uvs[n][1] * scale) for n in loop]
        poly = Polygon(coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        out.append({
            "id": f"UV{i+1:02d}",
            "vertex_count": len(loop),
            "area_2d": float(poly.area),
            "polygon_wkt": poly.wkt,
            "coords": coords,
        })
    return {
        "source": str(path),
        "scale_mm_per_uv": scale,
        "island_count": len(out),
        "islands": out,
    }
