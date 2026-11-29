"""毛绒打版工作台 — PySide6 桌面入口。
运行：.venv/bin/python app/main.py
"""
from __future__ import annotations

import sys
import json
import zipfile
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QTreeWidget, QTreeWidgetItem, QPushButton, QLineEdit, QFormLayout, QLabel,
    QTableWidget, QTableWidgetItem, QTextEdit, QFileDialog, QMessageBox,
    QTabWidget, QComboBox, QSpinBox, QDoubleSpinBox, QDialog, QDialogButtonBox,
    QHeaderView, QGroupBox,
)
from PySide6.QtCore import Qt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import db, run_repo, lineage, mesh_check, uv_polygon, pattern_gen, dxf_export, metrics
from app.core.audit import log

DATA_ROOT = ROOT / "data"


class NewProjectDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("新建款号")
        form = QFormLayout(self)
        self.code = QLineEdit()
        self.name = QLineEdit()
        self.client = QLineEdit()
        self.size = QLineEdit()
        self.note = QLineEdit()
        form.addRow("编号", self.code)
        form.addRow("名称", self.name)
        form.addRow("客户", self.client)
        form.addRow("目标尺寸", self.size)
        form.addRow("备注", self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("毛绒打版工作台 v0.1 — 本地记录层")
        self.resize(1200, 760)
        self.conn = db.init_db(DATA_ROOT)
        self.current_project = None
        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        tabs = QTabWidget()
        self.setCentralWidget(tabs)
        tabs.addTab(self._project_page(), "项目与模型")
        tabs.addTab(self._lineage_page(), "血缘与追溯")
        tabs.addTab(self._pattern_page(), "纸样后处理")
        tabs.addTab(self._system_page(), "系统")
        self.tabs = tabs

    # ---------- 项目与模型 ----------
    def _project_page(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        left = QVBoxLayout()
        self.proj_tree = QTreeWidget()
        self.proj_tree.setHeaderLabels(["款号 / 模型版本", "状态"])
        self.proj_tree.itemClicked.connect(self.on_proj_clicked)
        left.addWidget(self.proj_tree)
        btn_new = QPushButton("新建款号")
        btn_new.clicked.connect(self.new_project)
        left.addWidget(btn_new)
        btn_import = QPushButton("导入 OBJ 为新版本")
        btn_import.clicked.connect(self.import_model)
        left.addWidget(btn_import)
        lw = QWidget(); lw.setLayout(left)
        lw.setMaximumWidth(360)

        right = QVBoxLayout()
        self.model_table = QTableWidget()
        self.model_table.setColumnCount(8)
        self.model_table.setHorizontalHeaderLabels(
            ["版本", "顶点", "面", "流形", "非流形边", "指纹", "状态", "备注"])
        self.model_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        right.addWidget(self.model_table)
        hb = QHBoxLayout()
        b_freeze = QPushButton("冻结选中版本")
        b_freeze.clicked.connect(self.freeze_model)
        b_flat = QPushButton("登记为展平 Run")
        b_flat.clicked.connect(self.add_flatten_run)
        hb.addWidget(b_freeze); hb.addWidget(b_flat)
        right.addLayout(hb)
        self.info = QTextEdit(); self.info.setReadOnly(True); self.info.setMaximumHeight(130)
        right.addWidget(self.info)
        rw = QWidget(); rw.setLayout(right)

        sp = QSplitter(); sp.addWidget(lw); sp.addWidget(rw); sp.setStretchFactor(1, 3)
        outer.addWidget(sp)
        return w

    def on_proj_clicked(self, item, col):
        data = item.data(0, Qt.UserRole)
        if data and data[0] == "project":
            self.current_project = data[1]
            self.refresh_models()

    def new_project(self):
        dlg = NewProjectDialog(self)
        if dlg.exec():
            try:
                run_repo.create_project(
                    self.conn, dlg.code.text(), dlg.name.text(),
                    dlg.client.text(), dlg.size.text(), dlg.note.text())
                self.refresh_all()
            except Exception as e:
                QMessageBox.warning(self, "失败", str(e))

    def import_model(self):
        if not self.current_project:
            QMessageBox.information(self, "提示", "请先选择款号")
            return
        path, _ = QFileDialog.getOpenFileName(self, "选择 OBJ/STL", "", "*.obj *.stl")
        if not path:
            return
        try:
            info = mesh_check.check_mesh(Path(path))
        except Exception as e:
            QMessageBox.warning(self, "解析失败", str(e))
            return
        if not info["valid"]:
            QMessageBox.warning(self, "网格不合规", "；".join(info["errors"]))
            return
        run_repo.add_model_version(self.conn, DATA_ROOT, self.current_project,
                                   Path(path), info, note=f"导入 {Path(path).name}")
        self.refresh_all()
        QMessageBox.information(self, "成功", "模型版本已入库")

    def freeze_model(self):
        row = self.model_table.currentRow()
        if row < 0:
            return
        mid = int(self.model_table.item(row, 0).data(Qt.UserRole))
        run_repo.set_model_status(self.conn, mid, "frozen")
        self.refresh_models()

    def add_flatten_run(self):
        row = self.model_table.currentRow()
        if row < 0:
            return
        mid = int(self.model_table.item(row, 0).data(Qt.UserRole))
        fid = run_repo.create_flatten_run(self.conn, DATA_ROOT, mid,
                                          {"backend": "manual_gui", "n_cones": 0}, None)
        self.info.setPlainText(f"已登记展平 Run: #{fid}（手工导入模式，待补 UV 文件）")
        self.refresh_all()

    def refresh_all(self):
        self.refresh_projects()
        self.refresh_models()
        self.refresh_lineage()

    def refresh_projects(self):
        self.proj_tree.clear()
        for p in run_repo.list_projects(self.conn):
            it = QTreeWidgetItem([f"{p['code']} {p['name']}", p["status"]])
            it.setData(0, Qt.UserRole, ("project", p["id"]))
            self.proj_tree.addTopLevelItem(it)

    def refresh_models(self):
        self.model_table.setRowCount(0)
        if not self.current_project:
            return
        for m in run_repo.list_model_versions(self.conn, self.current_project):
            r = self.model_table.rowCount()
            self.model_table.insertRow(r)
            vals = [f"v{m['version_no']}", m["vertex_count"], m["face_count"],
                    "是" if m["watertight"] else "否", m["nonmanifold_edges"],
                    m["file_sha256"][:10], m["status"], m["note"] or ""]
            for c, v in enumerate(vals):
                cell = QTableWidgetItem(str(v))
                if c == 0:
                    cell.setData(Qt.UserRole, m["id"])
                self.model_table.setItem(r, c, cell)

    # ---------- 血缘 ----------
    def _lineage_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        h = QHBoxLayout()
        self.lineage_type = QComboBox()
        self.lineage_type.addItems(["pattern_run", "flatten_run", "model_version"])
        self.lineage_id = QSpinBox(); self.lineage_id.setMinimum(1); self.lineage_id.setMaximum(999999)
        b = QPushButton("查询血缘"); b.clicked.connect(self.refresh_lineage)
        h.addWidget(QLabel("类型")); h.addWidget(self.lineage_type)
        h.addWidget(QLabel("ID")); h.addWidget(self.lineage_id)
        h.addWidget(b); h.addStretch()
        lay.addLayout(h)
        self.lineage_text = QTextEdit(); self.lineage_text.setReadOnly(True)
        lay.addWidget(self.lineage_text)
        return w

    def refresh_lineage(self):
        table = self.lineage_type.currentText()
        rid = self.lineage_id.value()
        try:
            up = lineage.upstream(self.conn, table, rid)
            down = lineage.downstream(self.conn, table, rid)
            lines = [f"当前: {table} #{rid}", "", "【上游】"]
            lines += [f"  {'  '*n['depth']}└ {n['kind']} #{n['id']}" for n in up]
            lines += ["", "【下游】"]
            lines += [f"  {'  '*n['depth']}└ {n['kind']} #{n['id']}" for n in down]
            lines += ["", "【详情】"]
            cur = lineage._detail(self.conn, table, rid)
            lines.append(json.dumps(cur, ensure_ascii=False, indent=2, default=str) if cur else "不存在")
            self.lineage_text.setPlainText("\n".join(lines))
        except Exception as e:
            self.lineage_text.setPlainText(f"查询失败: {e}")

    # ---------- 纸样 ----------
    def _pattern_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        fg = QGroupBox("纸样参数"); f = QFormLayout(fg)
        self.seam = QDoubleSpinBox(); self.seam.setRange(0.1, 30); self.seam.setValue(5.0)
        self.grain = QSpinBox(); self.grain.setRange(0, 180); self.grain.setValue(90)
        self.notch = QDoubleSpinBox(); self.notch.setRange(1, 20); self.notch.setValue(4.0)
        f.addRow("缝份 (mm)", self.seam)
        f.addRow("毛向角度 (°)", self.grain)
        f.addRow("刀口长度 (mm)", self.notch)
        lay.addWidget(fg)
        h = QHBoxLayout()
        b1 = QPushButton("从演示 UV 生成纸样"); b1.clicked.connect(self.gen_pattern)
        b2 = QPushButton("导出 DXF"); b2.clicked.connect(self.export_dxf)
        h.addWidget(b1); h.addWidget(b2); h.addStretch()
        lay.addLayout(h)
        self.pattern_out = QTextEdit(); self.pattern_out.setReadOnly(True)
        lay.addWidget(self.pattern_out)
        self._patterns = None
        return w

    def gen_pattern(self):
        obj = ROOT / "poc/data/sphere_seam.obj"
        if not obj.exists():
            QMessageBox.warning(self, "失败", "缺少演示 OBJ")
            return
        islands = uv_polygon.extract_polygons(obj)
        pats = pattern_gen.build_patterns(islands, seam_mm=self.seam.value(),
                                          grain_angle=self.grain.value(),
                                          notch_len=self.notch.value())
        m = metrics.compute_pattern_metrics(pats)
        self._patterns = pats
        self.pattern_out.setPlainText(
            f"岛数: {len(pats['pieces'])}\n"
            + "\n".join(f"  {p['id']}: 净缝面积 {p['area_net']:.2f} mm², 刀口 {len(p['notches'])} 个"
                        for p in pats["pieces"])
            + f"\n指标: {json.dumps(m, ensure_ascii=False, indent=2)}"
            + f"\n门禁: {'通过' if m['passed'] else '不通过（禁止定版）'}")

    def export_dxf(self):
        if not self._patterns:
            QMessageBox.information(self, "提示", "请先生成纸样")
            return
        path, _ = QFileDialog.getSaveFileName(self, "保存 DXF", "", "*.dxf")
        if not path:
            return
        dxf_export.export_dxf(self._patterns, Path(path))
        QMessageBox.information(self, "成功", f"已导出 {path}")

    # ---------- 系统 ----------
    def _system_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        b1 = QPushButton("一键备份数据目录为 zip")
        b1.clicked.connect(self.backup)
        b2 = QPushButton("查看审计日志")
        b2.clicked.connect(self.show_audit)
        self.sys_text = QTextEdit(); self.sys_text.setReadOnly(True)
        lay.addWidget(b1); lay.addWidget(b2); lay.addWidget(self.sys_text)
        return w

    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "备份到", "", "*.zip")
        if not path:
            return
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in DATA_ROOT.rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(DATA_ROOT.parent))
        QMessageBox.information(self, "成功", f"备份完成: {path}")

    def show_audit(self):
        rows = self.conn.execute(
            "SELECT actor,action,target_type,target_id,created_at FROM audit_log "
            "ORDER BY id DESC LIMIT 100").fetchall()
        self.sys_text.setPlainText("\n".join(
            f"{r['created_at']} | {r['actor']} | {r['action']} | {r['target_type']}#{r['target_id']}"
            for r in rows))


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
