# 从原文核验到 EndNote 插入

使用 Python 3.10 或更高版本，在项目根目录运行。仅需标准库。将稿件、原始题录、选文页和回复保存在私有目录。所有输出都使用新文件名。

## 1. 逐篇查证

1. 打开 DOI 对应的期刊页或 PubMed 记录，核对论文身份及出版状态。优先使用正式发表版本。检查更正、撤稿和关注声明。无法确认时暂停该篇。
2. 取得原文，核实研究对象、处理、对照、指标、单位和研究时段。把结论对应到图表、页码或章节。记录实际核对日期。对同一篇在不同分句中的用途分别审读。
3. 从独立来源获取题录。不得把候选数据重新包装成核验文件。题录字段相符不能证明研究结论，脚本也不能鉴定本地文件来源或确认所有出版状态变更。
4. 逐字比对原稿和拟引用分句，检查已有引文。只读到题录或摘要时设为“待核验”，不得以摘要代替全文。找不到证据时可以保留空候选列表。

## 2. 准备独立题录

| 方式 | 操作 |
|---|---|
| 本地 Crossref JSON | 从 [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) 取得单篇 `/works/{DOI}` 的原始响应，连同外层的 `message` 保存为对应编号文件，如 `R001.json`。例如可查看 [Lin 等的记录](https://api.crossref.org/works/10.3390/w13152112)。 |
| 本地 JATS XML | 保存期刊或全文数据库提供的单篇 `article` 文件，如 `R001.xml`。需有 `front` 中的题录、作者、发表日期和相应 DOI 或 PMID。EndNote 导出 XML 的格式不同，不能直接代替。 |
| 在线 Crossref | 在授权允许联网查询 DOI 时使用 `--crossref`。只请求对应的 DOI，不会上传原稿、原句或文献库。PMID 需要本地 JATS XML。 |

本地文件置于同一目录，名称与 R 编号完全一致。一个编号只放一份。可以同时指定 `--records` 和 `--crossref`，仅对没有本地记录的 DOI 发起查询。文件错误或题录冲突不会触发在线替换。默认不联网。查询超时、缺少原始记录、遇到撤回或关注声明标记时，该篇不可选。

当前自动比对支持带 DOI 或 PMID 的期刊论文。其他资料保留原始出处，单独列为待人工核对。不要给没有 DOI 的资料编配 DOI。作者姓名与期刊全称按原始题录填写，遇到缩写、译名、不同版本、在线发表年与卷期年不同等情况，先查出版方说明。程序识别正式或在线发表年份，不能自行决定稿件该用哪一个年份。

## 3. 整理候选清单

参照 [demo.json](demo.json) 的字段另建 `pool.json`。示例的 `demo_only` 标记、文献编号、核验日期和作者选择不能直接挪到正式稿。旧版的单个 `citation` 字符串无法提供逐项核对所需的题录信息。

| 对象 | 必填内容与填写方法 |
|---|---|
| 稿件 | `demo` 设为 `false`，`document` 填含扩展名的原始 Word 文件名。另填 `version`、`library` 和 `style`。 |
| `references` | 每篇一条。填写 `id`、`identifier`（DOI 或 `PMID:数字`）、`title`、`authors`（按原顺序列出全名的数组）、`year`（整数）、`journal`。有卷号、期号、页码或文章号时分别以字符串填入 `volume`、`issue`、`pages`。 |
| 核查出处 | `full_text` 填实际阅读的原文 HTTPS 链接，`verified_on` 为核对题录日期，格式为 YYYY-MM-DD。程序检查链接格式及可识别的 DOI 冲突，不能确认所有网页的实际内容。 |
| `claims` | 每个位置填写 `id`、`anchor`（章节和段落等定位信息）、`sentence`（原句）、`existing`（当前位置已有文献的编号数组）和 `candidates`（候选数组）。同一位置只列一次。 |
| 候选与证据 | 填写 `ref`、`support`、`access`、`location`、`finding`、`boundary`，分别记录编号、支持程度、阅读范围、原文定位、具体发现和适用范围。实际核对全文后，`access` 填“全文”，`reviewed_on` 填此次证据复核日期。 |
| 引用片段 | `target` 是在原句中只出现一次的连续片段。直接支撑可省略，默认对应整句。部分支撑和背景支撑必须写明具体片段，不能把整句填回。 |

`support` 仅接受“直接支撑”“部分支撑”“背景支撑”“不支持”“待核验”。最后两类只展示，不能选。缺少核验日期或必要证据的记录也不能选。程序只检查字段与配对，不能代替原文审读。

同一论文用同一 R 编号。每个 C 编号的原句需在正文中唯一出现，位置不可重叠。原句重复时补入相邻文字，再用 `target` 精确定位。脚本读取 Word 主文档的段落文本，遇到常见参考文献标题、书目域或书目样式即停止。复杂分节、修订、文本框和特殊域须在 Word 中复查。自动定位失败时不得猜测位置。

## 4. 生成页面，等待作者选择

```bash
python scripts/citation_picker.py preview ../private/pool.json ../private/pick.html --docx ../private/draft.docx --records ../private/records
```

将选文页交给作者，等待明确回复。可多选、跳过或换一批。页面不保存历史选择。将作者下载的 JSON 保存为 `../private/choices.json`。如作者只回复文字，先核对该页批次与编号，按作者原意记录。JSON 顶层仅含 `batch` 和 `choices`。前者取本轮命令输出的完整值，后者以 C 编号为键，值为所选 R 编号数组、`skip`、`search` 或 `pending`。没有回复的位置保持待选。

## 5. 重新比对并生成清单

```bash
python scripts/citation_picker.py plan ../private/pool.json ../private/choices.json ../private/plan.json --docx ../private/draft.docx --records ../private/records
```

两次运行使用同一份原稿、候选清单和题录比对方式。计划生成前会重新检查。批次不符或选择包含不可选记录时，不生成待插入清单。找出变化原因，重新生成页面，只对有变化或歧义的位置请作者确认。不得改写批次值绕过检查。

## 6. 插入与交付

仅处理正式清单中“已选待插入”的条目。在 Word 原稿副本逐项复查章节、原句、已有域和库记录。按 `groups` 中的 `target` 定位，同组的 `sources` 一起插入。保留 `preserve` 列出的已有引文和稿件中的其他旧引文。未选、跳过或要求重新检索时不修改。

通过 EndNote 的 Insert Citation 插入，执行 Update Citations and Bibliography。保存、关闭、重新打开，再用 Edit & Manage Citation(s) 核对实际记录和书目。交付 Word 副本和逐句说明，列出来源、核对日期、证据位置、支持范围、作者决定、实际显示和插件复核状态。没有完成插件复查时，不得报告已核验插入。

## 不使用稿件的演练

```bash
python scripts/citation_picker.py preview references/demo.json preview.html
python scripts/citation_picker.py plan references/demo.json demo-choices.json demo-plan.json
```

两条命令之间，打开页面完成选择，将下载的 JSON 另存为 `demo-choices.json`。演练使用公开论文的预先核对结果，不触发在线查询。输出标记为“演示选中”，不能用于正式插入。
