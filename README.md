# 知练 · Zhilian AI Quiz

**基于大模型的文档智能出题与个性化复习系统**。把自己的课件变成中文四选一练习，从选错的答案回到依据，再用新题检验理解。

## [直接打开知练在线版 ↗](https://haoziqier.github.io/zhilian-ai-quiz/)

电脑点击链接，手机也可以扫码。无需下载客户端或注册。第一次打开后，点 **体验示例练习 → 生成练习**，或直接选择自己的 PDF、PPTX 和 ZIP。

<a href="https://haoziqier.github.io/zhilian-ai-quiz/"><img src="assets/online-qr.png" alt="手机扫码打开知练" width="156"></a>

点「添加到桌面」，在手机或电脑上像应用一样打开。首次联网打开并等到「已可离线使用」后，可以断网读资料、练习和复盘。资料解析在浏览器内进行，记录保存在当前浏览器。切换设备前请导出错题。

本地模式提供原文填空与示例变式。大模型出题需要自行配置支持跨域访问的 HTTPS 接口并确认发送。详见[在线使用、安装与备份](docs/getting-started.md#在线版)和[网页版构建说明](docs/pwa.md)。

![知练网页版首页](assets/screenshots/online.png)

## 下载知练

**[Windows 直接下载 EXE](https://github.com/Haoziqier/zhilian-ai-quiz/releases/download/v1.0.0/Zhilian-1.0.0-Windows-x64.exe)　·　[Windows 免安装 ZIP](https://github.com/Haoziqier/zhilian-ai-quiz/releases/download/v1.0.0/Zhilian-1.0.0-Windows-x64.zip)　·　[安卓下载 APK](https://github.com/Haoziqier/zhilian-ai-quiz/releases/download/v1.0.0/Zhilian-1.0.0-Android.apk)**

客户端独立运行，均可免密钥体验。查看 [全部版本与校验值](https://github.com/Haoziqier/zhilian-ai-quiz/releases/latest) 和 [图文使用说明](docs/getting-started.md)。

| 设备 | 打开方式 | 自动保存位置 |
|---|---|---|
| Windows 10 / 11 x64 | 把 EXE 放进独立可写文件夹后双击，或完整解压 ZIP 后双击「知练.exe」。保留启动窗口，浏览器会自动打开 | EXE 旁的 `data` 文件夹 |
| Android 9+，64 位 ARM 或 x86，需较新的系统 WebView | 用系统安装器打开 APK，启动知练，点「选择文件」或「选择文件夹」 | 应用私有空间，卸载会清空 |

**第一次练习**　点「体验示例练习」→「生成练习」→ 第一题选甲 → 查看解析和原文。用自己的资料时，可先选 PDF 或 PPTX，勾选页面生成原文填空题。需要推理题时，在「设置」填写兼容模型接口，再选择「大模型生成」。

**巩固错题**　点「错题本」，按知识点和作答状态筛选，勾选 1–12 题 →「生成专项复练」→「开始巩固」。支持跨练习勾选。程序会读取已保存的相关页，无需再找原文件。换设备时，先「导出错题」，再到另一台设备的「错题本」点「导入记录」。两端独立保存。

<p align="center">
  <img src="assets/screenshots/android-quiz.png" width="28%" alt="安卓答题">
  <img src="assets/screenshots/android-wrong.png" width="28%" alt="筛选并勾选错题">
  <img src="assets/screenshots/android-review.png" width="28%" alt="按知识点生成专项复练">
</p>

![知练的学习空间和导入入口](assets/screenshots/01-home.png)

复习时，课件、习题和作答记录往往分散在三个地方。知练把它们放到一道题的上下文里。学生可以核对页码，备考者可以单练错题，科研初学者可以从自己有权使用的资料中抽取概念。

## 两分钟启动

以下步骤供源码用户使用。准备 Python 3.10+ 和支持 IndexedDB 的现代浏览器。下载并解压源码后，在包含 `app.py` 的目录运行以下命令。仅体验演示时无需安装依赖。

```sh
python app.py --open
```

Windows 也可双击 `start.bat`，macOS / Linux 可运行 `sh start.sh`。默认地址为 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。在启动终端按 Ctrl+C 停止服务。仅在本机使用，不适合转发到公网。

1. 选「体验示例练习」，保留全部 6 页，点击「生成练习」。
2. 第一题选甲。查看为何漏掉零点能，展开逐项解析，点「查看原文」核对高亮公式。
3. 进入「错题本」，勾选第一题，点击「生成专项复练」和「开始巩固」，从能量反推激发序号。回到首轮重答，观察首答分保持不变。

### 导入自己的资料

EXE、ZIP 和 APK 已包含 PDF 解析依赖。源码用户在仓库根目录创建虚拟环境并安装依赖。启动脚本会优先使用本目录的虚拟环境。

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\start.bat
```

**macOS / Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sh start.sh
```

| 输入 | 读取方式 | 注意事项 |
|---|---|---|
| PDF | 按物理页提取文字 | 无文字层的扫描页需预先 OCR。公式、图片和分栏请对照原件 |
| PPTX | 按演示顺序读幻灯片文字 | 含隐藏页，忽略演讲备注和纯图片文字 |
| PPT | 桌面端本机转换成 PDF 再解析 | 需 LibreOffice 命令行或 Windows 演示文稿自动化组件。手机端需预先另存为 PPTX 或 PDF |
| 文件夹、ZIP | 选择文件夹或上传一级 ZIP，遍历其子目录 | 不展开嵌套压缩包，不处理加密文件 |

每批最多 80 份、展开后共 32 MB、600 页、180 万字符，每页保留前 12000 字符。勾选需要的页再生成，建议按讲分批。仅处理可信资料。旧格式转换会启动本机办公组件。

## 当前能力

| 功能 | 状态与边界 |
|---|---|
| 解析和定位 | 已实现。可查看页文字、相对文件名、页序和高亮引句 |
| 示例演示 | 已实现。6 道自编物理题和 6 道配对变式，来源为随仓库提供的分页面演示文本 |
| 规则演示 | 已实现。按上传原文挖空并匹配原词，训练文字识别，复练时调整挖空位置或句子 |
| 模型出题 | 已实现兼容 Chat Completions 的请求与返回校验。需自行配置，真实模型质量依赖服务和资料 |
| 学习与评分 | 已实现。数字键 1–4 作答，回车继续，题号导航、跳过、逐项解析、首答与进度统计 |
| 星级和难度 | 已实现。来源页可识别的习题去重后每条加一星，基础一星、五星封顶。分值按四种难度因素估计，最高五分 |
| 错题和复练 | 已实现。历史、重答、JSON 导入导出、按错次和最近状态排序。模型复练发送错选和理由，演示复练使用本地变式 |
| 可选 Skill | 保留独立的 [Codex 工作流](skills/study-practice/SKILL.md)，可生成含原页图的离线网页，独立软件无需安装 Skill |

![作答页面](assets/screenshots/03-quiz.png)

[运行截图](assets/screenshots/README.md) · [演示脚本](demo/sample-output.md) · [样例题库](eval/sample-questions.json) · [打包与验收](docs/build.md)

## 产品流程

```mermaid
flowchart LR
  A[个人资料] --> C[预览和选页]
  B[自编样例] --> C
  C --> D{出题方式}
  D --> E[本地演示]
  D --> F[确认后调用模型]
  E --> G[结构与引文校验]
  F --> G
  G --> H[答题和判分]
  H --> I[逐项解析与原文]
  I --> J[错题本]
  J --> K[重答]
  J --> L[专项新题]
  L --> G
```

## 架构

```mermaid
flowchart TB
  UI[共享学习界面] <--> IDB[(在线版与源码版 IndexedDB)]
  UI <--> Web[网页端本地解析与命题]
  Web --> Offline[离线缓存与自编样例]
  Web --> Model
  UI <--> API[桌面回环服务 / 安卓应用内桥接]
  API <--> Store[(便携版与安卓本地记录)]
  API --> Parse[解析与页面指纹]
  API --> Quiz[选页 / 校验 / 评分]
  Parse --> UI
  Quiz --> Demo[内置变式与规则]
  Quiz --> Adapter[模型适配器]
  Adapter --> Model[本机或远程模型]
  Skill[可选 Skill] --> HTML[独立练习网页]
```

## 模型配置

两个客户端均可在右上角「设置」填写接口前缀、模型名和可选密钥，点击「应用设置」。设置仅本次打开有效，密钥不随错题导出。Windows 和源码用户也可以使用以下长期配置。

将 `.env.example` 复制为 `.env`，也可使用同名进程环境变量，环境变量优先。填写并重启服务，在「设置」中检查主机和模型状态。下列地址仅示范本地服务的写法，模型名以已安装的模型为准。

```dotenv
ZHILIAN_BASE_URL=http://127.0.0.1:11434/v1
ZHILIAN_MODEL=qwen2.5:7b
ZHILIAN_API_KEY=
ZHILIAN_PROVIDER=本地模型
ZHILIAN_PORT=8765
```

远程地址需使用 HTTPS，填服务给出的 API 前缀，程序追加 `/chat/completions`。需要鉴权时仅在本机设置密钥。未配置时仍可用全部演示功能。地址与模型名齐全表示已配置，连通性需在出题时确认。兼容服务应接受 messages 并返回 choices 中的 JSON 文本。

模型模式会在用户确认后发送候选页的文字片段及复练所需的错题信息。请先移除个人信息并核对资料授权。服务方可能保存请求或计费。演示模式无需外部网络。

## 评测、数据和路线

运行 `python -m unittest discover -s tests -v`。测试覆盖解析顺序、演示题结构、答案边界、引句、错题排序、重复题和本地模拟接口。事实正确性需人工验算，参见 [评测细则](eval/rubric.md) 和 [报告](eval/eval-report.md)。

源码版学习记录保存在当前浏览器的当前源。请固定使用同一地址，避免多标签页同时编辑。迁移到免安装版前请先导出错题。导出包含相关页文本和答题历史，不包含未错题的完整进度。独立软件与 Skill 使用各自的记录格式。

- [x] 本机服务、选页、三种出题路径、原文定位、错题专项和数据导入导出
- [x] Windows 独立运行、Android 系统选文件、应用内错题筛选、跨练习勾选和本地自动保存
- [x] PWA 在线阅读课件、添加到桌面、离线出题与本机错题本
- [ ] 页面图像预览、扫描件 OCR 与数学公式排版
- [ ] 跨页语义去重、题目复核队列、间隔复习
- [ ] 多模型实测与更多经授权的评测样本

## 项目资料

[产品需求](docs/PRD.md) · [研究设计](docs/user-research.md) · [同类工具](docs/competitive-analysis.md) · [技术设计](docs/architecture.md) · [指标](docs/metrics-and-evaluation.md) · [项目摘要](docs/portfolio-summary.md) · [复用与贡献](docs/open-source-guide.md)

个人独立项目。作者负责需求梳理、交互设计、出题与反馈规则、工程实现和评测设计。代码按 [MIT](LICENSE) 授权。使用者保留其输入内容原有的权利和义务。请勿公开传播未获授权的资料、生成内容或学习记录。模型输出供学习辅助，请自行复核。

**GitHub About**

从个人课件生成可查原文的中文选择题，记录错因并生成专项复练。可本机运行，提供无密钥演示和可选模型接口。

**Topics**

`quiz-generator` `ai-education` `document-processing` `personalized-learning` `python` `javascript` `local-first` `study-tool`
