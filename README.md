# citation-Endnote-skill · 逐句选文与 EndNote 插入

**先看每篇文献能证明什么，由作者决定引用哪一篇，再用 EndNote 写入 Word 副本。** 适用于学位论文和期刊稿件的引言补引、方法溯源和讨论部分的证据核查。

[下载离线选文演示](https://github.com/Kevinornot/citation-Endnote-skill/raw/refs/heads/main/demo.html) · [查看高清流程图](workflow.png) · [使用与数据格式说明](references/workflow.md) · [MIT 许可证](LICENSE)

## 使用流程

![从定位原句、核对证据、作者逐句选文，到校验稿件、EndNote 插入、重新打开核验和交付的流程图](workflow.png)

**操作分工**　AI 助手按 [SKILL.md](SKILL.md) 阅读材料、解释证据并等待作者选文。离线页面记录选择，Python 脚本校验版本并生成待插入清单。实际写入由具备桌面操控能力的助手或作者本人在 Word 的 EndNote 插件中完成。

## 一分钟体验

1. 下载上方的 **离线选文演示**，用浏览器打开 `demo.html`。如果浏览器显示源码，请下载 [项目 ZIP](https://github.com/Kevinornot/citation-Endnote-skill/archive/refs/heads/main.zip)，解压后双击根目录的 `demo.html`。
2. 在 C001 勾选 R001 和 R002，在 C002 点“跳过此句”，在 C003 点“换一批”。查看“我的选择”，也可以清空后重选。
3. 点“复制选择结果”并粘贴到原对话，或点“下载选择文件”并回传 JSON。关闭或刷新页面前先保存。演示稿和文献均为虚构，演示不会修改 Word 或 EndNote。

| 示例位置 | 作者的决定 | 助手如何处理 |
|---|---|---|
| C001 · 碱性条件下两种滤料的除磷率比较 | 选 R001 和 R002 | 两篇支撑同一分句，在清单里合为一组 |
| C002 · 出水磷浓度及其可能原因 | 跳过 | 保留原有 R005，不新增引文 |
| C003 · 表面电荷是否为唯一原因 | 换一批 | 标记需要重新检索，由助手查找能区分不同解释的文献，再交给作者选择 |

也可以直接回复一行文字。C 编号代表原句位置，R 编号代表候选文献，两者都与 Word 里显示的参考文献序号分开。

> C001 选 R001、R002，C002 跳过，C003 换一批。

## 如何判断一篇文献该引在哪里

以演示中的 C002 为例，原句是“柱实验中，滤料甲的出水磷浓度较低，可能与表面电荷有关”。R004 只测了出水浓度，因此仅能放在“出水磷浓度较低”之后。放到整句末尾，容易让读者误以为这篇文献也测过表面电荷。

| 证据效力 | 阅读时核对什么 | 选文规则 |
|---|---|---|
| 直接支撑 | 原文是否在相应条件下报告了该比较或结论 | 可选择完整原句或明确片段 |
| 部分支撑 | 哪个分句有数据，哪个分句仍需证据 | 只对标出的片段开放选择 |
| 背景支撑 | 是否只说明研究背景或一般规律 | 仅用于已标明的背景表述 |
| 不支持 | 研究对象、方向、机制或适用条件是否冲突 | 只展示原因，不能勾选 |
| 待核验 | 是否只有题录，或缺少可复查的发现 | 补读原文并更新清单后再选 |

证据效力随原句而变。同一篇论文可以支撑“存在相关性”，却无法单独证明“唯一原因”。需要引用具体数值、方法条件或机制时，回到全文的页码、图表或小节核实。作者未选的位置保持待选，助手不会默认采用排名第一的文献。

## 在自己的稿件中使用

### 1. 准备环境

| 目的 | 需要准备 |
|---|---|
| 体验离线勾选 | 浏览器和随附的 `demo.html` |
| 生成自己的选文页和清单 | Python 3.10 或更高版本，仅用标准库，以及按原稿整理的候选 JSON |
| 由助手查证和选文 | 能读取技能目录的 AI 助手，原稿、文献库导出文件或可核实的文献来源 |
| 实际插入动态引文 | 桌面版 Word、可用的 EndNote Cite While You Write 插件和目标文献库。由助手操作时还需桌面控制权限 |

下载并解压项目，或运行以下命令。保留目录结构，让使用的助手读取根目录的 [SKILL.md](SKILL.md)。支持本地技能的环境可将完整文件夹放入其技能目录，调用名为 `$citation-endnote-skill`。也可以在助手能读取的项目目录中直接指定这个文件。

```bash
git clone https://github.com/Kevinornot/citation-Endnote-skill.git citation-endnote-skill
cd citation-endnote-skill
```

### 2. 向助手提出要求

> 使用 $citation-endnote-skill 检查我提供的 Word 稿件第五章，优先从指定 EndNote 库中找文献。每处列出原句、2–4 篇合适的候选文献、DOI、原文定位、证据效力和不能支持的部分。没有合适文献就标明缺口。先给我逐句选文页，等我选完再在副本里用 EndNote 插入。保留已有引文和当前样式。

可以只给几句话做候选比较。实际插入时需要明确的 Word 原稿、插入位置和目标库。同一篇文献要在多个位置引用时，要分别指定位置。换一批只处理对应原句，也可以直接提供 DOI 供核对。

### 3. 核对结果

助手先核对原稿、候选文献和选择是否属于同一批次。确认后在副本中通过 **Insert Citation** 插入，保留已有动态引文及其页码、前后缀。再运行 **Update Citations and Bibliography**，保存并重新打开副本，用 **Edit & Manage Citation(s)** 逐处复核实际记录和书目。

- **稿名_EndNote.docx** 保留原稿中的已有引文、批注和修订。更新书目后显示序号可能变化，按题名和 DOI 复查。
- **稿名_选文与支撑性说明.txt** 按原句列出选择、证据位置、支撑范围、实际显示和核验结果。

无法访问桌面应用时，只交付待插入清单并说明原因。已插入但未能回读的项目单独标记为待核验。没有通过插件核验的项目不计入已完成数。

## 本地运行与测试

在仓库根目录运行。自带的演示无需真实稿件，生成的页面可以自行改名。输出文件名必须是新文件名，以免覆盖旧结果。

```bash
python scripts/citation_picker.py preview references/demo.json my-preview.html
```

用浏览器打开 `my-preview.html`，选择后下载 JSON，另存为 `demo-choices.json`，放在仓库根目录，然后运行以下命令。

```bash
python scripts/citation_picker.py plan references/demo.json demo-choices.json demo-plan.json
python -m unittest discover -s tests -v
```

演示输出只标记“演示选中”。正式任务请根据[候选清单字段及操作步骤](references/workflow.md)创建独立的 `pool.json`，设置 `demo` 为 `false`。以下示例将真实材料保存在仓库外的同级私有目录 `private` 中。两次运行应使用同一份未改动的原稿。

```bash
python scripts/citation_picker.py preview ../private/pool.json ../private/pick.html --docx ../private/draft.docx
python scripts/citation_picker.py plan ../private/pool.json ../private/choices.json ../private/plan.json --docx ../private/draft.docx
```

第一条命令完成后，先打开选文页，再将作者下载的选择文件保存为 `../private/choices.json`。如提示批次变化，请核对稿件与候选，重新生成页面并对变化处确认。脚本检查文件与选择的对应关系，无法判定论文结论是否真实，也不会自行检索、导入文献或操控 Word。

## 隐私与许可

选文页在本地运行。为供离线查看，生成的 HTML 含有原句、题录、证据摘要等材料。请把它和原稿、文献库、选择记录、核验结果一起保存在私有目录。公开反馈问题时请使用虚构示例。

项目采用 [MIT 许可证](LICENSE)，允许使用、修改、分发和商业使用，需保留版权和许可声明。项目不附带 Word、EndNote 软件、真实文献库或论文全文。
