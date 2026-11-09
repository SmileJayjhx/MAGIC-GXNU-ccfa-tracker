# 来源与验证 · 2026-11-09

当前实现为会议与期刊专题征稿追踪。Workshop 已按用户要求停用；期刊不按研究方向过滤。PR 是用户单位按 A 类计算绩效的明确例外，官方 CCF B 分类继续显示。

## 期刊分类

直接下载并读取 CCF 第七版正式目录（2026-04-09 勘误后版本），核对 TPAMI、TKDE、IJCV、JMLR、Artificial Intelligence、TIP、TMM、TVCG 为 A，PR 为 B。PDF 页码、文件 SHA256 和来源保存在 `evidence/journal-ranks.json`。CCF 网站部分分领域 HTML 仍有旧目录信息，例如 TMM；不以该旧表覆盖正式 PDF。

来源：[CCF 正式目录入口](https://www.ccf.org.cn/Academic_Evaluation/By_category/)。用户单位对 PR 的口径来自本次用户明确指示，不表示 CCF 官方改类。

## 接入来源

| 来源 | 当前使用方式 |
| --- | --- |
| [CCF Deadlines](https://github.com/ccfddl/ccf-deadlines) | 原 10 个会议主会日期，兼容 NIPS、SIGKDD 名称 |
| [IEEE Computer Society CFP](https://www.computer.org/publications/author-resources/calls-for-papers) | 按期刊 URL 路径识别 TPAMI、TKDE、TVCG 的 special issue / section；常规 Call for Papers 不冒充专题 |
| [IJCV Collections](https://link.springer.com/journal/11263/collections) | 所有专题名称均可收录，不要求标题带 Special Issue；保留 Open / Upcoming / Closed 状态 |
| [JMLR Active 列表](https://www.jmlr.org/special_issues/list.html) | 收录 Active 专题，排除 Past 归档；无固定截止日时不虚构日期 |
| [IEEE SPS Special Issue Deadlines](https://signalprocessingsociety.org/event-categories/special-issue-deadlines) | 从当前第一页按 TIP / TMM 身份筛选，详情页提取投稿日期；尚未自动遍历全部归档分页 |
| [PR 出版社入口](https://www.sciencedirect.com/journal/pattern-recognition/about/call-for-papers) | 本机 HTTP 403，记录失败并保留原值，后续继续重试 |
| [Artificial Intelligence 出版社入口](https://www.sciencedirect.com/journal/artificial-intelligence/about/call-for-papers) | 本机 HTTP 403；不将此状态解释为没有征稿 |
| [PR 征稿汇总](https://www.myhuiban.com/journal/198) | 补充发现线索，保留原始汇总与出版社链接，标记未完成官网核实 |

## 本次观察

2026-11-09 刷新的数据快照包含 53 个期刊专题条目：IJCV 46、PR 3、TMM 2、JMLR 1、TKDE 1；包括已关闭归档，默认隐藏。TKDE 的 1 条是明确配置的已关闭 DK-GenAI 专题，不表示当前开放投稿。TPAMI / TKDE / TVCG 的中央索引读取成功，本次未匹配到新的专题链接。网页默认可见 8 条尚未判为关闭的期刊条目，其中包含 Upcoming 和待核实线索，不能通称为 8 个已经开放的投稿机会。

本轮计划检查 32 个详情，其余进入持续轮询。PR、AI 的出版社索引与两条 PR 详情返回 403，均未被标为已核实。各次实际结果以 `evidence/latest-run.json` 和当前 JSON 为准。

## 监测与时间处理

新索引项会形成条目；保存规范化正文哈希、逐行哈希后，同网址的正文变化也能进入动态列表。基线和轮询状态存放在上次发布 JSON 中，下一次 Actions 会读取它。没有保存完整 CFP 正文。

通用日期提取器只把明确的日期、时刻、时区转换为 UTC；仅有日期的期刊专题保留 date 精度，上海时刻为空。同一行多个可能的截止日期需要进一步核实。限制投稿的识别依赖明确措辞，识别不到不能证明公开征稿。已接入的特定官网适配器继续处理复杂日期和延期节点。

## 验证范围

- Python 测试覆盖 AoE、夏令时、未知时区、上游回退，以及仅日期、专题身份、PR 例外、同 URL 更新、失败保留基线、轮询持久化、邀请限制等行为。
- JavaScript 测试覆盖每秒倒计时、延迟回调校正、上海时间固定显示，以及日期精度与已关闭专题筛选。
- 真实网络同步已运行；读取到新的期刊索引和专题详情，失败来源明确记录。
- 浏览器验证记录与截图见 `evidence/journal-browser-validation.json` 和预览图片。
- GitHub Actions 云端执行、实际 Notion 客户端尚未验证：用户上传并发布后再核对。

此前版本验证过跨来源 iframe：8766 页面嵌入 8765 页面并运行计时。本次还会以期刊专题视图复核。倒计时每秒刷新与官网 6 小时索引检查是两个独立过程；详情分批轮询可能超过 6 小时，GitHub 定时运行也可能延迟。

## 本轮交付检查

原先选定的 10 个会议保留，期刊专题作为新增内容。默认预览改为不带 kind/conf 的混合视图，筛选链接会显示名单范围并提供清除入口。产品界面已去掉“每秒更新倒计时”等提示，实际计时继续工作。数据已于 2026-11-09 重新抓取；尚未创建用户 GitHub 仓库或验证云端发布。
