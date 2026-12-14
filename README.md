# Design2Video

**面向工业设计的智能视频导演与自动化制作系统** · Codex Skill + Blender + FFmpeg

Turn a static product model into an editable, shot-based film. Codex plans the shots, Blender renders the geometry, and FFmpeg assembles a silent H.264 video. You can also run the JSON timeline directly without an AI API key.

[下载 v0.3.0](https://github.com/SSDADADADAD-A11Y/Design2Video/releases/tag/v0.3.0) · [高清样片](https://github.com/SSDADADADAD-A11Y/Design2Video/releases/download/v0.3.0/studio.mp4) · [分镜配置](design2video/assets/studio.json) · [MIT](LICENSE)

![Dial 桌面控制器的暗场扫光、微距和材质切换](docs/studio.gif)

*Dial / Studio*　10 秒，4 个镜头，240 帧。原创建模，Blender Cycles 实渲。通过扫光、微距和同机位划像比较铝合金、木纹与哑光外壳。上图为压缩预览。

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

## v0.3.0 · 运镜、布光与材质

新版示例使用同一套旋钮几何展示四种布光。保持旧项目的默认正交镜头和经典棚拍设置。

```sh
python design2video/scripts/d2v.py board design2video/assets/studio.json -o build/studio
python design2video/scripts/d2v.py render design2video/assets/studio.json -o build/studio
```

| style | 适合的镜头 | 画面特点 |
| --- | --- | --- |
| tech | 消费电子开场 | 暗场、冷色轮廓光，适合配合浅色文字 |
| industrial | 金属细节 | 较硬主光和高亮边缘 |
| nordic | 家具与软装 | 暖色主光和米色地面 |
| competition | 结构讲解 | 明亮中性背景与补光 |
| classic | 旧版项目 | 延续原来的三灯布置 |

在项目或镜头内设置 `style`。局部设置优先。以下是一个可放进内置 demo 分镜数组的镜头。

```json
{
  "id": "close", "seconds": 3, "style": "industrial",
  "focus": "Wheel", "width": [2.6, 2.1],
  "lens": [70, 85], "pitch": [16, 26], "yaw": [12, 32],
  "slide": [-0.2, 0.1], "fstop": 2.2, "rack": [-0.3, 0],
  "sweep": 450, "ease": "smooth",
  "materials": {"Housing": {"type": "aluminum", "color": "#8294A0", "roughness": 0.28}}
}
```

- **镜头**　`lens` 为起止焦距，单位毫米，采用 36 mm 水平感光宽度。指定后启用透视相机。`width` 为观察点深度处的短边视野，减小它可以推近产品。固定视野改变焦距可得到滑动变焦效果。`slide` 沿相机右方平移，`lift` 沿世界竖直方向升降。`ease` 可选 smooth 或 linear。
- **景深与扫光**　给透视相机设置 `fstop` 开启景深。`rack` 是对焦距离相对观察点深度的起止偏移，负值靠近镜头。位移沿用模型归一化单位。`sweep` 为横向移动条形灯的功率，单位瓦，默认关闭。
- **材质**　`materials` 可写在顶层和镜头内，选择器与配色一致。先应用 palette，再处理全局和镜头材质。支持 oak、linen、aluminum、matte。可指定 color、roughness（0 至 1）、scale（大于 0 至 50）。材质使用各网格自身的归一化坐标生成，纹理比例与纹路方向属于效果示意。更换材质会覆盖所选网格的原有材质槽，原始文件不变。
- **转场**　在后一个镜头添加 `"transition": {"type": "wipe", "frames": 24}`。wipe 从左向右划像，dissolve 交叉溶解，省略时直接切换。做材质对比时让两个镜头使用相同的相机、构图和几何姿态。分镜表展示各镜头原帧，转场见 MP4。
- **时长**　成片帧数等于各镜头帧数之和减去所有重叠帧数。首镜头不接收转场，每个镜头至少保留一个非重叠帧。示例共渲染 276 帧，扣除 12 帧溶解和 24 帧划像后正好 10 秒。仅改转场时可运行 compose。换灯光、相机或材质需重新渲染受影响的镜头。

## 从 Rhino 文件开始

直接传入静态模型就能检查零件或生成 4 秒环绕。支持 3DM、GLB、glTF、OBJ。读取 3DM 使用主 Python 环境中的 rhino3dm 9.2，无需启动 Rhino 或为 Blender 安装插件。

```sh
python design2video/scripts/d2v.py inspect product.3dm -o build/product
python design2video/scripts/d2v.py board product.3dm -o build/product
python design2video/scripts/d2v.py render product.3dm -o build/product
```

在 `build/product/inspect/model.json` 查看模型单位、零件原名、GUID、图层、显示色和归一化包围盒。重名对象以 `object` 中的 Blender 实际名称为准。分类使用中英文关键词，依次检查人工覆盖、名称和末级图层。查看 `evidence` 判断匹配依据，未命中标作 `unknown`。请核对 `selectors` 成员后再移动。

假设上盖名为 Lid，图层为 Body::Upper。将下列示例保存到模型旁的 JSON 文件，按实际名称修改。

```json
{
  "model": "product.3dm",
  "roles": {"Lid": "cover"},
  "palette": {"@layer:Body": "#D8D6CF", "@role:cover": "#D76532"},
  "shots": [
    {"id": "detail", "seconds": 2, "focus": "Lid", "width": [5, 3]},
    {"id": "lift", "seconds": 3, "parts": {"@layer:Body::Upper": [0, 0, 1]},
     "spread": [0, 1], "lift": [0, 0.5]}
  ]
}
```

- `focus` 取零件或组合在起始静态模型中的包围盒中心，与 `target` 二选一。需要追随垂直运动时配合 `lift`。
- `@layer:` 包含该层和所有子层，`@role:` 汇总同类零件。运动指令遇到重复选中会报错。可选的 `palette` 按书写顺序覆盖颜色，后写的优先。修改配色或角色后全量渲染。
- 直接读取 Mesh 和具有完整渲染网格的 Brep、Extrusion。隐藏对象、隐藏图层、参考点线和文字点会记入跳过清单。块实例、未支持的几何或缺失网格会中止导入，详情见同目录的 `rhino.json`。请另存包含渲染网格的副本或导出网格模型。此版本不重建 NURBS 曲面，也不还原 Rhino 的完整材质与贴图。
- 升级旧版时更新项目依赖，并将新版 design2video 文件夹复制到技能目录，保留自己的改动。初次安装命令会跳过已存在的目录。

## 运行原版拆装样片

[查看拆装动画](docs/dial.gif) · [分镜参数](design2video/assets/dial.json) · [11 秒 MP4](https://github.com/SSDADADADAD-A11Y/Design2Video/releases/download/v0.1.0/dial.mp4)

拆解表达部件层次，未验证制造公差或实际装配路径。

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

把以下内容保存为 `project.json`，与 `speaker.glb` 放在同一目录。建议从 CAD 软件按零件导出带材质的 GLB，保留有意义的名称。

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
| 只改标题、字体、转场或显示开关 | `compose project.json -o build/speaker` |
| 只改第二镜头的角度、时长或位移 | `render project.json -o build/speaker --shot open` |
| 替换模型、外部贴图、渲染器或全局画质 | `render project.json -o build/speaker` |

脚本核对已完成镜头的参数和模型主文件哈希。外部贴图、MTL 和独立二进制缓冲区的修改需要主动全量渲染。局部渲染以 JSON 和原始模型为准，手工修改的 .blend 请另存。

### 镜头参数

- 相机默认采用正交投影。模型最长边缩放到 4，底面落在 Z=0。位置与位移使用该坐标系，不代表物理尺寸。
- `yaw` 从 -Y 方向起算，`pitch` 是高于地平面的角度。二者与 `width`、`lift`、`spread` 均为起止值数组，使用平滑插值。
- `width` 控制短边视野，数值越小镜头越近。`target` 指定三维观察点，`lift` 追加高度，`shift` 为主体向右移动的画幅比例。
- `parts` 使用名称映射到世界坐标位移，乘以 `spread`。父子节点运动会叠加。回装时反向设置 `[1,0]`。
- `clean: true` 关闭文字。`ink: "light"` 适用于暗背景。字幕在合成阶段叠加，.blend 保留无字场景。

## 范围与验证

v0.3.0 聚焦静态模型的产品展示、微距、分层拆解和回装。当前输出为无声视频。KeyShot 联动、机构求解、流体仿真、旁白和自动碰撞检测尚未实现。分镜抽查及亮度检查不能替代逐帧审阅。

运行 `python -m unittest discover -s tests -v` 检查分镜约束、缓存和真实视频编码。完整 Blender 验证使用上面的内置样片命令。CI 覆盖参数、缓存、Rhino 读取、转场和视频编码测试，Blender 实渲需本地运行。

工作流借鉴 [Show Lab / Code2Video](https://github.com/showlab/Code2Video) 的规划、代码执行与视觉复核思路。本项目独立实现，以真实三维模型和可编辑镜头为核心。
