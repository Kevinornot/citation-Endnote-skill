# citation-Endnote-skill · 逐句选择文献与核对引文

核对每篇论文的题录和原文，标明它能支持的句子或分句。作者选好篇目后，才在 Word 副本里通过 EndNote 插入动态引文。

[下载选文演示](https://github.com/Kevinornot/citation-Endnote-skill/raw/refs/heads/main/demo.html) · [下载项目 ZIP](https://github.com/Kevinornot/citation-Endnote-skill/archive/refs/heads/main.zip) · [使用说明](references/workflow.md) · [助手操作要求](SKILL.md)

![从定位原句、核对候选文献、作者选文到插入并重新打开核验的流程](workflow.png)

## 用 6 篇公开论文体验选文

用浏览器打开下载的 `demo.html`，或解压项目后双击同名文件。页面内的中文句子是根据论文内容写的概述。每篇都有 DOI、原文链接、图表或章节、研究结果和适用范围。勾选、复制和下载均在本地完成，打开来源链接时才会访问外部网站。

| 位置 | 可以尝试的操作 | 核对重点 |
|---|---|---|
| C001 · 沉积物磷形态 | 勾选 R001 和 R002 | 两篇都报告表层 BD-P 降低。R005 报告的是磷酸盐通量，不能在此处勾选。 |
| C002 · 沉积物释磷通量 | 选 R004，或点“跳过此句” | R004 只支持 Mona Lake 的总磷结果。Jordan Lake 的磷酸盐结果已关联 R005，原引文保留。 |
| C003 · 蓝藻水华 | 分别选 R003、R006，或点“换一批” | 前半句讨论河流总磷负荷与水华强度的关系，后半句讨论水华的季节变化。两篇的引用位置不同。 |

点“我的选择”下的复制或下载按钮，关闭页面前保存结果。演示只记录选择，不关联稿件或文献库。C 编号代表位置，R 编号代表篇目，均与 Word 显示序号和 EndNote 记录号分开。

### 逐篇复查原文

以下记录于 2026 年 12 月 20 日对照期刊页面或公开全文核对。文献原题、作者顺序、卷期和页码或文章号见[完整题录与逐句说明](references/demo.json)。

| 编号 | 论文与 DOI | 原文位置与适用范围 |
|---|---|---|
| R001 | [Lin 等，2021，Water](https://www.mdpi.com/2073-4441/13/15/2112) · [10.3390/w13152112](https://doi.org/10.3390/w13152112) | 图 1。培养 28 天后，处理组 0–5 cm 沉积物的 BD-P 低于对照组。 |
| R002 | [Liu 等，2024，Water](https://www.mdpi.com/2073-4441/16/5/641) · [10.3390/w16050641](https://doi.org/10.3390/w16050641) | 图 5。单独投加镧改性膨润土后，0–20 mm 和 20–100 mm 沉积物的 BD-P 变化方向不同。 |
| R003 | [Stumpf 等，2012，PLOS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0042444) · [10.1371/journal.pone.0042444](https://doi.org/10.1371/journal.pone.0042444) | 表 3、图 5B。图中回归线只针对发生水华的年份。 |
| R004 | [Ogdahl 等，2014，Journal of Visualized Experiments](https://pmc.ncbi.nlm.nih.gov/articles/PMC4143148/) · [10.3791/51617](https://doi.org/10.3791/51617) | 图 1、表 1。比较有氧与无氧条件下的最大表观总磷通量。 |
| R005 | [Zeller 与 Alperin，2021，Water Research X](https://pmc.ncbi.nlm.nih.gov/articles/PMC7974025/) · [10.1016/j.wroa.2021.100095](https://doi.org/10.1016/j.wroa.2021.100095) | 图 6。无氧时处理组磷酸盐通量低于对照，有氧时组间差异不显著。 |
| R006 | [Wynne 与 Stumpf，2015，Toxins](https://www.mdpi.com/2072-6651/7/5/1649) · [10.3390/toxins7051649](https://doi.org/10.3390/toxins7051649) | 图 3、图 4。2002—2014 年卫星资料反映多年平均季节变化。 |

## 在自己的论文中使用

下载项目并保留目录结构，或运行以下命令。请让助手读取根目录的 [SKILL.md](SKILL.md)。

```bash
git clone https://github.com/Kevinornot/citation-Endnote-skill.git citation-endnote-skill
cd citation-endnote-skill
```

> 使用 $citation-endnote-skill 检查第五章。优先从指定的 EndNote 库中选文，逐篇核对题录和原文。标出每篇能支持的分句、原文位置及局限。缺少证据的地方留空。先给我选文页，等我选完再用 EndNote 在 Word 副本中插入，保留已有引文和原样式。

1. **核对题录。** 将候选与独立取得的 Crossref 单篇记录或出版方 JATS XML 对照。脚本检查 DOI 或 PMID、题名、作者顺序、期刊、年份及已填的卷期页码。缺记录、字段冲突或查询失败时，对应文献不能勾选。
2. **复核原文。** 逐句查看方法、结果和图表。只读到摘要、缺少原文位置或没有复核日期时不能新增引文。判断原文能否证明该句，仍需实际阅读。程序无法鉴定本地题录的来源，也无法自动判断论文结论。
3. **由作者选择。** 可以多选、跳过或换一批。脚本在生成清单时重新核对题录、原稿及选择批次。已有引文保留。未经选择的记录不会新增。
4. **插入后复查。** 作者或能操作桌面的助手在 Word 副本中使用 EndNote 插件插入并更新书目，保存、关闭、重新打开后逐条核对。脚本只生成清单。无法操作插件时须说明尚未插入。

## 本地运行

需要 Python 3.10 或更高版本，只使用标准库。在仓库根目录运行，输出使用新的文件名。

```bash
python scripts/citation_picker.py preview references/demo.json preview.html
python -m unittest discover -s tests -v
```

打开 `preview.html`，将下载的选择文件另存为 `demo-choices.json` 后运行以下命令。

```bash
python scripts/citation_picker.py plan references/demo.json demo-choices.json demo-plan.json
```

正式稿按[字段说明](references/workflow.md)另建候选清单。旧清单只有自由文本题录的条目需重新核对。请将稿件、原始题录和选择记录保存在仓库以外的私有目录中。

```bash
python scripts/citation_picker.py preview ../private/pool.json ../private/pick.html --docx ../private/draft.docx --records ../private/records
python scripts/citation_picker.py plan ../private/pool.json ../private/choices.json ../private/plan.json --docx ../private/draft.docx --records ../private/records
```

两次运行之间先让作者选文并保存选择文件。默认不联网。明确允许 DOI 查询时，两条命令均可使用 `--crossref`。脚本只向 [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 发送要查的 DOI，不上传原稿或文献库。选文页包含原句和题录，请勿公开真实稿件生成的页面。

项目采用 [MIT 许可证](LICENSE)。不附带 Word、EndNote 软件、私人文献库或论文全文。
