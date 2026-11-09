# DDL Desk · 会议与期刊专题征稿

可嵌入 Notion 的静态页面。明确的截止时刻统一显示为上海时间，打开页面后每秒重算倒计时。期刊专题不按研究方向筛选：交叉学科、图学习、黎曼几何、分子、图像、教育等主题，只要出现在接入的期刊征稿来源中，都可收录。

当前默认名单：

- 会议：ICML、ICLR、NeurIPS（兼容 NIPS）、KDD、AAAI、WWW、CVPR、SIGIR、ICDM、BIBM。
- 期刊：TPAMI、TKDE、IJCV、JMLR、Artificial Intelligence、TIP、TMM、TVCG，以及 PR。
- 期刊按 CCF 第七版正式目录核对；PR 为用户明确指定的单位例外，界面保留 **CCF B · 单位按 A 计**。
- **Workshop 追踪已停用**：不请求 Workshop 聚合接口，不显示原有 Workshop 条目，不继续检查其列表。

界面为 HTML/CSS/JavaScript，同步脚本使用 Python 标准库、Node 和 curl，无前端安装步骤、数据库或模型 API Key。

## 上传 GitHub

1. 新建公开仓库，例如 `my-ddl-desk`，默认分支为 `main`。
2. 解压 ZIP，把项目里的 `dist`、`scripts`、`config`、`tests`、`.github` 和根目录文件上传到仓库根目录。确认能看到 `.github/workflows/deploy.yml` 和 `dist/index.html`。不要只上传 ZIP，也不要再套一层文件夹。
3. 在 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
4. 在 **Actions → Refresh deadlines and deploy Pages** 点击 **Run workflow**。如果首次上传时还没启用 Pages，设置好后重新运行。
5. 运行成功后，从任务部署结果或 Settings → Pages 打开 HTTPS 地址。通常为 `https://你的用户名.github.io/my-ddl-desk/`。

macOS Finder 按 `⌘⇧.` 可显示 `.github` 等隐藏文件。工作流使用 GitHub 自带权限，无需配置个人 Token 或 Notion Token。[GitHub Pages 官方流程](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

## 嵌入 Notion

在部署后的网页点击「复制嵌入链接」，到 Notion 输入 `/embed`，粘贴链接。可以直接使用以下形式：

```text
https://你的用户名.github.io/my-ddl-desk/?embed=1
https://你的用户名.github.io/my-ddl-desk/?embed=1&kind=journal
https://你的用户名.github.io/my-ddl-desk/?embed=1&kind=journal&conf=TPAMI,TKDE,PR,IJCV
https://你的用户名.github.io/my-ddl-desk/?embed=1&theme=dark
```

不加 `kind`、`conf` 时默认显示会议与期刊的全部内容。上面的后两类链接只适用于有意筛选期刊的嵌入；链接限定了名单时，页面会提示并提供「查看全部会议与期刊」。

`conf` 可混用会议与期刊简称；`kind` 支持 `all`、`main`、`track`、`journal`、`competition`、`discoveries`。主题为 `auto`、`light`、`dark`。Notion 需要已发布网页地址，不能使用仓库页面或本机 localhost。[Notion 嵌入说明](https://www.notion.com/help/embed-and-connect-other-apps)

## 怎样发现和更新征稿

- **会议日期**：同步 CCF Deadlines；保留已配置的 WWW、KDD、PAIEC 官网适配器。新增普通 CFP 链接也可进入「官网动态」。这里没有通用的所有会议赛道解析器。
- **期刊索引**：检查 IEEE Computer Society 征稿总页、IJCV 官方 Collections、JMLR Active 专题列表、IEEE SPS 专刊列表、PR 与 Artificial Intelligence 的出版社征稿页。按期刊身份匹配，不用研究主题作为筛选条件。
- **新专题**：从索引发现活动入口并收录。IJCV 的专题名称即使不包含 Special Issue，也会进入列表。
- **同网址内容变化**：保存规范化正文的摘要校验值与逐行哈希。下次检查发现变化时，进入「官网动态」。首次检查建立基线，不声称刚刚发布了所有旧专题。变化列表保留最近 120 项。
- **投稿条件**：识别部分明确的 `by invitation only` 等表述，标记限制；未识别到时保留“待核对”。普通的“邀请作者投稿”不会被判断为仅限邀请。
- **失败回退**：从上次发布的 JSON 恢复已知条目、日期和监测基线；某个来源失败时保留旧值，成功核对时间不冒充为本次时间。网页可展开「征稿来源与检查情况」。

GitHub Actions 每 6 小时检查索引，Cron 为 `17 */6 * * *`（UTC）。专题详情每次最多检查 32 个，优先当前征稿，随后按上次尝试时间轮询；因此单个详情页的再次检查可能超过 6 小时。网页每 5 分钟读取本站 JSON，倒计时每秒本地计算，彼此独立。

计划任务可能延迟，公开仓库连续 60 天无活动时还可能被停用。页面数据超过 36 小时会提示手动运行 Actions。[GitHub schedule 说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

## PR 与出版社访问限制

PR 按用户单位的 A 类绩效口径纳入，同时保留 CCF B 分类。其他默认期刊均已对照 CCF 2026 年第七版正式目录核实，证据见 `evidence/journal-ranks.json`。分类页可能仍显示旧版内容，本项目以正式 PDF 为依据。[CCF 正式目录](https://www.ccf.org.cn/Academic_Evaluation/By_category/)

本机实测 PR、Artificial Intelligence 的 ScienceDirect 征稿入口返回 HTTP 403。更新器会继续重试，不绕过验证码。PR 同时检查 Conference Partner 的公开征稿汇总页，提取专题名称、截止日期和可用的出版社链接，标记 **征稿汇总 · 待官网核对**。这类线索不能等同于出版社已经核实的征稿，也不因缺少时区而被强行做成倒计时。

现有来源并不能保证收齐期刊在任意其他网站、PDF 或社交媒体发布的全部征稿。此版本不会自动阅读 PDF 附件，不运行 JavaScript 渲染的期刊页面。TPAMI、TKDE 的总索引没有匹配到新专题时，会显示相应来源检查结果，不把常规滚动投稿包装成有固定截止日的 special issue。

## 日期与倒计时

- 明确日期、时刻和时区：转为 UTC，网页以 `Asia/Shanghai` 显示并每秒计算 `截止 UTC − Date.now()`。页面从后台返回时会重新校正。
- 官网只有日期：保留“2027-01-01”这样的原始日期，标明时刻或时区待确认，不假定午夜、AoE 或访问者本地时区。
- 只有日期的条目可按日期排序；此排序不代表已确认一个 UTC 截止瞬间。
- AoE / UTC−12 转上海加 20 小时。PT 按具体日期处理洛杉矶夏令时；PST、PDT 是明确固定偏移。
- 同一行出现旧、新两个日期时，不由通用提取器擅自选一个。已确认的复杂页面可写专用适配器或人工补充。
- 已关闭专题默认隐藏；勾选「包括已截止」可以查看。期刊专题可能仅限受邀论文、会议扩展稿或特定稿件类型，原文入口和识别到的条件随条目保留。

## 配置与人工补充

`config/sources.json` 中的 `journal_monitor.journals` 是期刊名单，`sources` 是索引入口，`detail_batch_size` 控制每次详情检查数量。`topic_filter` 默认为空；实现不按研究方向过滤。更新器拒绝未列为 CCF A 的新期刊，PR 必须同时带有 `explicit_exception: true` 和 `institution_rank: A` 才允许加入。

`workshops_enabled` 为 `false`。保留原 Workshop 数据适配代码和许可文件，方便未来明确要求恢复时使用；默认工作流不调用它。

已人工核实的单条活动可加入 `config/extra-events.json`。以下日期仅为格式示例：

```json
[
  {
    "id": "verified-journal-example",
    "conference": "TPAMI",
    "year": 2027,
    "title": "自己核实的期刊专题名称",
    "kind": "journal",
    "url": "https://example.org/cfp",
    "verified_at": "2026-11-07T00:00:00Z",
    "milestones": [
      {"kind": "paper", "label": "全文截止", "local": "2027-01-15 23:59:59", "timezone": "AoE"}
    ]
  }
]
```

## 本机运行

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory dist
```

打开 `http://127.0.0.1:8765/`。同步需要 Node 22+、Python 3.9+、curl 和系统时区数据库；Actions 已配置 Node 22、Python 3.12。

```sh
python3 scripts/update_data.py
python3 -m unittest discover -s tests -v
node --test tests/*.test.mjs
```

本机使用代理时可临时设置 `DDL_PROXY=http://127.0.0.1:7897`，前提是该端口确有代理运行。不要把本机代理写进 GitHub 工作流。

## 文件与验证

- `dist/`：发布的静态站点，含可直接使用的数据快照。
- `scripts/update_data.py`：会议同步与整合。
- `scripts/journal_monitor.py`：期刊索引发现、日期提取、正文变化与持久队列。
- `scripts/timezones.py`：时区转换。
- `config/`：会议、期刊、来源与人工补充。
- `.github/workflows/deploy.yml`：定时更新和 Pages 发布。
- `evidence/`：本次读取状态、分类核对和验证摘要。
- `docs/`：当前工程状态、配置和数据格式。
- `RESEARCH.md`：本次来源调研、已验证能力与限制。

本包是本地交付，尚未创建或部署用户的 GitHub 仓库。通用网页和 iframe 可在本机验证；实际 Notion 客户端需在发布 HTTPS 地址后核对。

## 许可

会议数据来自 [CCF Deadlines](https://github.com/ccfddl/ccf-deadlines)，MIT 许可见 `licenses/CCFDDL-MIT.txt`。期刊条目保留出版社或公开汇总来源，仅整理名称、状态、日期与必要短证据，不复制整段征稿正文。历史 Workshop 适配器来自 AI Workshop Tracker 的公开数据契约，其署名和 CC BY 4.0 许可文件继续保留。页面和自写同步代码的许可见 `LICENSE`。
