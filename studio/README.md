# Design2Video Studio

v0.10.0 新增[三维场景与动画工作区](WORKSPACE.md)。待三维模型载入后按 E 编辑零件、图层、多轨关键帧及运动曲线。内置 workspace.json 包含爆炸、散件自组装和整机三个镜头。

v0.9.3 更新[散件自组装](ASSEMBLY.md)。新建默认「丝滑装配」，旧工程继续使用「经典装配」。导出 60 fps 可获得更细密的中间姿态，轻微运动模糊仅在 Blender 渲染中生效。在「模型」中选 Dial 桌面旋钮，点击「生成散件自组装」即可试用。升级前先从项目菜单退出正在运行的旧版服务，避免浏览器再次连接旧版。

### Windows x64 便携版

完整解压后双击 Design2Video Studio.exe，默认浏览器将打开本地工作台。可把程序固定到开始菜单，保留旁边的 _internal 目录。便携包自带 Python、Pillow、rhino3dm 和网页资源。无需安装 Node.js 或另配模型 API。

- 使用支持 WebGL 2 的现代桌面浏览器，建议窗口宽度至少为 1280 像素。
- 模型预处理、分镜预览与正式渲染需要 Blender 5.1。视频导出还需要 FFmpeg（包含 libx264）与 FFprobe。若未自动识别，可设置 BLENDER、FFMPEG 和 FFPROBE 环境变量指向可执行文件后重启。
- 顶部项目名打开项目菜单，可新建、复制、保存、下载或打开 Studio 工程。关闭网页会保留本机服务和队列。停止服务请在任务完成后选择项目菜单中的「退出本地工作台」。
- 服务仅监听 127.0.0.1，默认端口 8739。重复启动会打开已有服务。文件默认保存在 %LOCALAPPDATA%\Design2Video\Studio。projects 为工程，models 为导入模型及缓存，jobs 为渲染任务和产物。长视频会保留大量无字 PNG 帧和 Blender 工程，请预留空间。

### 第一次剪辑

1. 播放 Orris 的实渲样片，或在模型页选用 Dial。导入自己的产品时，选择可信的单个 GLB、无外部 MTL 的 OBJ 或具有完整渲染网格的 3DM，3DM 文件上限为 2 GiB，GLB 和 OBJ 上限为 150 MiB。3DM 分块写入本机缓存。超过 150 万个网格面时仅在实时预览中简化，正式渲染仍使用完整源网格。实际可用规模受内存、显存与磁盘空间影响。
2. 选择「自动分镜」并设置时长和可选的重点零件。也可逐镜新增、复制、删除及拖动排序。自动分镜使用模型尺寸和零件名称，不会调用外部 AI 服务。
3. 切换到「实时 3D」。拖拽环绕、滚轮缩放，选择「采用视角」写入当前起始帧或结束帧。点选模型零件更改材质，右侧可设置灯光和文字。WebGL 预览近似显示几何、颜色与光照，最终材质、景深和字幕以 Blender 导出为准。
4. 可先渲染低采样分镜表，再导出 MP4 或当前帧 4K 海报。在渲染队列查看进度及保存结果。可以移除尚未开始的任务。已提交的任务使用提交时的快照。
5. 项目 JSON 引用本机模型标识。迁移电脑时需复制 models 文件夹或先导入相同的原始模型。此版本专注单产品多镜头剪辑，CLI 的剖切、房间和竞赛专用工程仍使用原命令。成片默认无声。

### 源码运行

在仓库根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
python studio/server.py
```

运行参数可用 --port、--home 和 --no-browser。只在本机使用，避免向公网转发端口。Windows 打包请使用 Python 3.11 独立环境，安装 requirements.txt 和 PyInstaller 6.22.3 后运行 python studio/package_windows.py。程序输出到 build/windows。

Three.js 0.180.0、Lucide 1.8.0 的许可证位于 web 目录。three.js 是 Three.js、GLTFLoader 和 RoomEnvironment 的本地打包版本。icons.js 包含工作台使用的 Lucide 图标数据。示例产品和视频来自项目原创的 Orris。
