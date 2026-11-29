"""后处理（FR-31~33）：净缝线 / 裁切线双层 + notch 配对 + 毛向。"""
from __future__ import annotations

import math
from pathlib import Path

from shapely.geometry import Polygon, LineString, Point


def seam_polygon(coords: list[tuple[float, float]], seam_mm: float) -> tuple[Polygon, Polygon]:
    net = Polygon(coords)
    if not net.is_valid:
        net = net.buffer(0)
    cut = net.buffer(seam_mm, join_style=2, quad_segs=8)
    return net, cut


def make_notches(poly: Polygon, count_max: int = 12, notch_len: float = 4.0) -> list[dict]:
    """沿轮廓均匀取对位点。真实共享边配对需依赖邻接信息，此处按弧长等分。"""
    ring = list(poly.exterior.coords)
    if len(ring) < 2:
        return []
    perimeter = sum(
        math.dist(ring[i], ring[i + 1]) for i in range(len(ring) - 1))
    n = max(2, min(count_max, int(perimeter // 30)))
    notches = []
    for k in range(n):
        target = perimeter * k / n
        acc = 0.0
        for i in range(len(ring) - 1):
            p0, p1 = ring[i], ring[i + 1]
            seg = math.dist(p0, p1)
            if acc + seg >= target and seg > 1e-9:
                t = (target - acc) / seg
                px = p0[0] + t * (p1[0] - p0[0])
                py = p0[1] + t * (p1[1] - p0[1])
                dx = (p1[0] - p0[0]) / seg
                dy = (p1[1] - p0[1]) / seg
                notches.append({
                    "index": k,
                    "point": (px, py),
                    "inward": (-dy * notch_len, dx * notch_len),
                })
                break
            acc += seg
    return notches


def grain_line(poly: Polygon, angle_deg: float = 90.0) -> dict:
    """毛向双头箭头：过质心、按给定角度的线段。"""
    c = poly.centroid
    a = math.radians(angle_deg)
    length = min(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1]) * 0.5
    length = max(length, 5.0)
    dx, dy = math.cos(a) * length / 2, math.sin(a) * length / 2
    return {
        "start": (c.x - dx, c.y - dy),
        "end": (c.x + dx, c.y + dy),
        "angle_deg": angle_deg,
    }


def build_patterns(islands: dict, seam_mm: float = 5.0,
                   grain_angle: float = 90.0, notch_len: float = 4.0) -> dict:
    """把 uv_polygon.extract_polygons 的结果转为带缝份/刀口/毛向的纸样。"""
    pieces = []
    for island in islands["islands"]:
        import json
        coords = island["coords"]
        net, cut = seam_polygon(coords, seam_mm)
        notches = make_notches(cut, notch_len=notch_len)
        grain = grain_line(net, grain_angle)
        pieces.append({
            "id": island["id"],
            "net_wkt": net.wkt,
            "cut_wkt": cut.wkt,
            "notches": notches,
            "grain": grain,
            "area_net": float(net.area),
            "area_cut": float(cut.area),
        })
    return {
        "seam_mm": seam_mm,
        "grain_angle_deg": grain_angle,
        "notch_len_mm": notch_len,
        "pieces": pieces,
    }
