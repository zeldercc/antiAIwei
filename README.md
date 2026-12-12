# 说人话（内部总结） / antiAIwei

面向**中文内部文档、会议纪要、调研总结、项目复盘与决策备忘录**的去 AI 味 Agent Skill。

本技能吸收了 Addy Osmani《Good writing, with or without an agent》的“实质优先、重组式改写、对抗式编辑”思路，以及 GitHub、Reddit、V2EX、X 等社区在中文去 AI 味中的实践，专为内部高信噪比文档裁剪，不追求对抗公网 AI 检测器，也不编造个人故事与虚假口语。

## 核心特点

* **双入口覆盖**：同时支持将个人口述/碎片粗稿整理成干净文档（`raw-to-doc`），以及将 AI 生成的注水初稿脱水重构（`de-slop-doc`），外加只挑刺不改原文的纯审稿模式（`review-only`）。
* **改前锁定保护片段**：明确锁定数字、时间、专有名词、代码、责任人、来源与不确定性边界，防止润色造成事实漂移或专业术语降智。
* **针对中文内部文档的 6 类体检**：覆盖公文咨询黑话、中文翻译腔（抽象名词化与无生命主语）、均匀感与假对称、伪论证与模糊归责、跨文档复制粘贴水词、标点与假人味反弹。
* **自带零依赖 Python 静态体检脚本**：支持单文扫描（`lint`）与改前/改后字数压缩、黑话清零及数字锚点守恒校验（`compare`）。

## 目录结构

```text
antiAIwei/
├── SKILL.md                           # Skill 主入口与三模式执行流水线
├── references/
│   ├── zh-internal-rules.md           # 中文内部文档 6 类 AI 味病灶与改写对照库
│   └── workflows-and-registers.md     # 三模式细则与三档文体开关
├── scripts/
│   └── lint_internal_doc.py           # 静态体检与改前后守恒比对脚本（Python 3 标准库）
└── examples/
    ├── regression_cases.md            # 三类典型内部文档回归测试集
    ├── sample_presales_before.md      # 改前测试样例
    └── sample_presales_after.md       # 改后测试样例
```

## 安装方式

### Antigravity / Claude Code / Codex 本地安装

将本仓库克隆或复制到对应客户端的全局 skills 目录即可：

```bash
# Antigravity 全局技能目录
git clone https://github.com/zeldercc/antiAIwei.git "$HOME/.gemini/config/skills/说人话（内部总结）"
```

### 命令行工具安装（支持 Agent Skills 标准）

```bash
npx skills add zeldercc/antiAIwei
```

## 本地体检脚本用法

```bash
# 1. 体检单份文档
python3 scripts/lint_internal_doc.py lint examples/sample_presales_before.md

# 2. 对比改前与改后的脱水效果与数字锚点守恒
python3 scripts/lint_internal_doc.py compare examples/sample_presales_before.md examples/sample_presales_after.md
```

## 许可协议

MIT License
