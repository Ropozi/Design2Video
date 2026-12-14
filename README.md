# Design2Video

**面向工业设计的智能视频导演与自动化制作系统** · Codex Skill + Blender + FFmpeg

Turn a static product model into an editable, shot-based film. Codex plans the shots, Blender renders the geometry, and FFmpeg assembles a silent H.264 video. You can also run the JSON timeline directly without an AI API key.

[下载 v0.1.0](https://github.com/SSDADADADAD-A11Y/Design2Video/releases/tag/v0.1.0) · [高清样片](https://github.com/SSDADADADAD-A11Y/Design2Video/releases/download/v0.1.0/dial.mp4) · [分镜配置](design2video/assets/dial.json) · [MIT](LICENSE)

![Dial 桌面控制器的环绕、滚花特写、分层拆解与回装动画](docs/dial.gif)

*Dial / 01*　原创概念模型，11 秒，4 个镜头，264 帧。上图是压缩预览。示例几何由 Blender 脚本生成，拆解表达部件层次，未验证制造公差或真实装配路径。

## 用 Codex 制作第一条短片

安装 Python 3.10+、Blender、FFmpeg（包含 libx264 与 FFprobe）。本地验证环境为 Windows、Python 3.11、Blender 5.1.2、FFmpeg 8.1。以下命令在 PowerShell 中运行。

```powershell
git clone https://github.com/SSDADADADAD-A11Y/Design2Video.git
cd Design2Video
python -m pip install -r requirements.txt
python design2video/scripts/d2v.py doctor
```

将仓库里的 [design2video](design2video) 整个文件夹放到 Codex 的 skills 目录。首次安装可运行以下命令。

```powershell
$root = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME/.codex" }
New-Item -ItemType Directory -Force "$root/skills" | Out-Null
if (!(Test-Path "$root/skills/design2video")) {
    Copy-Item -Recurse ./design2video "$root/skills/design2video"
}
```

在新会话中试试这条指令。

> 用 $design2video 为桌面音箱 speaker.glb 制作 15 秒横屏产品短片。先低角度环绕，再给出旋钮特写，最后演示上盖拆装。标题用中文。先检查分镜再渲染，交付 MP4 和分镜工程。

Codex 负责理解需求、选取镜头和看图修正。命令行负责执行明确的分镜参数。渲染脚本在本地运行，无需另配模型 API。只打开可信模型及其外部依赖。

## 直接运行内置样片

```sh
python design2video/scripts/d2v.py board -o build/dial
python design2video/scripts/d2v.py render -o build/dial
```

| 输出 | 文件 |
| --- | --- |
| 低采样分镜，每行展示首帧、中间帧和尾帧 | `build/dial/board/board.jpg` |
| 正式成片与抽帧图 | `build/dial/render/film.mp4`、`board.jpg` |
| 各镜头的可编辑相机、灯光、零件关键帧与无字序列 | `build/dial/render/<id>/scene.blend`、`f_*.png` |
| 合成参数、解码帧数、尺寸、时长和近黑帧警告 | `build/dial/render/timeline.json`、`report.json` |

可用环境变量 `BLENDER`、`FFMPEG` 和 `FFPROBE` 指定程序路径。Cycles 会尝试可用的 GPU 后端。驱动不兼容时给 board 或 render 加 `--cpu`。渲染会保存 PNG 序列，请为长片预留磁盘空间。

## 换成自己的产品

把以下内容保存为 `project.json`，与 `speaker.glb` 放在同一目录。支持静态 GLB、glTF 和 OBJ。建议从 CAD 软件按零件导出带材质的 GLB，保留有意义的名称。

```json
{
  "model": "speaker.glb",
  "size": [1920, 1080],
  "fps": 24,
  "samples": 16,
  "shots": [
    {
      "id": "hero", "seconds": 4,
      "yaw": [-30, 35], "pitch": [20, 34],
      "width": [7.4, 6.2], "shift": 0.12,
      "label": "声场", "caption": "DESKTOP SPEAKER"
    },
    {
      "id": "open", "seconds": 3,
      "yaw": [35, 10], "pitch": [34, 25],
      "width": [6.2, 7.4], "shift": 0.12,
      "lift": [0, 0.6], "spread": [0, 1],
      "parts": {"Lid": [0, 0, 1.2]},
      "label": "上盖", "caption": "ASSEMBLY DETAIL"
    }
  ]
}
```

1. 执行 `inspect`，从输出的对象列表中找到真实零件名，替换示例中的 `Lid`。单一网格需要先拆分才能做独立零件动画。
2. 执行 `board`，检查构图、遮挡、字形与拆解方向。中文缺字时在顶层设置 `"font": "C:/Windows/Fonts/msyhbd.ttc"` 或其他本机字体。
3. 满意后执行 `render`。每个项目使用独立输出目录。同一输出目录的同名产物会更新。

```sh
python design2video/scripts/d2v.py inspect project.json -o build/speaker
python design2video/scripts/d2v.py board project.json -o build/speaker
python design2video/scripts/d2v.py render project.json -o build/speaker
```

### 改一处，重做多少？

| 改动 | 命令，接在 python design2video/scripts/d2v.py 后 |
| --- | --- |
| 只改标题、字体或显示开关 | `compose project.json -o build/speaker` |
| 只改第二镜头的角度、时长或位移 | `render project.json -o build/speaker --shot open` |
| 替换模型、外部贴图、渲染器或全局画质 | `render project.json -o build/speaker` |

脚本核对已完成镜头的参数和模型主文件哈希。外部贴图、MTL 和独立二进制缓冲区的修改需要主动全量渲染。局部渲染以 JSON 和原始模型为准，手工修改的 .blend 请另存。

### 镜头参数

- 相机采用正交投影。模型最长边缩放到 4，底面落在 Z=0。位置与位移使用该坐标系，不代表物理尺寸。
- `yaw` 从 -Y 方向起算，`pitch` 是高于地平面的角度。二者与 `width`、`lift`、`spread` 均为起止值数组，使用平滑插值。
- `width` 控制短边视野，数值越小镜头越近。`target` 指定三维观察点，`lift` 追加高度，`shift` 为主体向右移动的画幅比例。
- `parts` 使用名称映射到世界坐标位移，乘以 `spread`。父子节点运动会叠加。回装时反向设置 `[1,0]`。
- `clean: true` 关闭文字。`ink: "light"` 适用于暗背景。字幕在合成阶段叠加，.blend 保留无字场景。

## 范围与验证

v0.1.0 聚焦产品展示、微距、分层拆解和回装。当前输出为无声视频。原生 3DM、KeyShot 联动、机构求解、流体仿真、旁白和自动碰撞检测尚未实现。分镜抽查及亮度检查不能替代逐帧审阅。

运行 `python -m unittest discover -s tests -v` 检查分镜约束、缓存和真实视频编码。完整 Blender 验证使用上面的内置样片命令。CI 只覆盖命令行与编码测试。

工作流借鉴 [Show Lab / Code2Video](https://github.com/showlab/Code2Video) 的规划、代码执行与视觉复核思路。本项目独立实现，以真实三维模型和可编辑镜头为核心。
