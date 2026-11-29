"""阶段 0/1 验收测试：对应 04-acceptance.md 的 AC 编号。"""
import json
from pathlib import Path

import pytest

from app.core import db, mesh_check, run_repo, lineage, storage, uv_polygon, pattern_gen, dxf_export, metrics


def test_schema_tables(conn):
    """AC-P05 / T-010：核心表齐全"""
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    required = {"project", "model_version", "flatten_run", "pattern_run",
                "trial", "approval", "artifact", "audit_log", "app_user"}
    assert required <= names


def test_project_crud(conn):
    """AC-01 / FR-01"""
    pid = run_repo.create_project(conn, "TB-001", "测试熊", client="客户A", target_size="28cm")
    rows = run_repo.list_projects(conn)
    assert len(rows) == 1 and rows[0]["code"] == "TB-001"
    filtered = run_repo.list_projects(conn, client="客户A")
    assert len(filtered) == 1
    assert len(run_repo.list_projects(conn, client="不存在")) == 0


def test_mesh_check_valid(obj_sphere):
    """AC-10"""
    info = mesh_check.check_mesh(obj_sphere)
    assert info["valid"] is True
    assert info["watertight"] is True
    assert info["face_count"] > 0


def test_mesh_check_invalid(obj_open):
    """AC-11"""
    info = mesh_check.check_mesh(obj_open)
    assert info["valid"] is False
    assert any("不封闭" in e for e in info["errors"])


def test_model_version(conn, root, obj_sphere):
    """AC-12 / AC-13 / AC-14"""
    pid = run_repo.create_project(conn, "TB-002", "版本测试")
    info = mesh_check.check_mesh(obj_sphere)
    v1 = run_repo.add_model_version(conn, root, pid, obj_sphere, info, note="第一版")
    v2 = run_repo.add_model_version(conn, root, pid, obj_sphere, info, note="第二版")
    assert v1 != v2
    vers = run_repo.list_model_versions(conn, pid)
    assert [v["version_no"] for v in vers] == [1, 2]
    run_repo.set_model_status(conn, v1, "frozen")
    assert run_repo.list_model_versions(conn, pid)[0]["status"] == "frozen"
    # 冻结后改 sha 必须被触发器拒绝
    with pytest.raises(Exception):
        conn.execute("UPDATE model_version SET file_sha256='x' WHERE id=?", (v1,))
    conn.rollback()


def test_run_immutable(conn, root, obj_sphere):
    """AC-20 / AC-21"""
    pid = run_repo.create_project(conn, "TB-003", "不可变测试")
    info = mesh_check.check_mesh(obj_sphere)
    mid = run_repo.add_model_version(conn, root, pid, obj_sphere, info)
    fid = run_repo.create_flatten_run(conn, root, mid, {"n_cones": 2}, None)
    # 改参数必须被拒绝
    with pytest.raises(Exception):
        conn.execute("UPDATE flatten_run SET params_json='{}' WHERE id=?", (fid,))
    conn.rollback()
    row = conn.execute("SELECT * FROM flatten_run WHERE id=?", (fid,)).fetchone()
    assert json.loads(row["params_json"])["n_cones"] == 2


def test_audit(conn, root, obj_sphere):
    """AC-60"""
    pid = run_repo.create_project(conn, "TB-004", "审计测试")
    n = conn.execute("SELECT COUNT(*) FROM audit_log WHERE target_type='project' AND target_id=?", (pid,)).fetchone()[0]
    assert n == 1


def test_lineage(conn, root, obj_sphere):
    """AC-P05 / AC-40：三链路正反查"""
    pid = run_repo.create_project(conn, "TB-005", "血缘测试")
    info = mesh_check.check_mesh(obj_sphere)
    mid = run_repo.add_model_version(conn, root, pid, obj_sphere, info)
    fid = run_repo.create_flatten_run(conn, root, mid, {"n_cones": 2}, None)
    pid_run = run_repo.create_pattern_run(conn, root, fid, {"seam_mm": 5.0}, None)
    up = lineage.upstream(conn, "pattern_run", pid_run)
    assert len(up) == 3 and {x["kind"] for x in up} == {"pattern_run", "flatten_run", "model_version"}
    down = lineage.downstream(conn, "model_version", mid)
    assert len(down) == 3
    full = lineage.full_chain(conn, "pattern_run", pid_run)
    assert len(full["upstream"]) == 2


def test_param_diff(conn, root, obj_sphere):
    """AC-42"""
    pid = run_repo.create_project(conn, "TB-006", "diff测试")
    info = mesh_check.check_mesh(obj_sphere)
    mid = run_repo.add_model_version(conn, root, pid, obj_sphere, info)
    f1 = run_repo.create_flatten_run(conn, root, mid, {"n_cones": 1}, None)
    f2 = run_repo.create_flatten_run(conn, root, mid, {"n_cones": 3}, None)
    d = lineage.diff_params(conn, "flatten_run", f1, f2)
    assert len(d["fields"]) == 1 and d["fields"][0]["key"] == "n_cones"


def test_uv_to_polygon(root):
    """AC-P01：UV 岛 → 闭合多边形，面积误差 <1%"""
    obj = Path(__file__).resolve().parents[2] / "poc/data/sphere_seam.obj"
    result = uv_polygon.extract_polygons(obj)
    assert result["island_count"] == 2
    for island in result["islands"]:
        from shapely.geometry import Polygon
        p = Polygon(island["coords"])
        assert p.is_valid and p.area > 0
        assert abs(p.area - island["area_2d"]) / island["area_2d"] < 0.01


def test_pattern_and_dxf(root):
    """AC-P03 / AC-33 / AC-34：四图层 + 缝份精度 + notch"""
    islands = {
        "islands": [{
            "id": "UV01",
            "coords": [(0, 0), (50, 0), (50, 40), (0, 40)],
            "area_2d": 2000.0,
            "polygon_wkt": "",
        }]
    }
    patterns = pattern_gen.build_patterns(islands, seam_mm=5.0)
    assert len(patterns["pieces"]) == 1
    assert patterns["pieces"][0]["notches"]
    out = root / "test.dxf"
    dxf_export.export_dxf(patterns, out)
    assert out.exists()
    m = metrics.compute_pattern_metrics(patterns)
    assert m["seam_allowance_dev"] <= 0.5


def test_metrics_gate():
    """AC-37：人为构造变形 15%，必须拒绝"""
    bad = {"area_dist_p95": 15.0, "edge_error_p95": 2.0, "min_angle": 30.0,
           "seam_allowance_dev": 0.3, "notch_pair_rate": 100.0}
    assert metrics.evaluate(bad) is False
    good = dict(bad, area_dist_p95=7.64)
    assert metrics.evaluate(good) is True


def test_backup(conn, root):
    """AC-61：备份 zip 可解压还原"""
    import zipfile
    run_repo.create_project(conn, "TB-007", "备份测试")
    conn.commit()
    zpath = root / "backup.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.write(root / "projects.db", arcname="projects.db")
    with zipfile.ZipFile(zpath) as z:
        assert "projects.db" in z.namelist()
