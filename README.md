# MemGovern Data Drop

> 轨迹归档（`trajectories/`） + 治理数据/脚本（`config/`, `scripts/`, `tools/`, `figs/`, `MemGoven_V3.pdf`）全部集中于此仓库，便于协作者统一拉取。

![MemGovern Overview](figs/intro-figure.png)

## 📁 仓库结构

| 路径 | 说明 |
| --- | --- |
| `trajectories/` | Git LFS 管理的大模型轨迹归档（gpt-4o/-mini、gpt-5、gemini 等 tar/rar 包）。 |
| `config/` | 不同实验场景的 SWE-Agent/MemGovern YAML 配置，含 benchmark、demo、human study、windowed replace 等子目录。 |
| `scripts/` | 数据采集脚本（如 `github_scraper.py`）和 API 测试脚本，复现论文中的爬取流程。 |
| `tools/` | 支撑 MemGovern 记忆流水线的辅助工具（RAG server、issue 阅读、browser helper、多语设置等），均附带 `config.yaml` 或运行脚本。 |
| `figs/` | 论文/海报使用的高清插图：总览图、Figure2、工具饼图、经验案例等。 |
| `MemGoven_V3.pdf` | 论文最新草稿，详细描述治理记忆数据集与实验。 |
| `pyproject.toml` | 复用 SWE-Agent 依赖集合，`pip install -e .` 后即可运行脚本。 |

## ⚙️ 快速开始

```bash
cd MemGovern
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e .
```

> 如果已在其他 RepoMaster/SWE-Agent 环境中，直接 `pip install -e .` 即可共用依赖。

### 常用环境变量

| 变量 | 用途 |
| --- | --- |
| `OPENAI_API_KEY` | 运行代理或工具所需的主模型 key。 |
| `GITHUB_TOKEN` | `scripts/github_scraper.py` 抓取 PR 详情时的认证，避免匿名限流。 |
| `SERPER_API_KEY` / `JINA_API_KEY` | 仅在使用 RAG/Search 工具链时需要。 |

## 🛠️ 数据与工具流程

### 1. 抓取治理友好的 PR 数据

```powershell
python scripts/github_scraper.py `
  --csv-path data/filtered_by_repo.csv `
  --output-dir data/scraped `
  --token $env:GITHUB_TOKEN `
  --chunk-size 200
```

- CSV 分块流式处理，避免一次性载入大文件。
- 每个 PR 保存 `*.json + *.patch`，并记录 commits / files / discussions / reviews。
- `--max-rows` 可抽样，`SCRAPER_LOG_FILE` 用于审计留痕。

### 2. 经验服务器 & 子代理

```powershell
python tools/experience_server.py --config tools/experience_subagent/config.yaml
```

结合 `issue_memory_rag`、`exp_search` 等工具，可对百万级 PR 记忆做语义检索，并将结果回灌至代理。

### 3. Benchmark Sweep

```powershell
python -m sweagent.run.run `
  --config config/benchmarks/250526_anthropic_filemap_simple_review_sbl.yaml `
  --scratch ./runs/250526_governance `
  --max-parallel 4
```

- `config/demo/*`：会议/直播展示用的轻量 preset。  
- `config/human/*`：论文中的人工评估协议。  
- `config/exotic/*`：windowed replace、late reproduction 等消融实验设置。

## 🖼️ 图集

<div align="center">
  <img src="figs/overview.png" width="640" alt="MemGovern System Workflow"/>
  <p><em>Figure 1. 治理增强型代理流水线。</em></p>
</div>

<div align="center">
  <img src="figs/figure2.png" width="640" alt="MemGovern Evaluation"/>
  <p><em>Figure 2. SWE-Bench Verified 综合提升。</em></p>
</div>

<div align="center">
  <img src="figs/pie_chart_tools.jpg" width="420" alt="Tool Usage Breakdown"/>
  <img src="figs/patch_or_experience_cases-5.png" width="420" alt="Patch vs Experience Cases"/>
  <p><em>Figure 3. 工具使用占比与典型经验案例。</em></p>
</div>

## 🤝 协作方式

1. 新增配置/脚本时请保持子目录命名规则（如 `250526_*`）。
2. 大文件（>50 MB）继续使用 Git LFS（当前已追踪 `*.tar.gz`/`*.rar`）。
3. 提交前运行 `git lfs ls-files` 确认大文件已由 LFS 管理。

问题或增补需求请在仓库 Issue 中同步，感谢贡献！🎉
