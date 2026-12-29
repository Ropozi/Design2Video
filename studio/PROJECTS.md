# v0.13.0 · AI 导演与参考节奏

1. 打开分件模型或「产品理解」示例。需要展示具体卖点时，先确认产品档案中的零件绑定并生成卖点分镜。导演只调整已有内容，无法从文字验证功能。普通单镜模型生成全片至少 6 秒。
2. 在相机面板点「锁定镜头」可防止导演修改这镜的参数和时长。前面镜头时长的变化仍会移动它的入点。锁定不限制手动编辑。
3. 左侧点「AI 导演」，填写全片要求。默认离线规则识别镜号、秒数、机位、风格、运镜与节奏。「本机 AI」使用本机 Ollama，只发送文字、镜名、镜号和用途。优先使用已安装的 Qwen3 14B，也支持 Qwen3、Qwen2.5、Gemma 3、Llama 3.1/3.2 的本地 GGUF 模型。服务未运行时尝试临时启动。无兼容模型或推理失败时会提示，可手动切换规则。不会自动下载模型。
4. 全片可选 MP4、MOV、M4V 或 WebM 参考片，Studio 限 512 MiB。FFmpeg 每秒采样 5 帧，最多 180 秒。临时视频处理后删除。根据估计硬切的相对时长、亮度、冷暖和画面变化调整提案。快速运动和闪光可能被误判，未检出硬切时只参考影调和画面变化。不会复制画面、配乐或三维机位。
5. 比较各方案的分镜、时长与相机参数。重复方案自动合并。点「应用方案」才写入工程，支持撤销。右侧「改这一镜」可输入“低机位慢推，延长一秒”。文字指定镜号时也会限制为单镜。用「试渲本镜」检查遮挡、字幕与裁切，再导出。
6. 命令行使用空输出目录。可选参数 --local 启用本机 AI，--reference 指定参考片，--shot 从 1 开始，--seconds 覆盖文字时长。proposals.json 保存解析结果和统计，option-*.json 是独立的工程文件，外部模型仍需保留原路径。

```powershell
python design2video/scripts/d2v.py story design2video/assets/product-profile.json --prompt "12秒暗场，突出旋钮滚花，低机位慢推" -o proposals
python design2video/scripts/d2v.py board proposals/option-1.json --audit -o review
python design2video/scripts/d2v.py render proposals/option-1.json -o final
```

## v0.12.0 · 产品理解与工程复核

## 先把卖点绑定到真实零件

1. 打开「导演与模板 → 打开示例工程 → 产品理解」。三维模型载入后点顶栏「产品理解」。内置 Dial 示例有两条已确认卖点和一条未确认的防水备注。备注不生成镜头。
2. 「档案」可编辑产品名、使用者、场景、设计问题和要保留的镜头。锁定镜头保留时长和机位。请先移除锁定镜头的入场转场。改动原卖点或拍摄目标后要先解锁。
3. 「模块」按父级、图层、角色或名称提出建议。点名称定位，在树或三维视图中选择后可替换、并入或拆分。只更新产品档案，不更改模型几何。
4. 「状态」可手动建立对象集合或确认空间候选，选择各组是状态、方案还是独立产品。共用零件可加入多组。单组范围只用于该组的分镜及新装配。要对比两个状态，请先选「全部 · 可对照」。没有已知轨道时只切镜，不推断运动。
5. 「卖点」选择已确认模块、手选零件、整机或两组状态。点击「确认绑定」。没有结构依据的性能描述请保留为备注。确认代表设计师认可拍摄对象，不等同于性能验证。
6. 设置时长和展示类型，点「预览分镜草案」，检查拍摄依据与跳过的条目。应用时保留锁定镜头。首次从旧工程创建产品档案会另存副本，之后可撤销已应用的修改。关闭面板会丢弃未应用的草稿。
7. 点击「试渲本镜」检查首、中、尾帧。多件目标用全组范围检查构图，并对最多 5 个较大网格做射线抽查，微小或空心结构需要人工复核。重新导入后若标识或源指纹变化，先重新确认失效条目再生成。

产品档案使用 schemaVersion 2，普通工程继续使用 1。Studio 的产品理解面板会使用已加载的本地库存。CLI 的 analyze 命令从模型生成 product.json、inventory.json、modules.json、states.json、evidence.json 和 review.md。对照库存填写 product.json，确认后通过 --profile 传入 direct 或 compete。请勿同时传入 --brief。

```powershell
python design2video/scripts/d2v.py analyze design2video/assets/product-profile.json -o build/profile-check
python design2video/scripts/d2v.py direct design2video/assets/dial.json --profile build/profile-check/product.json --seconds 15 --plan-only -o build/new-plan
python design2video/scripts/d2v.py render design2video/assets/product-profile.json -o build/dial-demo
```

命令行使用产品档案规划时输出 bindings.json。render 导出 events.json，含镜头、标注与装配落位的零起始帧号，endExclusive 不含结束帧。该文件只记录事件，成片仍为无声视频。

## 从示例开始

完整解压便携包，保留 _internal 文件夹。安装 Blender 5.1、FFmpeg 和 FFprobe。升级前在旧版项目菜单选择「退出本地工作台」。

1. 点「导演与模板」→「打开示例工程」→「竞赛叙事」。9 个示例均创建独立工程。
2. 选第五镜，在「导演参数」里调整标题、剖切目标、轴和行程，点「应用参数」。第七镜可编辑 CMF 方案名称和主色。
3. 点「试渲本镜」。本机 Blender 对首、中、尾三帧做低采样渲染，保留原镜号。在渲染队列查看和下载。单镜预览不混合前一镜的转场。
4. 需要整片检查时选择「渲染分镜预览」。带 framing 的导演镜头会检查主体裁切、焦点可见性和标题碰撞。有构图提醒时，点「应用构图修正」，再试渲一次。修改可撤销。镜头或场景已变化时需重新检查。
5. 「导出视频」可生成无声 H.264 MP4。镜头列表显示素材时长，时间轴显示扣除转场重叠后的全片时长。

## 使用自己的模型

「导演与模板」→「使用当前模型」提供四种类型。产品展示可写设计问题、设计回应、展示重点及优先零件。工业设计竞赛需填写名称、问题和回应，指定优先零件时会添加剖切镜头。书房和听音室需输入产品最长边，单位为米。书房适用范围为 0.6–2.4 米，听音室为 0.12–0.85 米，产品深度不得超过 0.54 米。

「导演参数」可为兼容的镜头新增零件引线、参考尺寸或字幕，也可删除已有标注。精确控制锚点、信号路径和多材质规则时可在 JSON 编辑。动态剖切需要静止且适合布尔运算的几何体。演示模型的截面为概念示意。标注尺寸依赖网格包围盒与比例设置，不用于生产检验。

WebGL 近似显示相机、展开、旋转和切面。室内环境、布尔封口、材质阵列、技术标注、排版和转场以 Blender 及最终合成为准。三帧检查可能遗漏中间帧问题。

## 工程往返

- 无版本号的可编辑 JSON 按旧版格式读入，补全缺失的名称、采样和相机默认值。没有产品档案时保存为 schemaVersion 1。未知版本会报错，原文件保持不变。旧程序未必能读取新版工程。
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
