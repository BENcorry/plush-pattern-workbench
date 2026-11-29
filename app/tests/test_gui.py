"""GUI 冒烟测试（headless offscreen）。"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_gui_boot_and_tabs():
    from PySide6.QtWidgets import QApplication
    from app.main import MainWindow
    app = QApplication.instance() or QApplication([])
    win = MainWindow()
    assert win.tabs.count() == 4
    assert [win.tabs.tabText(i) for i in range(4)] == [
        "项目与模型", "血缘与追溯", "纸样后处理", "系统"]
    win.close()
