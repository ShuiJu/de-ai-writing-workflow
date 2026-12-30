# 去 AI 味非虚构写作工作流（De-AI Writing Workflow）

一套面向**通用非虚构写作**（分析文章、技术评测、口播视频稿）的轻量级 Python 流水线，核心思路是**把“证据筛选 / 骨架编排 / 汉语成文 / 事实核查”解耦**，并用**正面汉语写作引导**替代单纯的禁用词黑名单，同时结合 CodeBuddy CLI 的**纯净零注入模式**压掉编程助手系统提示词对文风的污染。

仓库包含两条独立可用的主流程：

1. **Stage 0（原生低 AI 味初稿生成，`stage0_drafter.py`）**：直接从原始项目数据、实验报告或笔记出发，一次性产出逻辑顺畅、几乎无 AI 腔的初稿（支持 `video_script` 口播视频稿和 `article` 非虚构文章）。
2. **Stage 1–5（AI 稿脱壳洗稿，`kimi_humanizer.py`）**：针对已有的强 AI 味草稿，先抽硬事实账本、再剥离 AI 废话与法务免责词成“纯干货大纲”，最后单次重写成型并做事实保真核查。

---

## 核心设计原则

1. **解耦“找事实”和“写句子”**：让低温度推理模型（`deepseek-v4.1-flash` 或 DeepSeek 官方 `deepseek-flash`）负责抽证据、排骨架和核查数字，让成文模型（`kimi-k3.1-pro` / `glm-5.3`）只专心把清晰骨架展开成自然汉语。
2. **CodeBuddy 纯净零注入调用**：通过 `--tools "" --strict-mcp-config --no-session-persistence --system-prompt " "` 叠加禁用全部 memory / reminder 环境变量，将 CodeBuddy CLI 每次调用的非用户 prompt 注入从约 6,087 token 压到约 46 token，彻底切断 IDE / 编程助手系统提示词对自然语言文风的干扰。
3. **正面写作引导（6 条通用原则 + 4 条口播附加原则）**：
   - 顺向标题与正文推进，避免“不是 A，而是 B”的先否定再反转套路；
   - 按读者当前关注对象定主语（中文话题主语前置），避免“A 解释了 B / A 体现了 B”这类英文无灵主语翻译腔；
   - 每段首句直入事实、对比或判断，杜绝无逗号的孤立报幕短句（如“先看数据。”、“回到价格。”）；
   - 正面说透就收住，不做反面同义反复；
   - 用平实日常书面语讲因果与取舍，不做居高临下的说教；
   - 用客观物理/现实约束交代边界，替代论文 Limitations 腔与 0 人会误解的常识科普。
4. **本地 Linter + 硬事实保真核查**：每次成文自动统计 AI 套话命中、`——` 破折号、段首短报幕句、反向句式、句长波动（burstiness）与 5-gram 重叠率，最后对照证据包 / 事实账本逐项核验数字、单位、档位和跨轮次实验边界。

---

## 两条流水线一览

### 一、Stage 0：原生低 AI 味初稿（`stage0_drafter.py`）

适合手里已经有原始实验数据、代码文档或素材，想直接产出低 AI 味初稿的场景：

```text
原始素材文件/目录 + 一句话核心论点
  ├─► Stage 0A：证据包采集（00a_evidence_pack.md + 00b_discarded_noise.md）
  │      只保留与论点直接相关的硬数据与条件，主动隔离无关支线
  ├─► Stage 0B：论证主线骨架（00c_thesis_spine.md）
  │      按线性因果链或中心开花结构排 4~6 步骨架（每节仅 3 行：判断 / 2~4 个硬数字 / 引出下一节）
  ├─► Stage 0C：纯净零注入成文（00d_native_draft.txt）
  │      CodeBuddy 纯净零注入调用 kimi-k3.1-pro 或 glm-5.3 一次性展开成稿 + 本地 Linter 体检
  └─► Stage 0D：跨实验口径核查（00e_fact_audit.md）
         对照证据包输出 PASS / WARN / FAIL，防数字篡改与不同变量轮次混用
```

**常用命令**：

```powershell
# 全免费鸡蛋跑口播视频稿（deepseek-v4.1-flash 负责 0A/0B/0D，glm-5.3 负责 0C 成文）
python stage0_drafter.py `
  --format video_script `
  --structure linear `
  --helper-model deepseek-v4.1-flash `
  --writer-model glm-5.3 `
  --thesis "你的核心论点" `
  --out runs\my_video_v1 `
  --sources path\to\data1.md path\to\data2.csv

# 复用同一份 0A 证据包和 0B 骨架，换 kimi-k3.1-pro 做对照成文
python stage0_drafter.py `
  --format video_script `
  --helper-model deepseek-v4.1-flash `
  --writer-model kimi-k3.1-pro `
  --reuse-dir runs\my_video_v1 `
  --thesis "你的核心论点" `
  --out runs\my_video_kimi `
  --sources path\to\data1.md
```

---

### 二、Stage 1–5：AI 草稿脱壳洗稿（`kimi_humanizer.py`）

适合已有 AI 味很重的草稿，需要彻底脱壳重写且保证事实不失真的场景：

```text
原始 AI 草稿 (00_original.txt)
  ├─► Stage 1：硬事实账本抽取（01_fact_ledger.md）
  ├─► Stage 2：纯干货脱壳大纲（02_signal_skeleton.md，先剥离 GPT 免责词与常识废话，防 AI 味泄露）
  ├─► Stage 3：纯净零注入单次重写（03_kimi_draft1.txt，默认直接作为终稿 04_kimi_final.txt）
  ├─► [可选] Stage 4：总编红笔二次精修（加 --two-pass 开启，把 Linter 抓出的报幕句/套话喂回精修）
  └─► Stage 5：硬事实保真核查（05_fact_audit.md，对照 Stage 1 账本输出 PASS / WARN / FAIL）
```

**常用命令**：

```powershell
# 单次生成模式（默认）
python kimi_humanizer.py --input path\to\article.txt --out runs\my_rewrite

# 复用已有账本和脱壳大纲，快速迭代提示词
python kimi_humanizer.py --input path\to\article.txt --reuse-dir runs\my_rewrite --out runs\my_rewrite_v2

# 开启可选二遍红笔精修 + 范文语感锚点
python kimi_humanizer.py --input path\to\article.txt --style path\to\human_sample.txt --two-pass
```

---

## 目录说明

| 文件 / 目录 | 说明 |
| --- | --- |
| `stage0_drafter.py` | Stage 0 原生低 AI 味初稿流水线（支持 `video_script` / `article`，支持全 CodeBuddy 免费鸡蛋或 DeepSeek 官方 API） |
| `kimi_humanizer.py` | 通用 5 阶段脱壳洗稿流水线（默认单次生成，支持 `--two-pass` 与 `--reuse-dir`） |
| `humanize_pipeline.py` | 底层公共模块：CodeBuddy 纯净零注入封装、DeepSeek / OpenRouter / Refuseless API 调用、基础文本 Linter 及 6 路多模型对比脚本 |
| `run_or_hydrogen.py` | OpenRouter 无系统 prompt 的 Gemini 4 Hydrogen (medium) 单次写作对照脚本 |
| `runs/` | 历次实测归档（含 LattePanda Sigma 2 多轮洗稿演进 `v1`–`v5`，以及 VRR 540Hz 视频稿 `kimi-k3.1-pro` / `glm-5.3` / `glm-5.4` 横向对照） |

---

## 实测选型小结（见 `runs/` 归档）

在 `VRR 540Hz 限帧` 口播视频稿实测（同一份证据包 + 论证骨架）中：

| Stage 0C 写手模型 | 成文耗时 | AI 套话 | 段首报幕短句 | 事实核查 (`0D`) | 风格特征 |
| --- | ---: | ---: | ---: | --- | --- |
| **`kimi-k3.1-pro`** | `62.8s` | `0` | **`1`** | `WARN` | 最克制稳健，偏硬核技术专栏底稿 |
| **`glm-5.3`** | **`38.4s`** | `0` | **`2`** | `WARN` | 口播节奏最自然，速度最快，无数字硬错 |
| **`glm-5.4`** | `41.0s` | `0` | `9` | `FAIL`（6 处） | 报幕腔严重，且易对数据做过度概括（不推荐） |

- **辅助模型（Stage 0A / 0B / 0D）**：CodeBuddy 纯净零注入 `deepseek-v4.1-flash` 可直接替代 DeepSeek 官方 API，实测对数值、分母口径与跨实验边界的核查非常严格。

---

## 环境依赖

- Python 3.10+（仅使用标准库，无需额外 pip 依赖）
- **CodeBuddy CLI**（已在 `PATH` 中并完成登录）—— 用于 `stage0_drafter.py` 默认全免费鸡蛋链路及 `kimi_humanizer.py` 的 Stage 3
- 可选环境变量（仅在启用对应外部 API 路线时需要）：
  - `DEEPSEEK_API_KEY`（`kimi_humanizer.py` 的 Stage 1/2/5，或 `stage0_drafter.py --helper-model ds-official`）
  - `OPENROUTER_API_KEY` / `OPENROUTER_PROXY`（可选 OpenRouter 路线）
  - `REFUSELESS_API_KEY` / `REFUSELESS_PROXY`（可选 Refuseless 去对齐模型路线）
