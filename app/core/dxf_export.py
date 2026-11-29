"""DXF 分层导出（FR-33 / AC-33）：SEWLINE / CUTLINE / GRAINLINE / NOTCHES / LABELS。"""
from __future__ import annotations

from pathlib import Path

import ezdxf
from shapely import wkt
from shapely.geometry import LineString


LAYERS = {
    "SEWLINE": 5,     # 蓝
    "CUTLINE": 7,     # 白/黑
    "GRAINLINE": 3,   # 绿
    "NOTCHES": 1,     # 红
    "LABELS": 2,      # 黄
}


def export_dxf(patterns: dict, out_path: Path) -> Path:
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4  # 毫米
    doc.header["$MEASUREMENT"] = 1
    for name, color in LAYERS.items():
        doc.layers.new(name=name, dxfattribs={"color": color})
    msp = doc.modelspace()

    for piece in patterns["pieces"]:
        net = wkt.loads(piece["net_wkt"])
        cut = wkt.loads(piece["cut_wkt"])
        msp.add_lwpolyline(list(net.exterior.coords), close=True, dxfattribs={"layer": "SEWLINE"})
        msp.add_lwpolyline(list(cut.exterior.coords), close=True, dxfattribs={"layer": "CUTLINE"})

        grain = piece["grain"]
        msp.add_line(grain["start"], grain["end"], dxfattribs={"layer": "GRAINLINE"})
        cx = (grain["start"][0] + grain["end"][0]) / 2
        cy = (grain["start"][1] + grain["end"][1]) / 2
        msp.add_text(piece["id"], dxfattribs={"layer": "LABELS", "height": 3.0}).set_placement((cx, cy + 6))

        for notch in piece["notches"]:
            px, py = notch["point"]
            ix, iy = notch["inward"]
            msp.add_line((px, py), (px + ix, py + iy), dxfattribs={"layer": "NOTCHES"})

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))
    return out_path
