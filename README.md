# AI Video Generation

东方写实仙侠短剧的 AI 角色资产生产项目。当前优先完成二师兄的角色海选与自动质检，再扩展其他角色。

## 当前开发阶段

阶段一：Windows + Python + 云端 API，批量生成角色候选图并自动质检。

阶段二：RTX 5080 到位后部署 ComfyUI、人物 LoRA 和图生视频模型。

## 当前已实现

- **角色海选**：异步并发生成独立候选定妆照，不生成九宫格。
- **视觉质检**：调用视觉模型按项目审美标准输出结构化评分。
- **自动归档**：通过初筛的图片进入 `approved/`，淘汰图片进入 `rejected/`；质检接口异常或解析失败的图片留在 `candidates/`。
- **角色配置**：固定世界观与服化道约束和可变化的面部/发型细节分离，后续可增加其他角色 JSON。
- **API 配置**：支持图像与视觉 API 分别配置 Key 和 OpenAI-compatible Base URL。

`approved/` 仅表示通过自动初筛，仍须人工确定最终角色。

## 环境准备（Windows / PowerShell）

建议 Python 3.11 或更新版本。

```powershell
git clone https://github.com/qqidnwkdwqw/ai-video-generation.git
cd ai-video-generation
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

编辑 `.env`，填入 API Key。若使用国内中转服务，配置 `OPENAI_BASE_URL`；也可以分别配置 `IMAGE_BASE_URL` 和 `VISION_BASE_URL`。

## 运行

先只检查提示词，不产生 API 费用：

```powershell
python -m src.casting_pipeline --count 25 --dry-run
```

正式生成 25 张独立候选图：

```powershell
python -m src.casting_pipeline --count 25
```

程序会打印本轮输出目录，例如：

`D:\AI_Assets\characters\er_shixiong\casting\20261214_120000`

将实际打印的目录传给视觉质检：

```powershell
python -m src.auto_inspector --run-dir "D:\AI_Assets\characters\er_shixiong\casting\实际运行目录"
```

运行测试：

```powershell
pytest -q
```

## 输出目录

```text
D:\AI_Assets/
└── characters/
    └── er_shixiong/
        └── casting/
            └── <run_id>/
                ├── candidates/    # 原始候选图；质检失败的接口请求也会保留
                ├── approved/      # 自动初筛通过，等待人工定角
                ├── rejected/      # 自动初筛淘汰
                ├── reports/       # 单图 JSON 和汇总 JSONL
                └── manifest.jsonl # 生成提示词、请求状态和文件记录
```

## 主要配置

见 `.env.example`。图像与视觉 API 可使用不同的 Key / Base URL；并发数、重试次数、模型名称、输出尺寸和自动通过分数线均可配置。

## 项目规划

完整背景、角色美学约束和后续阶段统一维护在 [PROJECT_PLAN.md](PROJECT_PLAN.md)。
