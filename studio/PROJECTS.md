# v0.11.0 · 工程迁移与导演复核

## 从示例开始

完整解压便携包，保留 _internal 文件夹。安装 Blender 5.1、FFmpeg 和 FFprobe。升级前在旧版项目菜单选择「退出本地工作台」。

1. 点「导演与模板」→「打开示例工程」→「竞赛叙事」。8 个示例均创建独立工程。
2. 选第五镜，在「导演参数」里调整标题、剖切目标、轴和行程，点「应用参数」。第七镜可编辑 CMF 方案名称和主色。
3. 点「试渲本镜」。本机 Blender 对首、中、尾三帧做低采样渲染，保留原镜号。在渲染队列查看和下载。单镜预览不混合前一镜的转场。
4. 需要整片检查时选择「渲染分镜预览」。带 framing 的导演镜头会检查主体裁切、焦点可见性和标题碰撞。有构图提醒时，点「应用构图修正」，再试渲一次。修改可撤销。镜头或场景已变化时需重新检查。
5. 「导出视频」可生成无声 H.264 MP4。镜头列表显示素材时长，时间轴显示扣除转场重叠后的全片时长。

## 使用自己的模型

「导演与模板」→「使用当前模型」提供四种类型。产品展示可写设计问题、设计回应、展示重点及优先零件。工业设计竞赛需填写名称、问题和回应，指定优先零件时会添加剖切镜头。书房和听音室需输入产品最长边，单位为米。书房适用范围为 0.6–2.4 米，听音室为 0.12–0.85 米，产品深度不得超过 0.54 米。

「导演参数」可为兼容的镜头新增零件引线、参考尺寸或字幕，也可删除已有标注。精确控制锚点、信号路径和多材质规则时可在 JSON 编辑。动态剖切需要静止且适合布尔运算的几何体。演示模型的截面为概念示意。标注尺寸依赖网格包围盒与比例设置，不用于生产检验。

WebGL 近似显示相机、展开、旋转和切面。室内环境、布尔封口、材质阵列、技术标注、排版和转场以 Blender 及最终合成为准。三帧检查可能遗漏中间帧问题。

## 工程往返

- 无版本号的可编辑 JSON 按旧版格式读入，补全缺失的名称、采样和相机默认值。保存时写入 schemaVersion 1。未知版本会报错，原文件保持不变。旧程序未必能读取新版工程。
- 下载工程 JSON 保留本机模型编号。换电脑时可重新关联源模型。打开 CLI 相对路径工程时，浏览器要求手动选择原文件。请核对模型和零件名称，路径本身无法证明是同一文件。
- 项目菜单中的「导出 CLI 工程包」包含 project.json 和导入的原始模型，内置示例仅包含 JSON。解压后用 CLI 运行。包在工作台数据目录的 exports 中也有副本。分享前确认模型可公开。
- Studio 接受内置模型、自包含 GLB、无外部材质库的 OBJ 和 3DM。外部字体、Logo、HDRI、草图、外置 glTF 资源需走 CLI。Rhino 补网格需目标机具备相应的 Rhino 8 环境。渲染目录里的 job.json 和 timeline.json 是运行记录，请用可编辑 project.json 交换。
- 每工程最多 64 镜、36000 帧，长边上限 3840，最高 60 fps 和 256 采样。HTTP JSON 请求上限为 2 MiB。模型上传走单独接口。

## 在仓库根目录运行

```powershell
python design2video/scripts/d2v.py migrate design2video/assets/competition.json -o build/converted.json
python design2video/scripts/d2v.py board build/converted.json --shot cutaway --audit -o build/review
python design2video/scripts/d2v.py render build/converted.json -o build/film
```

migrate 要求新文件名，已有文件不会被覆盖。若旧 JSON 只保留 Studio 模型编号，追加 --model 指定原始模型。需保持 Rhino 精度设置时优先使用 CLI 工程包。

## 回归验证

```powershell
python -m unittest discover -s tests -v
python tests/manual/render_smoke.py
python tests/manual/project_studio.py
```

第二条用 CPU 实渲，覆盖布尔剖切、中文目录与标题、三维引线、转场、空间和视频解码计数。第三条需要 Playwright 和 Chromium，设置 D2V_STUDIO_EXE 可指定便携程序。CAD 回归样本由测试动态生成，覆盖重复名称、深层中文图层、隐藏父层、薄面、大坐标、反向绕序、单位、块、缺网格和损坏文件。测试集不代表所有 CAD 文件都能正确修复。
