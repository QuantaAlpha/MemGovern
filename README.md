<div align="center">

<img src="figs/intro-figure.png" alt="MemGovern Logo" width="700"/>

<h1 align="center" style="color: #2196F3; font-size: 24px; font-weight: 600; margin: 20px 0; line-height: 1.4;">
  🧠 MemGovern: <span style="color: #555; font-weight: 400; font-size: 18px;"><em>Enhancing Code Agents with Experience Memory</em></span>
</h1>

<p align="center" style="font-size: 16px; color: #666; margin: 10px 0; font-weight: 500;">
  🚀 <em>Boost SWE-Agent Performance with Governance-Aware Memory Retrieval</em>
</p>

<p style="margin: 20px 0;">
  <a href="https://github.com/QuantaAlpha/MemGovern"><img src="https://img.shields.io/badge/GitHub-MemGovern-181717.svg?style=flat-square&logo=github&logoColor=white" /></a>
  <a href="https://www.swebench.com/"><img src="https://img.shields.io/badge/Benchmark-SWE--Bench-4A90E2.svg?style=flat-square&logo=github&logoColor=white" /></a>
  <a href="https://github.com/princeton-nlp/SWE-agent"><img src="https://img.shields.io/badge/Based_on-SWE--Agent-FF6B35.svg?style=flat-square&logo=python&logoColor=white" /></a>
  <a href="#"><img src="https://img.shields.io/badge/License-MIT-00A98F.svg?style=flat-square&logo=opensourceinitiative&logoColor=white" /></a>
  <a href="#"><img src="https://img.shields.io/github/stars/QuantaAlpha/MemGovern?style=flat-square&logo=github&color=FFD700" /></a>
</p>

<p style="font-size: 16px; color: #666; margin: 15px 0; font-weight: 500;">
  🌐 <a href="README.md" style="text-decoration: none; color: #0066cc;">English</a> | <a href="README_CN.md" style="text-decoration: none; color: #0066cc;">中文</a>
</p>

</div>

## 📰 News

- **2026.01** 🎉 Released **MemGovern** artifact with configs, tools, and trajectory archives!
- **2025.12** 🔬 Achieved **+9.4%** improvement on GPT-4o and **+8.2%** on Qwen3-235B via experience memory augmentation.
- **2025.11** 📊 Completed comprehensive evaluation across 9 LLMs on SWE-Bench Verified.

> 🔗 **Ecosystem**: [RepoMaster](https://github.com/QuantaAlpha/RepoMaster) · [SWE-Agent](https://github.com/princeton-nlp/SWE-agent) · [Team Homepage](https://quantaalpha.github.io)

---

<div align="center" style="margin: 30px 0;">
  <a href="#-quick-start" style="text-decoration: none; margin: 0 8px;">
    <img src="https://img.shields.io/badge/🚀_Quick_Start-Get_Started_Now-4CAF50?style=for-the-badge&logo=rocket&logoColor=white&labelColor=2E7D32" alt="Quick Start" />
  </a>
  <a href="#-performance" style="text-decoration: none; margin: 0 8px;">
    <img src="https://img.shields.io/badge/📊_Performance-View_Results-FF9800?style=for-the-badge&logo=chart.js&logoColor=white&labelColor=F57C00" alt="Performance" />
  </a>
  <a href="#-tools--configs" style="text-decoration: none; margin: 0 8px;">
    <img src="https://img.shields.io/badge/🛠️_Tools-Explore_Configs-2196F3?style=for-the-badge&logo=toolbox&logoColor=white&labelColor=1565C0" alt="Tools" />
  </a>
</div>

---

## 🚀 Overview

<div align="center">
  <h3>🎯 Remember · Retrieve · Resolve - Make Past Experience Work for You</h3>
  
  <p style="font-size: 16px; color: #666; max-width: 800px; margin: 0 auto; line-height: 1.6;">
    MemGovern enhances SWE-Agent by <strong>injecting governance-aware experience memories</strong> into the agent's reasoning loop. When facing a new GitHub issue, the agent retrieves similar past experiences and learns from successful resolution patterns.
  </p>
  
  <p style="font-size: 16px; color: #2196F3; max-width: 800px; margin: 15px auto; line-height: 1.6; font-weight: 600;">
    🐛 New Issue → 🔍 Memory Retrieval → 📚 Experience Injection → 🧠 Enhanced Reasoning → ✅ Better Patches
  </p>
</div>

<br/>

## 📊 Performance

<div align="center">
  <img src="figs/performance.png" alt="MemGovern Performance" width="850"/>
  <p><em>SWE-Agent vs MemGovern (Ours) on SWE-Bench Verified across 9 LLMs</em></p>
</div>

### 🏆 Key Results

| Model | SWE-Agent | MemGovern (Ours) | Improvement |
|-------|-----------|------------------|-------------|
| **Claude-4-Sonnet** | 66.6% | **69.8%** | +3.2 |
| **GPT5-Medium** | 65.0% | **67.4%** | +2.4 |
| **DeepSeek-V3.1T** | 62.8% | **65.8%** | +3.0 |
| **Qwen3-235B** | 47.2% | **55.4%** | +8.2 |
| **Kimi-K2-Instruct** | 43.8% | **51.8%** | +8.0 |
| **GPT-4o** | 23.2% | **32.6%** | +9.4 |
| **GPT-4o-Mini** | 14.0% | **17.2%** | +3.2 |

<div align="center" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px; padding: 20px; margin: 20px auto; max-width: 700px;">
  <p style="color: white; margin: 5px 0; font-size: 16px;">From <strong>"Solving from Scratch"</strong> → To <strong>"Learning from Experience"</strong></p>
</div>

---

## 📁 Repository Structure

```
MemGovern/
├── trajectories/          # 🗂️ Model trajectory archives (Git LFS)
│   ├── gpt4o_*.tar.gz
│   ├── gemini3_pro_trajectory.tar.gz
│   └── ...
├── config/                # ⚙️ SWE-Agent compatible YAML configs
│   ├── benchmarks/        #    Benchmark sweep configurations
│   ├── demo/              #    Lightweight demo presets
│   ├── human/             #    Human study protocols
│   └── exotic/            #    Ablation experiment settings
├── tools/                 # 🔧 Memory pipeline utilities
│   ├── experience_server.py
│   ├── issue_memory_rag/
│   ├── exp_search/
│   └── ...
├── scripts/               # 📜 Data collection scripts
│   └── github_scraper.py
├── figs/                  # 🖼️ Publication-ready figures
└── pyproject.toml         # 📦 Dependencies (SWE-Agent compatible)
```

---

## ⚙️ Quick Start

### Installation

```bash
git clone https://github.com/QuantaAlpha/MemGovern.git
cd MemGovern
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -e .
```

### Configuration

Set up your environment variables:

```bash
# Required
export OPENAI_API_KEY=your_openai_key
export GITHUB_TOKEN=your_github_token

# Optional (for RAG/Search tools)
export SERPER_API_KEY=your_serper_key
export JINA_API_KEY=your_jina_key
```

### Run Benchmark

```bash
python -m sweagent.run.run \
  --config config/benchmarks/250526_anthropic_filemap_simple_review_sbl.yaml \
  --scratch ./runs/memgovern_exp \
  --max-parallel 4
```

---

## 🛠️ Tools & Configs

### 📊 Data Collection

Scrape GitHub PR data with governance metadata:

```powershell
python scripts/github_scraper.py `
  --csv-path data/filtered_by_repo.csv `
  --output-dir data/scraped `
  --token $env:GITHUB_TOKEN `
  --chunk-size 200
```

### 🧠 Experience Server

Launch the memory retrieval service:

```bash
python tools/experience_server.py --config tools/experience_subagent/config.yaml
```

### ⚙️ Config Categories

| Config | Use Case |
|--------|----------|
| `config/benchmarks/*.yaml` | Full benchmark sweeps with different governance settings |
| `config/demo/*.yaml` | Quick demos with minimal latency |
| `config/human/*.yaml` | Human evaluation study protocols |
| `config/exotic/*.yaml` | Ablation: windowed replace, late reproduction |

---

## 🖼️ Figure Gallery

<div align="center">
  <img src="figs/overview.png" width="700" alt="MemGovern Workflow"/>
  <p><em>MemGovern System Architecture: Experience-Enhanced Agent Pipeline</em></p>
</div>

<br/>

<div align="center">
<table>
<tr>
<td align="center" width="50%">
  <img src="figs/pie_chart_tools.jpg" width="380" alt="Tool Usage"/>
  <p><em>Tool Usage Distribution</em></p>
</td>
<td align="center" width="50%">
  <img src="figs/patch_or_experience_cases-5.png" width="380" alt="Case Study"/>
  <p><em>Patch vs Experience Cases</em></p>
</td>
</tr>
</table>
</div>

---

## 🤝 Contributing

<div align="center">
  <h3>🌟 Join Us in Building Better Code Agents</h3>
  <p style="color: #666; margin: 15px 0;">
    We welcome contributions of all kinds—new configs, tools, bug fixes, or documentation improvements!
  </p>
</div>

### 🚀 Ways to Contribute

- **🐛 Bug Reports**: [Open an issue](https://github.com/QuantaAlpha/MemGovern/issues)
- **💡 New Configs**: Add timestamped YAML files under `config/`
- **🔧 New Tools**: Extend the `tools/` directory with your utilities
- **📊 Trajectories**: Share model runs via Git LFS

> **Note**: Large files (>50 MB) should use Git LFS. Run `git lfs ls-files` before committing.

---

## 🙏 Acknowledgments

Special thanks to:

- [SWE-Agent](https://github.com/princeton-nlp/SWE-agent) - The foundation agent framework
- [RepoMaster](https://github.com/QuantaAlpha/RepoMaster) - Autonomous repository exploration
- [SWE-Bench](https://www.swebench.com/) - The evaluation benchmark
- [ChromaDB](https://github.com/chroma-core/chroma) - Vector database for memory retrieval

---

## 🌐 About QuantaAlpha

QuantaAlpha was founded in **April 2025** by researchers from **Tsinghua University, Peking University, CAS, CMU, HKUST**, and more.

🌟 Our mission: Explore the **"quantum"** of intelligence and pioneer the **"alpha"** frontier of agent research.

✨ Research Directions:
- **CodeAgent**: End-to-end autonomous task execution
- **DeepResearch**: Deep reasoning & retrieval-augmented intelligence
- **Agentic RL**: Agent-based reasoning and reinforcement learning
- **Self-evolution**: Multi-agent coordination and learning

🔗 **Team Homepage**: [QuantaAlpha](https://quantaalpha.github.io/)  
📧 **Email**: quantaalpha.ai@gmail.com

---

## 📖 Citation

If you find MemGovern useful in your research, please cite:

```bibtex
@misc{memgovern2025,
  title={MemGovern: Enhancing Code Agents with Governance-Aware Experience Memory},
  author={QuantaAlpha Team},
  year={2025},
  howpublished={\url{https://github.com/QuantaAlpha/MemGovern}}
}
```

---

<div align="center">

**⭐ If MemGovern helps your research, please give us a star!**

Made with ❤️ by the [QuantaAlpha Team](https://quantaalpha.github.io/)

</div>
