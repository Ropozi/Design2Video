# Design2Video

**面向工业设计的智能视频导演与自动化制作系统** · Codex Skill + Blender + FFmpeg

Turn a static product model into an editable, shot-based film. Codex plans the shots, Blender renders the geometry, and FFmpeg assembles a silent H.264 video. You can also run the JSON timeline directly without an AI API key.

[Windows x64 便携版](https://github.com/Ropozi/Design2Video/releases/download/v0.13.2/Design2Video-Studio-0.13.2-Windows-x64.zip) · [v0.13.2 发布页](https://github.com/Ropozi/Design2Video/releases/tag/v0.13.2) · [工作台手册](studio/README.md) · [MIT](LICENSE)

![Design2Video Studio 石墨黑工作台，Orris 分镜、相机插值曲线和运镜摘要](docs/studio-0132.png)

## v0.13.2 · 工作台外观与专注审片

按 **T** 在石墨黑与雾银白之间切换，按 **G** 查看构图线，按 **F** 进入专注审片。侧栏可收起，宽屏下可拖动调宽。分镜支持画廊浏览，时间轴新增运镜摘要，相机面板显示真实插值曲线。AI 提案显示原镜参考图，视频导出前可核对时长和帧数。

[雾银白工作台](docs/silver-0132.png) · [新版工作台操作](studio/README.md)

## v0.13.1 · 多零件导入、说明书装配与云端 API

支持[多 STL 和 3MF Core 导入、说明书解析与装配](studio/ASSEMBLY.md)，提供可选的[云端 API 解析](studio/README.md)。源码用户请更新 requirements.txt 中的依赖。

## v0.13.0 · 本地 AI 导演与参考片节奏分析

[观看 12 秒 Dial 样片](https://github.com/Ropozi/Design2Video/releases/download/v0.13.0/Dial-AI-Director.mp4) · [打开可编辑工程](examples/Dial-AI-Director.json)

在 Studio 点「AI 导演」，输入“做一条 12 秒暗场产品片，突出旋钮滚花，低机位慢推”。可选本机参考视频，对比最多三套方案，确认后再应用。选中分镜点「改这一镜」可以只改局部。默认使用离线规则，可切换到本机 Ollama，模型需另备。[操作说明和命令行示例](studio/PROJECTS.md)

## v0.12.0 · 产品理解与卖点分镜

Studio 和 CLI 提供[产品档案与证据绑定](studio/PROJECTS.md)。点击「产品理解」检查模块、关联卖点、预览分镜草案。仅使用已确认的目标生成卖点镜头，保留未确认条目供复核。[打开 15 秒 Dial 示例工程](design2video/assets/product-profile.json)。

## v0.11.0 · 工程统一与可靠性升级

[观看 12 秒 Dial 样片](https://github.com/Ropozi/Design2Video/releases/download/v0.11.0/Dial-Competition.mp4) · [样片工程](examples/Dial-Competition.json) · [工程迁移与复核操作](studio/PROJECTS.md) · [空间示例](design2video/assets/listening.json)

Studio 可以打开 8 个示例工程，保留导演标注和构图目标。用「试渲本镜」检查首、中、尾帧，依据队列提示修正构图并复核。通过项目菜单导出可供 CLI 使用的工程包。

## v0.10.2 · 快速装配与 Rhino 网格恢复

[短时装配操作](studio/ASSEMBLY.md)　大模型可按原顺序分批落位。选择 5、10、15 秒或指定总时长，场景编辑支持按批次调整关键帧。原有逐件模式仍可选。

[Rhino 导入与依赖](studio/README.md)　此版本一并包含 v0.10.1 的 3DM 导入修复。已有网格可直接读取。缺失时可调用 Windows 上已授权的 Rhino 8 自动补齐。支持展开内嵌块实例、下载诊断报告和复用完整网格缓存。部分对象失败时，可自行选择是否仅导入可用件。

## v0.10.0 · 三维场景与动画工作区

![Design2Video Studio 三维场景编辑，左侧零件树，中间为 Dial 展开状态，右侧变换和动画曲线，下方是五条独立轨道](docs/workspace.png)

[观看 13 秒 Dial 样片 · 1080p](https://github.com/Ropozi/Design2Video/releases/download/v0.10.0/Dial-Workspace.mp4) · [编辑手册](studio/WORKSPACE.md) · [可编辑的 13 秒 Dial 工程](design2video/assets/workspace.json)

打开 Studio，在项目菜单中打开便携包里的 `_internal/design2video/assets/workspace.json`。等模型载入后按 E 进入场景编辑。右键旋转，中键平移，滚轮缩放。支持层级树和图层、可见性和锁定、导航立方体、框选、XYZ 手柄、表面拾取轴心。时间轴按镜头管理多条零件轨道，支持拖动关键帧、调整区间曲线、自动爆炸和逐件装配。F 全屏，Tab 收起侧栏。

## v0.9.3 · 丝滑装配

[观看 9 秒 Dial 样片 · 1080p 60 fps](https://github.com/Ropozi/Design2Video/releases/download/v0.9.3/Dial-Smooth-60fps.mp4) · [新旧实渲对比 · 24 fps](https://github.com/Ropozi/Design2Video/releases/download/v0.9.3/Dial-Compare-24fps.mp4) · [装配操作与验证](studio/ASSEMBLY.md) · [可编辑工程](design2video/assets/assembly.json)

![Dial 桌面散放、依次落位与整机展示的实渲抽帧](docs/assembly.jpg)

在「模型」中选择 Dial，点击「生成散件自组装」。固定底座后可拖动排序，逐件选择最后的进件方向，再设置总时长。初次应用会替换分镜，重新调整动作会保留其他镜头。操作可撤销。内置样片先用 7 秒依次装入电路板、上壳、两个按键和旋钮，然后切至 2 秒低机位特写。

新建默认「丝滑装配」。抬起、转正和移动互相衔接，进件时沿指定轴减速。实时预览和 Blender 使用同一套连续曲线，导出 60 fps 时逐帧计算新姿态。可选轻微运动模糊，仅渲染生效。v0.9.2 工程保留「经典装配」，可在面板手动切换。终点回到原模型位姿，导入文件保持不变。请使用分件模型。默认顺序只用于演示，未验证装配工艺或碰撞。已有爆炸动画仍使用原有流程。

## 可视化工作台

**3DM 大文件导入修复**　支持从「导入模型」或「打开工程或模型」选择 Rhino 文件。3DM 上限提升至 2 GiB，按 4 MiB 分块写入本机缓存，并显示传输进度。超过 150 万个网格面时，实时预览使用简化网格，正式渲染仍读取完整源网格。GLB 和 OBJ 的上限仍为 150 MiB。实际可用规模取决于文件中的渲染网格和电脑资源。

升级前请等待旧版渲染任务完成，点击项目名并选择「退出本地工作台」，再启动新版。仅关闭浏览器标签页会保留旧版服务。

**Windows 用户**可下载并完整解压便携包，双击 Design2Video Studio.exe。工作台在本机浏览器中运行，静态资源、Python 和模型读取依赖随包提供。界面为中文。需要支持 WebGL 2 的桌面浏览器。三维预处理和正式渲染需要本机 Blender 5.1，MP4 导出还需要带 libx264 的 FFmpeg 和 FFprobe。

**从源码启动**时，在仓库根目录运行以下命令。无需安装 Node.js。

```sh
python -m pip install -r requirements.txt
python studio/server.py
```

1. 通过内置 Orris 示例熟悉操作，或导入自包含 GLB、独立 OBJ 或 Rhino 3DM。
2. 点击「导演与模板」，选择时长和优先展示的零件。拖动镜头调整顺序，编辑起止机位、视野、光照、材质和文字。
3. 在「实时 3D」里环绕、缩放、点选零件并采用当前视角。实时材质与灯光为近似预览。用 Blender 预览分镜来核对最终渲染效果。
4. 从「渲染队列」查看进度和保存成片。项目名菜单提供自动保存以外的项目管理、JSON 导入导出和退出工作台功能。

默认服务绑定 127.0.0.1:8739。仅导入可信模型。Studio 目前编辑单个产品的多镜头工程。支持空间、剖切、竞赛和技术标注等高级模板。Studio 工程 JSON 用本机标识引用模型，不包含源文件。

## 用 Codex 制作第一条短片

安装 Python 3.10+、Blender、FFmpeg（包含 libx264 与 FFprobe）。本地验证环境为 Windows、Python 3.11、Blender 5.1.2、FFmpeg 8.1。以下命令在 PowerShell 中运行。

```powershell
git clone https://github.com/Ropozi/Design2Video.git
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

## 工业设计竞赛视觉导演

[观看竞赛短片](https://github.com/Ropozi/Design2Video/releases/download/v0.8.0/Dial-Competition.mp4) · [设计简报](design2video/assets/competition-brief.json) · [逐镜工程](design2video/assets/competition.json) · [剖切示例](docs/competition.jpg)

Dial 竞赛样片为 24 秒、8 个镜头的原创概念演示，包含为剖切添加的示意凹腔和连接轴。

先生成可编辑的镜头清单和首、中、尾帧预览，再按需要修改 project.json。以下命令可直接运行内置 Dial 示例。第二条使用同一输出目录，继续生成无声 MP4。

```sh
python design2video/scripts/d2v.py compete -o build/entry
python design2video/scripts/d2v.py compete --resume --film -o build/entry
```

内置样片可用 `--seconds 30` 等参数调整至 8–600 整秒，按原分镜比例缩放并扣除转场重叠帧。只生成分镜配置用 `--plan-only`。需要自定义时长或素材时请在首次运行时传入，续跑时直接读取已有工程。横版画幅宽高比至少为 1.4，建议 16:9。中文显示需要本机字体，可在 project.json 中设置 font、brand.display 和 brand.sans。

### 换成自己的作品

```sh
python design2video/scripts/d2v.py inspect product.3dm -o build/inventory
python design2video/scripts/d2v.py compete product.3dm --brief brief.json --seconds 60 -o build/my-entry
python design2video/scripts/d2v.py compete --resume --film -o build/my-entry
```

将 product.3dm 替换成真实模型路径或包含 model 和渲染参数的 JSON。CLI 使用输入模型、材质与画幅生成新的竞赛时间轴。传入自定义简报时，镜头时长均分，默认共 30 秒，可在生成后编辑。至少预留每镜一秒。保留既有手写分镜时，请用 board 和 render。

最小简报只需三个字段。以下是演示文案，上架或参赛前请核对实际设计依据。

```json
{
  "title": "桌面控制器",
  "problem": "两个按键的颜色接近。",
  "solution": "为主键增加橙色标记。"
}
```

可按需要补充 [完整示例](design2video/assets/competition-brief.json) 中的字段。先从 inspect/model.json 核对网格名及选择器。工具不会自动补齐未提供的调研数据、内部机构或人体尺寸。

| 参数 | 用途 |
| --- | --- |
| drawing | 指向相对于简报的 PNG 或 JPEG。提供与镜头构图对应的草图，可擦入三维渲染。省略时从渲染帧提取轮廓并标为 MODEL CONTOURS。 |
| baseline | 在问题镜头应用对照材料，下一镜用同一角度划入设计方案。两者属于设计对照，不能当成用户测试。 |
| steps | 每步给出 title，可选 note、parts、spread、spin、materials 和机位参数。用于展示设计推演与装配顺序。 |
| section | 明确指定 targets，按世界坐标轴 x/y/z、起切侧 low/high、起止比例 travel 动画切除指定零件。使用封闭的静态实体。 |
| measures | 每项写明 title、target、axis。x/y/z 表示世界轴包围盒跨度，height 表示从产品最低平面到该对象最高点的高度。使用 relative_to 可计算两个对象上表面的高度差。 |
| lineup | 在同一正交镜头中并排展示两至三份模型。每款提供 name 和 materials，按对象名或分组覆盖材质。 |
| closing / final_style | 设置收尾文字和灯光。未指定时采用暗场。 |

**尺寸与结构的边界**　已知 Rhino 单位按源文件换算。没有可靠单位时显示 u。为概念模型提供 measurement_mm，代表假设的产品最长边毫米数。示例以 100 mm 为假设，旋钮主体外径由此换算为 48.45 mm。结果不能证明可制造性、舒适度或合规性。剖切使用 Blender 布尔修改器，输入开口网格或相交实体可能出现破面。导入外部模型不会自动生成内部零件。

**输出与返工**　storyboard.md 列出帧区间、标题和设计说明。project.json 保留完整参数。board/board.jpg 展示各镜三帧。render/competition.json 记录尺寸来源与范围、剖切范围和 CMF 材质。render/film.mp4 是正式成片。修改文字、草图或参考尺寸后可直接 compose。更改几何、材质与剖面时重新渲染受影响镜头。逐镜 Blender 文件保留无字三维场景。竞赛模板未内置某一赛事的投稿规定，提交前请自行核对比赛要求。

## 真实使用场景与空间叙事

[Orris 聆听室](docs/listening.jpg) · [12 秒空间短片](https://github.com/Ropozi/Design2Video/releases/download/v0.7.0/Listening-Room.mp4)

```sh
python design2video/scripts/d2v.py board design2video/assets/listening.json -o build/listening
python design2video/scripts/d2v.py render design2video/assets/listening.json -o build/listening --resume
python design2video/scripts/d2v.py poster design2video/assets/listening.json -o build/listening --shot room --frame 27
```

每个镜头的 scene.blend 都有独立的 D2V | Interior 集合。墙、窗框、百叶、灯具、柜体、陈设和光源可以继续编辑。场景为正面开放的摄影布景，适合室内正面视角。场景采用自己的灯光，不使用棚拍扫光。产品不随布景缩放，建模时将房间的米制尺寸换算到产品坐标系。

| 场景 | 布置与尺度 |
| --- | --- |
| listening | 适用于最长边 0.12–0.85 m、深度不超过 0.54 m 的小件产品。放置在 0.74 m 高的木质边柜上。 |
| study | 适用于最长边 0.6–2.4 m 的落地家具。含地毯、低柜、侧窗与纸灯。可指定桌面或固定软垫来摆放道具。 |

### 在自己的书房里拍摄

先用 inspect 检查对象名称。以下 JSON 适用于带有 Desktop 网格的桌子，替换文件名与网格名后可直接用于 board。没有合适桌面时删去 surface。

```json
{
  "model": "desk.3dm",
  "space": {"set": "study", "surface": "Desktop", "props": true},
  "shots": [
    {
      "id": "evening", "seconds": 6, "lens": [48, 48],
      "yaw": [14, 22], "pitch": [13, 9], "width": [5.8, 7.2],
      "ease": "cinematic", "daylight": [1, 0.16], "lamp": [0.15, 1],
      "chapter": {"title": "窗边", "note": "18:10    暮色渐深"}
    }
  ]
}
```

- 能识别 Rhino 单位时自动读取尺寸。无单位模型需显式给出 space.long_edge_m，数值为产品包围盒最长边的米数。手动设置优先，结果记录在 space.json。
- surface 是固定桌面网格的准确名称，可用区域需容纳速写本、铅笔和杯子。rest 指向约 0.16–0.43 m 宽的固定休憩垫，可放置风格化睡猫。props 关闭可选的书籍、花瓶和桌面摆件，rest 独立控制。道具按静态包围盒定位，需检查穿插、支撑和遮挡。场景演示不证明实际人体工学或动物使用效果。
- daylight 与 lamp 是 0 到 1 的起止强度。space.sun 是直射光倍率，取值 0 到 3。chapter 的时间是展示文案，不参与太阳位置计算。标题支持中文，可用 brand.display 和 brand.sans 指定字体。
- 用 `"spin": {"Knob assembly": {"axis": "z", "degrees": [0, 123]}}` 指定绕对象原点的角位移。后续镜头以 [123, 123] 保持姿态。滑移继续使用 parts 和 spread。多部件旋转请事先建立共同父级和正确轴心。每镜头从原始模型状态开始。
- story.json 记录帧区间、灯光、旋转与平移。检查 state_changes 中的跨镜头变化是否有意为之。检查针对具名通道的首尾数值，无法验证碰撞、物理可行性或转场中间每一帧。
- 自动导演也读取 space，生成环境开场和入夜结尾。具体操作镜头请在生成的 project.json 中设置。普通 render 支持 --resume，逐镜保存完成标记并复用参数匹配的成套帧。未完成的镜头整镜重渲。只改章节文案可用 compose。

## 产品摄影与视觉复核

[Orris 棚拍封面](docs/orris.jpg) · [14 秒产品短片](https://github.com/Ropozi/Design2Video/releases/download/v0.6.0/Orris.mp4) · [摄影参数](design2video/assets/orris.json)

```sh
python design2video/scripts/d2v.py board design2video/assets/orris.json -o build/orris
python design2video/scripts/d2v.py render design2video/assets/orris.json -o build/orris
python design2video/scripts/d2v.py poster design2video/assets/orris.json --shot form --frame 36 -o build/orris
python design2video/scripts/d2v.py handoff design2video/assets/orris.json -o build/orris
```

示例几何由 [orris.py](design2video/scripts/orris.py) 生成。要替换为自己的产品，可将 model 改为模型文件路径，按实际比例重设特写观察点。模板中的颜色和表面为设计提案。

| 产物 | 位置 |
| --- | --- |
| 1080p 成片与分镜 | `render/film.mp4`、`render/board.jpg` |
| 镜头诊断 | `render/quality.json` |
| 封面与无字原图 | `poster/form/cover.png`、`poster/form/clean.png` |
| 静态几何交接 | `handoff/product.fbx`、`product.obj`、`product.mtl` |

**光线与运镜**　atelier 用低角度暖光和物理遮光板形成斜向阴影，nocturne 用低亮度环境、暖色轮廓和冷色补光。将镜头 ease 设为 cinematic 可使用两端速度和加速度为零的五次插值。顶层 hdri 可引入 Blender 本机自带的环境图或可信的本地 HDR、EXR 文件。

```json
{
  "style": "atelier",
  "hdri": {"path": "builtin:studio", "strength": 0.19, "rotation": 115},
  "brand": {"series": "SOUND OBJECTS", "edition": "01", "mark": "wave", "accent": "#B65029"}
}
```

rotation 使用角度。示例使用本机 Blender 的 Studio 环境，作者为 Greg Zaal / Poly Haven，随 Blender 以 CC0 提供。若发行版不包含该文件，可换成本地环境或移除 hdri。保存的 Blender 场景会打包资源，分发前请检查贴图及环境授权。

**材料提案**　新增 bronze、anodized、ceramic、leather、knit 和 walnut。knit 使用程序生成的交错纱线纹理，Orris 的网罩采用按周长展开的 UV。一般导入模型使用盒式投影。顶层 auto_materials 可选 product 或 furniture，默认 off。脚本按名称、图层和零件角色匹配，将建议及依据写入 model.json 的 finish_proposal。原始模型不变。手写 palette、全局和镜头 materials 依次覆盖建议。更换渲染器版本后请用新目录重渲染。

**品牌版式**　brand 可指定 display 和 sans 字体文件，或 logo 透明 PNG。mark 支持 wave、arch、none。使用 label 的镜头预留左侧标题区，只有 caption 的镜头显示小型图例。compose 可复用原始帧修改版式。海报默认取第一镜中间帧，--frame 从 1 开始。长边为 3840 像素，至少 96 采样。封面包含静态标题，技术引线和字幕只合成到视频。不同系统字体会影响效果，仓库不分发字体。

**视觉质量**　quality.json 在转场混合前按原镜头检查合成帧，记录暗部、亮部、最低灰度对比度与相邻帧亮度跳变。灰度 0–2 超过 15%、253–255 超过 10%、标准差小于 10 或帧间均值差超过 19 会提示复查。暗调摄影和高调背景可能有意触发提示。Codex 看图时另查轮廓、纹理、标识和过渡，命令行不提交图片给外部模型，也不计算审美分数。

**KeyShot**　handoff 使用原始静态姿态，导出应用全局材料后的归一化模型，不能拿来测量原始 CAD 尺寸。安装 KeyShot 与相应 MCP 后，可让 Codex 导入 FBX，另存 BIP，并先渲染方形校样。本机验证了 KeyShot 14 的 FBX 导入和独立渲染。Orris 的 FBX 嵌入网罩颜色贴图。常规程序节点以近似基础色交接，材质粗糙度、凹凸、摄影棚和关键帧不会等效迁移。请保留关联贴图，检查色差。仅运行 handoff 不会启动 KeyShot。

## 自动导演

[30 秒分镜示例](docs/director.jpg) · [导演简报](design2video/assets/brief.json) · [观看成片](https://github.com/Ropozi/Design2Video/releases/download/v0.5.0/directed.mp4)

```sh
python design2video/scripts/d2v.py direct --brief design2video/assets/brief.json --seconds 30 -o build/film
python design2video/scripts/d2v.py direct --resume -o build/film --film
```

第一条命令用内置 Dial 模型生成分镜和审查报告。第二条复用已通过的分镜并渲染成片。首次运行也可直接加 `--film`。只要剧本和分镜参数时加 `--plan-only`。检查模型需要本机 Blender，脚本不调用在线大模型。

使用自己的模型时，在 direct 后写入 3DM、OBJ、GLB、glTF 文件路径或含 model 的项目 JSON。JSON 提供模型、角色、材质、风格、分辨率和采样参数，原有 shots 不参与自动规划。要原样执行手写分镜，请用 render。

```sh
python design2video/scripts/d2v.py direct product.glb --brief brief.json --seconds 60 -o build/product-film
```

### 设计说明与镜头

Codex 可以先阅读你提供的展板与设计说明，提炼成简报。命令行读取 UTF-8 JSON 或 TXT，不能独立解析展板图片。TXT 前三条非空行依次为标题、问题、设计思路，剩余每行代表一个重点。JSON 可精确指定零件、风格和结尾。在 [示例简报](design2video/assets/brief.json) 基础上修改即可。

```json
{
  "title": "Dial",
  "problem": "如何通过触觉区分操作？",
  "concept": "旋钮与按键分区布置",
  "features": [
    {"part": "Wheel", "text": "滚花边缘提供触觉提示"},
    {"part": "Key", "text": "橙色按键与深色按键形成对比"}
  ],
  "closing": "桌面控制器",
  "style": "competition"
}
```

特写优先使用 part 指定的网格，其次查找文案中的对象名，最后按零件角色与尺寸排序。请从 inspect/model.json 核对名称、用途和文字对应关系。未提供文案时使用产品名和零件名，不自动声称性能数据。

| 目标时长 | 基础镜头数 | 每镜检查 |
| --- | ---: | --- |
| 30 秒 | 6 | 首、中、尾帧 |
| 60 秒 | 10 | 首、中、尾帧 |
| 90 秒 | 14 | 首、中、尾帧 |
| 180 秒 | 26 | 首、中、尾帧 |

支持 6–600 整秒。特写数量较多时镜头数会相应增加。时长按帧分配，保留开场、设计思路和收尾。长片建议提供更多真实设计要点，减少重复机位。

### 如何复查与返工

- `project.json` 可编辑。每个镜头包含 framing 记录，保留它与相机数组后运行 `direct --resume -o 输出目录`。若模型主文件或角色发生变化，请换新目录。外部材质或贴图改动也应使用新目录。
- `storyboard.md` 列出帧区间、零件、机位角度和字幕。`board/board.jpg` 每行对应一个镜头。
- `review.json` 记录各轮实际渲染的镜头、投影范围、重点零件射线命中数和剩余问题。原计划首次修正前备份到 `before-repair.json`。正式成片写到 `render/film.mp4`。
- 自动导演使用静态正交镜头，沿相机弧线计算 13 个角度的包围盒投影，给标题和字幕留出空间。低采样预览检测裁切与文字预留区冲突，特写还会检查 9 条射线的首个命中对象。整机镜头检查全部网格，特写允许周边零件出框。
- 每次运行最多自动修正一轮。目标被遮挡时尝试其他视角。找不到可见角度的自动候选可以改为全景，指定的重点零件会保留并提示复查。未解决问题时 direct 暂停正式编码。确认属于有意裁切时可用普通 render 执行指定工程。
- 检查基于几何采样，无法保证逐帧可见、文字可读或审美质量。细小、空心、透明零件可能误报或漏报。自定义复杂运镜、拆装、引线和转场仍适合手写分镜流程。

## 动态技术标注与原理动画

[标注动画](docs/annotated.gif) · [分镜配置](design2video/assets/annotated.json) · [11 秒样片](https://github.com/Ropozi/Design2Video/releases/download/v0.4.0/annotated.mp4)

```sh
python design2video/scripts/d2v.py board design2video/assets/annotated.json -o build/annotated
python design2video/scripts/d2v.py render design2video/assets/annotated.json -o build/annotated
```

已有原版 Dial 的完整渲染目录时，可直接执行 `python design2video/scripts/d2v.py compose design2video/assets/annotated.json -o build/dial`。需要保留原始 PNG、complete.json、model.json 和每镜的 scene.blend。compose 会更新同目录的成片。首次标注新对象时，工具在后台用 Blender 读取可信工程并生成 projection.json。修改文字、色样和已有目标的锚点可复用投影数据。标注在合成阶段绘制，原始帧与三维工程保留无字版本。

在镜头内设置 `overlays` 数组。以下字段可合并到内置旋钮的镜头中。

```json
{
  "clean": true,
  "numbered": true,
  "overlays": [
    {"type":"callout", "target":"Cap", "text":"旋钮", "detail":"深灰柔触表面", "swatch":"#23292D", "anchor":[0.4,0.5,1]},
    {"type":"callout", "target":"Housing", "text":"上壳", "detail":"暖白色", "side":"left", "start":0.3},
    {"type":"subtitle", "text":"旋转旋钮调节输入量", "start":0.2, "end":1.8}
  ]
}
```

| 类型 | 参数与用途 |
| --- | --- |
| callout | 按列表顺序编号，左右栏用 side 选择 left 或 right。detail 与 swatch 可补充 CMF 材料、颜色及工艺说明。numbered 为 false 时隐藏编号。 |
| dimension | target 与 axis（x、y、z）指定世界轴包围盒尺寸。offset 为带符号的画面相对偏移量。显示 Rhino 的已知单位，其他情况标为 u。 |
| flow | points 至少两个，每项包含 target 和可选 anchor。沿投影折线绘制脉冲，speed 为每秒移动的路径比例。可示意气流、能量或信号方向。 |
| process | steps 为 2 至 5 个短标签，按时间依次点亮。 |
| subtitle | text 为单行字幕。合成时写入画面，同时导出 UTF-8 的 render/subtitles.srt。 |

- **定位**　target 可用零件名、空对象组、@role 或 @layer。anchor 在逐帧世界轴包围盒中取值，三个分量从 0 到 1，默认中心。尺寸以平行于指定轴的边线表示，默认从最小角点出发。检查 report.json 以及实际画面，避免遮挡或引线交叉。软件不会识别不可见表面。尺寸仅供设计讲解，不能作为加工依据。
- **时间**　start 与 end 相对当前镜头起点，单位秒。同一镜头内流程条和字幕不能重叠。相邻镜头的底栏发生重叠时，在转场中点交接。太短的字幕请放在转场之外。clean 只隐藏原标题，保留显式 overlays。
- **Manim 可选**　默认 native 无需 Manim。另装 `python -m pip install -r requirements-manim.txt`，将 flow 或 process 的 engine 设为 manim，可使用 Manim 的透明矢量层。[下载 Manim 演示](https://github.com/Ropozi/Design2Video/releases/download/v0.4.0/annotated-manim.mp4)。已在 Python 3.11、Manim 0.22.1 下验证。路径由分镜指定，不执行流体或电路求解。

## 运镜、布光与材质

[查看材质切换动画](docs/studio.gif) · [10 秒高清样片](https://github.com/Ropozi/Design2Video/releases/download/v0.3.0/studio.mp4)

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

直接传入静态模型就能检查零件或生成 4 秒环绕。支持 3DM、GLB、glTF、OBJ。已有网格可通过 rhino3dm 9.2 直接读取，缺失时可在 Windows 调用本机 Rhino 8 进行网格化。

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
- 直接读取 Mesh 和具有完整渲染网格的 Brep、Extrusion。隐藏对象、隐藏图层、参考点线和文字点会记入跳过清单。展开有内嵌定义的块实例。缺网格的 Brep、拉伸体、曲面或 SubD 默认调用本机已授权的 Rhino 8 补齐。CLI 工程可配置 `"rhino":{"quality":"standard","partial":false}`，精度可选 fast、standard、fine、embedded（只读）。仍有失败时默认中止，可检查 rhino.json；仅在接受缺件时启用 partial。未还原完整材质与贴图。
- 升级旧版时更新项目依赖，并将新版 design2video 文件夹复制到技能目录，保留自己的改动。初次安装命令会跳过已存在的目录。

## 运行原版拆装样片

[查看拆装动画](docs/dial.gif) · [分镜参数](design2video/assets/dial.json) · [11 秒 MP4](https://github.com/Ropozi/Design2Video/releases/download/v0.1.0/dial.mp4)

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
| 只改标注、字幕、字体、转场或显示开关 | `compose project.json -o build/speaker` |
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

v0.13.0 支持镜头内的零件变换轨道、静态模型的产品展示、分层拆解、动态剖切和竞赛叙事。当前输出为无声视频。KeyShot 动画渲染、机构求解、流体仿真、旁白和自动碰撞检测尚未实现。分镜抽查及亮度检查不能替代逐帧审阅。

运行 `python -m unittest discover -s tests -v` 检查分镜约束、缓存和真实视频编码。完整 Blender 验证使用上面的内置样片命令。CI 配置覆盖参数、缓存、CAD 读取、转场、视频编码，以及使用固定 Blender 版本的 CPU 实渲检查。

工作流借鉴 [Show Lab / Code2Video](https://github.com/showlab/Code2Video) 的规划、代码执行与视觉复核思路。本项目独立实现，以真实三维模型和可编辑镜头为核心。
