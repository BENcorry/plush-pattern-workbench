"""纸样质量指标（FR-22/35，AC-36/37）：自动算 + 门禁阈值。"""
from __future__ import annotations

import math
from shapely import wkt
from shapely.geometry import Polygon

THRESHOLDS = {
    "area_dist_p95": 10.0,
    "edge_error_p95": 3.0,
    "min_angle": 15.0,
    "seam_allowance_dev": 0.5,
    "notch_pair_rate": 100.0,
}


def _min_interior_angle(poly: Polygon) -> float:
    ring = list(poly.exterior.coords)
    if len(ring) < 4:
        return 180.0
    angles = []
    n = len(ring) - 1
    for i in range(n):
        p0, p1, p2 = ring[i - 1], ring[i], ring[(i + 1) % n]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        m1, m2 = math.hypot(*v1), math.hypot(*v2)
        if m1 < 1e-9 or m2 < 1e-9:
            continue
        cosang = (v1[0] * v2[0] + v1[1] * v2[1]) / (m1 * m2)
        angles.append(math.degrees(math.acos(max(-1, min(1, cosang)))))
    return min(angles) if angles else 180.0


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = math.ceil(0.95 * len(s)) - 1
    return s[max(0, idx)]


def compute_pattern_metrics(patterns: dict, area_dist_p95: float = 0.0,
                            edge_error_p95: float = 0.0,
                            notch_pair_rate: float = 100.0) -> dict:
    pieces = patterns["pieces"]
    seam = patterns["seam_mm"]
    seam_devs = []
    min_angles = []
    for piece in pieces:
        net = wkt.loads(piece["net_wkt"])
        cut = wkt.loads(piece["cut_wkt"])
        min_angles.append(_min_interior_angle(net))
        # buffer 后顶点数变化，且 mitre join 下矩形只剩 4 个角点
        # （外扩 5√2，不能代表边上的真实缝份）。
        # 正确算法：测两条边界线之间的最短距离，与顶点无关。
        from shapely.geometry import LineString
        net_boundary = LineString(list(net.exterior.coords))
        cut_boundary = LineString(list(cut.exterior.coords))
        seam_devs.append(abs(cut_boundary.distance(net_boundary) - seam))
    m = {
        "area_dist_p95": area_dist_p95,
        "edge_error_p95": edge_error_p95,
        "island_count": len(pieces),
        "min_angle": min(min_angles) if min_angles else 180.0,
        "seam_allowance_dev": p95(seam_devs),
        "notch_pair_rate": notch_pair_rate,
    }
    m["passed"] = evaluate(m)
    return m


def evaluate(metrics: dict) -> bool:
    """质量门槛：任一项超阈值即不通过（AC-37）。"""
    checks = {
        "area_dist_p95": metrics.get("area_dist_p95", 0) <= THRESHOLDS["area_dist_p95"],
        "edge_error_p95": metrics.get("edge_error_p95", 0) <= THRESHOLDS["edge_error_p95"],
        "min_angle": metrics.get("min_angle", 180) >= THRESHOLDS["min_angle"],
        "seam_allowance_dev": metrics.get("seam_allowance_dev", 0) <= THRESHOLDS["seam_allowance_dev"],
        "notch_pair_rate": metrics.get("notch_pair_rate", 100) >= THRESHOLDS["notch_pair_rate"],
    }
    return all(checks.values())
