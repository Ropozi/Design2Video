# Design2Video Studio v0.13.1 · 零件与说明书

1. 在「导入模型」一次选择多份 STL 或一个 3MF。支持二进制及 ASCII STL，最多 500 个文件、149 MiB、200 万三角面。只处理单一 .model 的 3MF Core，支持嵌套组件、实例变换与对象基础颜色，导入后展开为独立零件。暂不支持跨文件组件、纹理、打印参数和逐面颜色。
2. 统一选择 STL 单位。默认保留装配坐标，点开文件名可填 XYZ 平移和 XYZ 角度，绕文件原点旋转后按所选单位平移。3MF 采用文件单位。导入后以整组归一化，检查相对位置。打印排盘与分别归零的零件需要先恢复装配坐标，不会从文字推测最终位置。调整 STL 偏移需重新导入。
3. 可附 TXT、MD、DOCX 或文字 PDF（10 MiB 内、PDF 最多 60 页），也可以在「生成散件自组装 → 装配说明」粘贴文字。请仅使用可信文件。扫描件需先 OCR。离线规则按名称首次出现顺序给出建议，建议明确写出底座与进件方向。AI 支持 100 组、4000 字，离线规则支持 500 组、2 万字。未匹配件追加在末尾。
4. 点「解析并填入下方列表」，核对底座、顺序和进件方向，确认整机位置，再生成并预览。装配说明只用于本次解析，工程保存应用后的动画。导出的 CLI 工程包含转换后的 GLB，不含原始说明文件。不会校验工艺或碰撞。
5. CLI 可先运行 `python design2video/scripts/kit.py base.stl cap.stl --unit millimeter -o kit.glb`，再导入生成的 GLB。需要安装仓库 requirements.txt。

## 快速装配

## 用 10 秒展示大量零件

打开「生成散件自组装」，点「快速装配」旁的 **10 秒**，再点「生成并预览」或「应用装配顺序」。也可选 5 秒、15 秒或自行填入总时长。为旧镜头首次切换模式时可选择适配散件范围或保留原来的机位。已有工程会保留其他镜头的时长，若其他镜头已超过目标，请先缩短它们。

- 新建时活动组超过 12 组，默认选择快速装配和 10 秒。旧工程未重新应用时仍按原有节奏播放。大列表按每页 80 组显示，顺序和进件方向可编辑。
- 逐件装配需要为每个零件分配单独的运动时间。快速模式沿用原顺序分批，批内多件同时移动，空间邻近且进件方向一致的小件可能一起移动。不同批次依次落位。以 24 fps、2111 个活动组为例，10 秒中有 8 秒分 11 批装配，2 秒展示整机。
- 在场景编辑中，每批对应一条轨道，拖动起止菱形调整整批时间。批次仅用于展示，未验证工艺与碰撞。所有部件仍回到原模型位置。

## Windows 便携版

解压完整便携包，双击 Design2Video Studio.exe。操作步骤见下方第 1–4 步。保留 _internal 文件夹。内置项目位于 `_internal/design2video/assets/assembly.json`。工作台需要本机 Blender 5.1、FFmpeg 和 FFprobe。旧版用户请先在旧版项目菜单选择「退出本地工作台」。

## 从源码复现

在仓库根目录打开 PowerShell。配置好环境后双击 `studio\start-assembly.cmd`。脚本使用独立端口 18793 和独立工程目录 `build\studio-093`，不会覆盖已安装的工作台。关闭浏览器标签页不会结束服务，可在项目菜单点「退出本地工作台」。

首次在其他电脑运行时使用 Python 3.11，安装 Blender 5.1、FFmpeg 和 FFprobe。将后两者放到 PATH。以下前三行仅在缺少环境时执行。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe design2video\scripts\d2v.py doctor
.\studio\start-assembly.cmd
```

1. 在左侧「模型」选择 Dial 桌面旋钮。等模型载入，点「生成散件自组装」。
2. 选择底座并保留 9 秒。少量零件默认「丝滑装配」。可选「轻微」运动模糊，仅 Blender 渲染时生效，内置示例已开启。按行拖动或用上下箭头调整装配顺序。选择的是**最后进件的运动方向**，包括从上向下和四个水平方向。第一次生成会用装配与整机展示两个镜头替换时间轴。重编已有装配时保留机位和其他镜头，总时长的变化分配给装配段。操作可撤销。
3. 在「实时 3D」拖动时间轴上方标尺逐拍查看。默认顺序为电路板、上壳、橙键、黑键、旋钮。再次打开面板，把橙键拖到黑键后面，将橙键改为从右向左。点「应用装配顺序」。
4. 等顶栏显示「已保存」再刷新。用 24 fps 在第 100 帧对照，默认应为橙键已安装，换序后应为黑键已安装。点「导出视频」选择 24 或 60 fps，加入队列，在「渲染队列」查看和保存结果。成片无声。
5. 可以直接从项目菜单打开仓库中的 `design2video\assets\assembly.json`。工程使用 1920×1080、24 fps、18 采样，装配 168 帧，收尾 48 帧。发布样片导出时选择 60 fps，装配 420 帧，收尾 120 帧。独立渲染命令如下。

```powershell
.\.venv\Scripts\python.exe design2video\scripts\d2v.py render design2video\assets\assembly.json -o build\assembly-repro
```

成片在 `build\assembly-repro\render\film.mp4`。该目录包含 model.json、逐镜 scene.blend 和装配终点误差 assembly/alignment.json。按需用 --resume 复用相同参数的已完成镜头。

## 丝滑与经典

- 「丝滑装配」会在抬起时开始转正和移动，接近安装位置时沿指定方向减速。Dial 的五组活动件各有节奏。其他模型按行程、尺寸和转角分配时间。每次只有一组移动。若提示时长不足，请增加总时长。
- 实时 3D 播放按经过时间计算位置，暂停和逐帧按工程帧率查看。导出按输出帧率重新计算轨迹。实时显示帧率受设备性能影响。「轻微」使用 0.22 帧的快门时间，仅应用于丝滑装配镜头。
- v0.9.2 的装配工程继续按原有离散关键帧播放，升帧时可能出现重复姿态。需要更平顺的运动时，选中装配镜头，再次打开「生成散件自组装」，将「经典装配」改为「丝滑装配」并应用。其他镜头保持原样。

## 动作和限制

- Studio 后端从 inspect / web_preview 得到归一化的原始世界矩阵、局部矩阵、父级和稳定标识。Rhino 用对象 GUID，其他模型取导入场景中的唯一网格名。请保留原模型及名称。替换源文件或改变层级后重新生成。单网格将提示「需要分件模型」。
- 导入模型以可见网格作为刚性件。内置 Dial 和 Orris 按功能收组。Dial 默认底座使用专门编排的桌面机位与散件位置。其他布局按零件尺寸、确定性朝向和旋转后的占地范围避让，并给中央装配区留空。固定件始终保持原位。选用原来就在地面的零件做底座。
- 镜头的 assembly 字段中，version 1 保存逐帧刚体增量，version 2 保存运动时段、桌面起点、旋转中心、底部高度、最高点和进件方向。快速装配还用 batches 记录每批包含的连续活动组数。Studio 和 Blender 使用相同的五次缓动函数计算相对原始装配位姿的世界变换 [dx, dy, dz, yaw°]。旋转轴为 Z，最终增量为零。改顺序请用面板重新生成，不要只修改 order 数组。
- Blender 临时把每个网格绑定到一条运动轨道，保留原父级变换，镜头结束后恢复。WebGL 预览从原始世界矩阵独立应用同一增量。材质、阴影和桌面纹理以 Blender 为准。默认每拍留出停顿，极低帧率下可见的停顿会减少。
- 没有切割输入几何，也没有物理求解。初始布局仅近似避让。运动路径、侧向进件和原模型可能存在穿插。默认顺序仅为展示建议，未验证可制造性或无碰撞。爆炸镜头仍沿用原有 parts 和 spread 路径。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
& "C:\Program Files\Blender Foundation\Blender 5.1\blender.exe" -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests\manual\verify_assembly.py -- design2video\assets\assembly.json build\assembly-repro\render
```

第二条在已渲染的双镜头工程上逐帧比对位姿并写 verification.json。可追加独立 inspect/model.json 作为参考。浏览器集成测试需 Playwright 和 Chromium，可通过 D2V_CHROMIUM 指定本机 Chromium 路径。设置 D2V_STUDIO_EXE 可对指定的便携程序进行测试。执行 `python tests/manual/assembly_studio.py` 会在临时目录启动隔离服务并真实渲染短片，输出路径见第一行。
