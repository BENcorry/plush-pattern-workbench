# Windows 环境验证操作手册

日期：2026-11-29 · 适用：阶段 0/1 代码（macOS 已验证 14 项，以下为必须在 Windows 补验的项目）

---

## 0. 前置准备（一次性，约 30 分钟）

### 0.1 把代码搬到 Windows

复制整个工作区到 Windows，**排除以下目录**（体积大且与 Windows 不兼容）：

```
排除：.venv/          （macOS 编译的虚拟环境，必须重建）
排除：.testtmp/       （测试临时目录）
排除：.pytest_cache/
保留：app/  docs/  poc/  requirements.lock  data/
```

### 0.2 建 Windows 虚拟环境

在 Windows 打开 PowerShell，进入复制后的目录：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
```

若 `Activate.ps1` 被执行策略拦截，先运行：
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 0.3 确认基础可用

```powershell
.\.venv\Scripts\python.exe -m pytest app/tests/ -v --basetemp=.testtmp/win
```

预期：14 passed。若失败，先解决再继续下面各项。

### 0.4 下载 BFF Windows 包

到 `https://github.com/GeometryCollective/boundary-first-flattening/releases` 下载 Windows 版本（GUI，通常名为 `windows-v*.zip`），解压到 `tools/bff/`，记住 `BFF.exe` 的完整路径。

---

## W-01 · BFF GUI 展平路径（AC-P02）

**目的**：确认在 Windows 上能实际执行展平，产出带 UV 的 OBJ。

**步骤**：
1. 打开 `tools/bff/BFF.exe`。
2. `File > Open` 载入 `poc/data/sphere_seam.obj`。
3. 确认展平视图显示 2 个 UV 岛；切到 distortion 视图看热力图。
4. 尝试放置 1 个 cone（菜单里有 cone 工具），观察面积变形是否下降。
5. `File > Export` 导出为 `poc/out/sphere_uv.obj`。
6. 用文本编辑器打开导出文件，搜索 `vt ` 开头的行，确认存在。

**预期**：导出 OBJ 含 `vt` 行；UV 岛数量与模型一致。

**失败处理**：
- 若 GUI 无法启动：记录错误弹窗截图，转 W-02 走 CLI 路线。
- 若导出无 `vt`：说明导出选项未勾选 UV，检查导出对话框。

**记录到 VERIFICATION.md**：`AC-P02 | GUI 导出成功 / CLI 编译成功 / confmap 兜底 | 实际路径`

---

## W-02 · BFF CLI 编译（T-004，可选但推荐）

**目的**：实现一键展平，不必手工开 GUI。

**步骤**：
1. 安装 Visual Studio 2022 Community，勾选 "Desktop development with C++"。
2. 按 BFF 仓库 `README.md` 的 Windows 构建说明，用 CMake + vcpkg 安装 SuiteSparse / OpenBLAS。
3. 编译生成 `bff-command-line.exe`。
4. 命令行测试：
   ```powershell
   .\tools\bff\bff-command-line.exe poc\data\sphere_seam.obj poc\out\sphere_uv_cli.obj
   ```
5. 检查输出 OBJ 是否有 `vt` 行。

**预期**：命令行返回成功，输出 OBJ 含 UV 坐标。

**失败处理**：官方明确说 Windows 编译"相当费劲"。**编译失败不算阻塞**——走 W-01 的 GUI 路径即可，或在 `flatten_backend.py` 里改用 confmap（纯 Python，`pip install confmap`）。

**记录**：明确最终选择哪条路径（CLI / GUI / confmap），写进 `00-feasibility-check.md`。

---

## W-03 · PyInstaller onedir 打包（AC-P04 / T-060）

**目的**：打出可在无 Python 环境机器上运行的程序目录。

**步骤**：
1. 安装打包工具：
   ```powershell
   pip install pyinstaller
   ```
2. 在项目根目录创建 `build.spec`（内容见下方）。
3. 执行打包：
   ```powershell
   .\.venv\Scripts\pyinstaller.exe build.spec --noconfirm
   ```
4. 检查 `dist/毛绒打版工作台/` 目录存在，且有 `毛绒打版工作台.exe`。

**build.spec 内容**：
```python
# -*- mode: python ; coding: utf-8 -*-
block_cipher = None
a = Analysis(
    ['app/main.py'],
    pathex=['.'],
    binaries=[],
    datas=[('app/core/schema.sql', 'app/core'),
           ('poc/data/sphere_seam.obj', 'poc/data')],
    hiddenimports=['shapely', 'ezdxf', 'trimesh', 'numpy', 'PySide6'],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[],
    win_no_prefer_redirects=False, win_private_assemblies=False,
    cipher=block_cipher, noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True,
          name='毛绒打版工作台', debug=False, bootloader_ignore_signals=False,
          strip=False, upx=True, console=False)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=True,
               name='毛绒打版工作台')
```

**预期**：`dist/毛绒打版工作台/` 可独立启动。

**失败处理**：
- `ModuleNotFoundError`：把缺失模块加进 `hiddenimports`。
- Qt 插件缺失：运行 `windeployqt dist/毛绒打版工作台/毛绒打版工作台.exe`。

---

## W-04 · 干净机启动（AC-61a）

**目的**：确认在无 Python、无 Qt 的 Windows 上能启动。

**步骤**：
1. 把 `dist/毛绒打版工作台/` 整个目录复制到一台**未装 Python** 的 Windows 电脑。
2. 双击 `毛绒打版工作台.exe`。
3. 依次点击 4 个页签；在「纸样后处理」页点"从演示 UV 生成纸样"。
4. 确认显示 2 片纸样和指标。

**预期**：无报错弹窗，4 页签正常，纸样生成成功。

**失败处理**：记录弹窗截图和 Windows 版本，回到 W-03 补依赖。

---

## W-05 · CAD 打开 DXF 实测（AC-33 / AC-34）

**目的**：用真实 CAD 软件验证图层、坐标、缝份精度，而不只是程序自检。

**步骤**：
1. 安装免费 CAD：LibreCAD（https://librecad.org/）或中望 CAD。
2. 在软件「纸样后处理」页生成纸样，点"导出 DXF"，保存到 `poc/out/test.dxf`。
3. 用 CAD 打开该文件。
4. 检查图层列表，应看到：`SEWLINE` / `CUTLINE` / `GRAINLINE` / `NOTCHES` / `LABELS`。
5. 用 CAD 的测量工具，在直边处测 CUTLINE 到 SEWLINE 的距离，应为设定值（默认 5mm）。
6. 检查坐标单位：`$INSUNITS` 应为毫米；量一个 50×40mm 的矩形，实测应一致。

**预期**：5 图层齐全；直边缝份 5±0.5mm；尺寸 1:1。

**失败处理**：若图层缺失，检查 `dxf_export.py` 的 `LAYERS` 字典；若尺寸不对，检查 DXF 头 `$INSUNITS`。

**记录**：实际测得的缝份值、矩形尺寸、CAD 软件名和版本。

---

## W-06 · 1:1 PDF 打印实测（AC-35）

**前置**：此功能属阶段 2（T-033），当前代码尚未实现 PDF 导出。**需先实现后再验证**。

**临时替代验证**（现在就能做）：
1. 用 LibreCAD 打开 `poc/out/test.dxf`。
2. 打印设置选 "1:1" / "100%"，不要勾"适应页面"。
3. 用 A4 纸打印，打印图上应有一个 100mm 校准框（若 DXF 未含校准框，用 CAD 画一个 100mm 正方形一起打印）。
4. 用钢尺量打印出的正方形边长。

**预期**：100±1mm。

**失败处理**：若缩放不对，检查打印机驱动的"缩放"选项，确认设为"无"。

**记录**：实测毫米数、打印机型号、是否启用适应页面。

---

## W-07 · 性能压测（AC-38）

**目的**：验证 1000 款 / 10 万 Run 规模下查询 < 2 秒。

**步骤**：
1. 生成测试数据（在 PowerShell 执行）：
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import sqlite3, os
   os.makedirs('perftest', exist_ok=True)
   c = sqlite3.connect('perftest/perf.db')
   c.executescript(open('app/core/schema.sql', encoding='utf-8').read())
   for i in range(1000):
       c.execute('INSERT INTO project(code,name,client,target_size,status,created_at) VALUES(?,?,?,?,?,?)',
                 (f'P{i:04d}',f'玩偶{i}','客户','28cm','active','2026-11-29'))
   for i in range(100000):
       c.execute('INSERT INTO flatten_run(model_version_id,params_json,input_sha256,status,author,created_at) VALUES(?,?,?,?,?,?)',
                 (i%1000+1,'{\"n_cones\":2}','abc','draft','tester','2026-11-29'))
   c.commit(); c.close()
   print('generated')
   "
   ```
2. 测查询耗时：
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import sqlite3, time
   c = sqlite3.connect('perftest/perf.db')
   t=time.time(); r=c.execute('SELECT * FROM project WHERE client LIKE ? ORDER BY id DESC LIMIT 100',('%客户%',)).fetchall(); print('list:', round(time.time()-t,3),'s', len(r))
   t=time.time(); r=c.execute('SELECT * FROM flatten_run WHERE id=99999').fetchone(); print('point query:', round(time.time()-t,3),'s')
   "
   ```

**预期**：列表查询 < 2 秒，点查询 < 0.1 秒。

**失败处理**：若慢，检查索引是否建立（`PRAGMA index_list(project)`）。

**记录**：实测耗时、机器配置（CPU/内存）。

---

## W-08 · 用户切换与断电恢复（AC-62 / AC-63）

**用户切换（AC-62）**：
- **现状**：`app_user` 表已建，但 GUI 未实现切换 UI（属 T-019 未完成部分）。
- **验证方式**：先实现切换 UI（下拉选择当前用户），再验证：切换用户 → 新建款号 → 查 `audit_log`，`actor` 应为新用户。
- **记录**：若未实现，标记"功能缺失"，不是验证失败。

**断电恢复（AC-63）**：
1. 启动 GUI，新建几个款号和模型版本。
2. 在 Windows 任务管理器里"结束任务"强制杀掉 `毛绒打版工作台.exe`（模拟断电）。
3. 重新启动程序。
4. 检查刚才的数据是否完整；执行：
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import sqlite3
   c=sqlite3.connect('data/projects.db')
   print('integrity:', c.execute('PRAGMA integrity_check').fetchone()[0])
   print('projects:', c.execute('SELECT COUNT(*) FROM project').fetchone()[0])
   "
   ```

**预期**：`integrity_check` 返回 `ok`；数据条数与断电前一致。

**失败处理**：若损坏，检查 WAL 模式是否生效（`PRAGMA journal_mode` 应返回 `wal`）。

---

## W-09 · 可行性终版签字（AC-P06）

**目的**：用户对 GO / NO-GO 结论签字确认。

**步骤**：
1. 阅读 `docs/00-feasibility-check.md` 和 `docs/VERIFICATION.md`。
2. 在 `00-feasibility-check.md` 末尾添加签字行：
   ```
   签字：__________  日期：__________  结论：GO / NO-GO
   ```
3. 若 W-01/W-02 结果与原结论冲突，先更新 `00-feasibility-check.md` 再签字。

**预期**：文档有签字记录。

---

## W-10 · NSIS 安装包（AC-62a，阶段 5）

**前置**：阶段 5 才做，此处仅列出。

**步骤**：
1. 安装 NSIS（https://nsis.sourceforge.io/）。
2. 编写安装脚本，打包 `dist/毛绒打版工作台/`。
3. 双击安装包安装到默认路径，检查开始菜单快捷方式。
4. 卸载，检查无残留文件。

**预期**：安装/卸载正常。

---

## 验证结果回填模板

在 `docs/VERIFICATION.md` 的"未验证"表中，逐项改为 PASS/FAIL 并填入实测数据：

| AC | 验证人 | 日期 | 结果 | 实测数据 |
|---|---|---|---|---|
| AC-P02 | | | | |
| AC-P04 | | | | |
| AC-33/34 | | | | |
| AC-35 | | | | |
| AC-38 | | | | |
| AC-62 | | | | |
| AC-63 | | | | |

任何 FAIL 项，按 `docs/DEFECTS.md` 的格式记录：现象、根因、影响、修复、防再犯。
