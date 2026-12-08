# 上游

## elementalsouls/Claude-BugHunter

- 仓库: https://github.com/elementalsouls/Claude-BugHunter
- 许可: MIT（`gh api repos/elementalsouls/Claude-BugHunter` 返回 `license.spdx_id = MIT`，核对于 2026-12-09）
- 借鉴了什么:
  - 「判据挂在真实、可指认的实物上，不靠模型记忆」的立场：它按漏洞类目把已披露报告挂成范例
  - 把 681 条压到「633 条 individually cited & auditable」这种**可审计计数**的写法，是本项目 `citations` 计数的来源
  - 分类分桶（它的 24 类漏洞 ↔ 本项目的按标题切块）
- 没借鉴: 24 类漏洞分类学、165 个 skill、VRT 映射、Burp MCP、报告模板。
- 是否搬代码: 否。

## mvanhorn/last30days-skill

- 仓库: https://github.com/mvanhorn/last30days-skill
- 许可: MIT（同上核对于 2026-12-09）
- 借鉴了什么: 抓完逐条留原文地址、摘要必须能回跳的习惯；本项目的每条引用都要带回跳指针就是这个形状。
- 没借鉴: 五平台抓取、时效窗口、鉴权与限速处理（本项目完全不联网）。
- 是否搬代码: 否。

## cathrynlavery/diagram-design

- 仓库: https://github.com/cathrynlavery/diagram-design
- 许可: MIT（同上核对于 2026-12-09）
- 借鉴了什么: 只有一点点——把反模式写成硬禁令、不留裁量，对应这里的「命中即报、不设人工判断」。
- 没借鉴: 52 类图、HTML+SVG 自包含要求、No shadows / No Mermaid 那套具体禁令。
- 是否搬代码: 否。

## 与已发布同批产物的分工

- `citecheck`（2026-12-02）查 `upstream.md` 里写到的上游文件在 GitHub 上指不指得开，管**外部来源真伪**。
- `verbatim` 查正文引用在本地原文里对得上对不上，管**摘要有没有证据**。
  两者都碰「出处」，但一个打网络、一个只读本地，检查对象也不同（upstream.md vs 正文）。

## 命名与避让

与本机已装的 huashu-design、archify 无重名，也不依赖任何外部渲染器。
