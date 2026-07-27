# survey-harness

`survey-harness` 是一个面向学术综述自动构建的 agentic pipeline。当前项目以 **World Models in Artificial Intelligence and Machine Learning** 为主题，已经跑通从选题规划、文献检索、批量评分、证据卡构建、章节写作、插图生成到 ACM 风格 PDF 编译的完整流程。

最终 Phase 8 产物位于 `runs/dev-phase8/`，其中 `manuscript.pdf` 是当前图文并茂的完整综述论文。

## 项目能力概览

本项目围绕 Intern-S2-Preview 作为主要推理模型，结合 Sciverse 文献检索/全文接口、MinerU PDF 解析和 gpt-image-2 图像生成工具，完成以下任务：

- Planner：将研究主题转成结构化综述大纲。
- Corpus Builder：检索候选论文、去重、批量相关性评分，并选择核心语料。
- Researcher：把入选论文转成可写作的 `paper_cards` 证据卡。
- Writer：按章节生成引用驱动的英文综述初稿。
- Illustrator：为最终论文生成高价值科研插图，最终版支持 `gpt-image-2`。
- Editor：生成 `refs.bib`、组装 `manuscript.tex`，并调用 LaTeX 工具链编译 PDF。

当前实测结果：

- Phase 5：287 篇原始候选，286 篇去重候选，99 篇入选，25 篇 Tier B。
- Phase 6：99 张 paper cards，其中 9 张全文证据卡、90 张摘要证据卡，解析错误 0。
- Phase 7：8 个章节，4061 词，72 个唯一引用，无占位符和流程泄露。
- Phase 8：4 张 `gpt-image-2` 插图，PDF 编译成功，无缺失引用、无缺失图片、无 undefined citations。

## 目录结构

```text
survey-harness/
  config/                 环境配置、工具权限、规模档位
  scripts/                各 Phase 开发运行脚本
  skills/                 分阶段 SKILL.md 任务手册
  src/
    agents/               Planner/Corpus/Researcher/Writer/Illustrator/Editor
    core/                 Agent Loop、上下文构建、JSON 输出解析
    memory/               outline、paper card、claim ledger、word budget、state log
    prompts/              各角色 prompt 模板
    providers/            Intern-S2 / OpenAI-compatible provider
    sandbox/              文件、网络、进程 guard
    tools/                Sciverse、MinerU、BibTeX、LaTeX、gpt-image-2 工具
  tests/                  pytest 单元测试
  runs/                   运行产物目录，默认 gitignore
```

根目录上层文件 `../赛题.md`、`../设计框架.md`、`../代码构建计划.md` 是项目设计与实施依据；`../论文模版/` 是 ACM LaTeX 模板目录。

## 环境准备

推荐使用本项目已经验证过的 conda 环境：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -m pip install -e .[dev]
```

项目从 `.env` 读取密钥和模型配置。至少需要：

```text
INTERN_API_KEY=...
INTERN_BASE_URL=https://chat.intern-ai.org.cn/api/v1/
INTERN_MODEL=intern-s2-preview
SCIVERSE_API_TOKEN=...
MINERU_TOKEN=...
GPT_IMAGE_API_KEY=...
GPT_IMAGE_BASE_URL=https://www.packyapi.com
GPT_IMAGE_MODEL=gpt-image-2
ACM_TEMPLATE_DIR=D:\ailab\code\论文模版
```

`.env` 已被 `.gitignore` 排除，不要提交密钥。

## 快速复跑最终 PDF

如果 Phase 5-7 产物已经存在，只需重跑 Phase 8：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase8_run.py --figure-mode gpt-image --image-sleep-seconds 10
```

调试时可以不用图像 API：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase8_run.py --figure-mode deterministic
```

自动模式会优先用 `gpt-image-2`，失败时回退到确定性 matplotlib 图：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase8_run.py --figure-mode auto --image-sleep-seconds 10
```

## 全流程运行命令

以下命令默认从 `survey-harness/` 目录运行。

```powershell
# Phase 0：外部 provider/API 烟囱测试
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\smoke_test_providers.py

# Phase 4：生成 World Models 大纲
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase4_run.py

# Phase 5：候选检索、批量评分和语料选择
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase5_run.py --batch-size 8 --batch-sleep-seconds 15 --rate-limit-sleep-seconds 15

# Phase 6：批量生成 paper cards
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase6_run.py

# Phase 7：生成全量章节初稿
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase7_run.py --sleep-seconds 10

# Phase 8：生成最终插图并编译 PDF
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase8_run.py --figure-mode gpt-image --image-sleep-seconds 10
```

Phase 5 支持断点续跑，单批日志在 `runs/dev-phase5/batches/`。Phase 7 支持 `--section-id sec-1` 单节重跑。Phase 8 的图像调用日志在 `runs/dev-phase8/gpt_image_status.jsonl`。

## 关键产物

```text
runs/dev-phase4/outline.json
runs/dev-phase5/candidates_raw.json
runs/dev-phase5/scored_papers.jsonl
runs/dev-phase5/selected_papers.jsonl
runs/dev-phase5/tier_b_promotion_list.json
runs/dev-phase6/paper_cards/
runs/dev-phase7/draft_sections/
runs/dev-phase7/claims/
runs/dev-phase8/figures/
runs/dev-phase8/refs.bib
runs/dev-phase8/manuscript.tex
runs/dev-phase8/manuscript.pdf
runs/dev-phase8/compile_log_summary.json
runs/dev-phase8/phase8_validation.json
```

每个 Phase 都会写 `phase<N>_log.json` 或状态类 JSONL，便于 debug 和验收。

## 测试与验证

运行全部测试：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -m pytest
```

当前测试覆盖 Agent Loop、JSON 输出解析、文献去重/评分、paper card 往返、Researcher、Writer、BibTeX/LaTeX 转换和 sandbox guard。最近一次全量结果为：

```text
23 passed
```

最终 PDF 的自动验证见：

```text
runs/dev-phase8/phase8_validation.json
```

成功标准包括：`manuscript.pdf` 存在、至少 2 张有效插图、所有 `\cite{}` 都存在于 `refs.bib`、LaTeX 编译无 undefined citations、无缺失图片。

## 实现要点

- 批量评分：Phase 5 使用 `batch_size=8`，避免长 JSON 截断和请求过频。
- 断点续跑：评分批次、paper cards、章节草稿都按文件粒度落盘。
- 引用安全：BibTeX 完全由代码生成，避免模型幻觉生成参考文献。
- 编译策略：优先 `pdflatex+bibtex`，失败时自动 fallback 到 `xelatex+bibtex`。
- 插图策略：最终版使用 `gpt-image-2`；调试和失败恢复保留 matplotlib 确定性图。
- 编码规范：所有文件使用 UTF-8 无 BOM，中文直接写入，不使用 `\uXXXX` Unicode escape。

## 常见问题

如果 Phase 5 出现 `-20048 请求过于频繁`，提高间隔：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase5_run.py --batch-size 8 --batch-sleep-seconds 20 --rate-limit-sleep-seconds 20
```

如果 Phase 8 图片 API 失败，先用确定性图确认 LaTeX 和引用链路：

```powershell
C:\Users\lenovo\.conda\envs\ailab\python.exe -u scripts\dev_phase8_run.py --figure-mode deterministic
```

如果 PDF 编译失败，优先查看：

```text
runs/dev-phase8/compile_log_summary.json
runs/dev-phase8/manuscript.log
```

如果引用缺失，查看：

```text
runs/dev-phase8/citation_validation.json
```

## 当前完成状态

项目已完成从 Phase 0 到 Phase 8 的核心交付链路，并产出最终图文综述 PDF。后续 Phase 9/10 可继续用于快速 verifier、局部修订、最终目录打包和能力短板报告整理。
