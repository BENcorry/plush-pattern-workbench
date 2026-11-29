"""网格校验（FR-10 / AC-10/11）：封闭流形、非流形边、零面积面。"""
from __future__ import annotations

from pathlib import Path


def check_mesh(path: Path) -> dict:
    import trimesh

    mesh = trimesh.load(str(path), force="mesh", process=False)
    if not isinstance(mesh, trimesh.Trimesh):
        raise ValueError("文件不是单一网格（可能含多个对象或场景）")

    nonmanifold = 0
    try:
        nonmanifold = len(mesh.nonmanifold_edges)
    except Exception:
        pass
    boundary = 0
    try:
        boundary = len(mesh.boundary_edges)
    except Exception:
        pass

    zero_area = 0
    try:
        areas = mesh.area_faces
        zero_area = int((areas < 1e-12).sum())
    except Exception:
        pass

    watertight = bool(mesh.is_watertight)
    errors = []
    if not watertight:
        errors.append(f"网格不封闭：边界边 {boundary} 条")
    if nonmanifold:
        errors.append(f"非流形边 {nonmanifold} 条")
    if zero_area:
        errors.append(f"零面积面 {zero_area} 个")

    return {
        "vertex_count": int(len(mesh.vertices)),
        "face_count": int(len(mesh.faces)),
        "watertight": watertight,
        "nonmanifold_edges": int(nonmanifold),
        "boundary_edges": int(boundary),
        "zero_area_faces": zero_area,
        "bounds": mesh.bounds.tolist(),
        "errors": errors,
        "valid": not errors,
    }
