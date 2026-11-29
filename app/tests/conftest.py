import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest
from app.core.db import init_db


@pytest.fixture
def root(tmp_path):
    return tmp_path


@pytest.fixture
def conn(root):
    c = init_db(root)
    yield c
    c.close()


@pytest.fixture
def obj_sphere(root):
    """封闭球体 OBJ（合法网格）。"""
    import trimesh
    mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
    p = root / "sphere.obj"
    mesh.export(str(p))
    return p


@pytest.fixture
def obj_open(root):
    """开口网格（非法）。"""
    import trimesh
    mesh = trimesh.creation.icosphere(subdivisions=1, radius=1.0)
    mesh = mesh.copy()
    mesh.faces = mesh.faces[1:-1]  # 删面制造开口
    p = root / "open.obj"
    mesh.export(str(p))
    return p
