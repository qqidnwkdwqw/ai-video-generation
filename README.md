# AI Video Generation

东方写实仙侠短剧的 AI 角色资产生产项目。当前先完成二师兄的角色海选与自动质检。

## 快速开始

首次使用请查看 **[快速使用说明](USAGE.md)**，按步骤配置 API 后即可运行。

最常用的命令：

```powershell
# 免费预览 25 组提示词
python -m src.app preview --count 25

# 生成 3 张测试图
python -m src.app cast-test

# 自动质检最近一轮
python -m src.app inspect-latest

# 一条命令完成 3 张生成和质检
python -m src.app test-flow

# 正式生成 25 张候选图
python -m src.app cast-prod
```

## 当前功能

- 按角色配置批量生成独立候选定妆照。
- 自动记录每轮使用的模型、参数、提示词和生成状态。
- 自动导出严格 9:16 图片，原始图片不会被覆盖。
- 视觉模型按角色标准评分，并归档通过/淘汰结果。
- 图像 API 和视觉 API 支持分别配置 Key 与 OpenAI-compatible Base URL。

默认素材目录：`D:\\AI_Assets\\characters\\er_shixiong\\casting\\`。

自动质检结果只用于初筛，最终角色仍由人工确定。

## 项目规划

整体制作阶段与后续 LoRA、ComfyUI、图生视频规划见 [PROJECT_PLAN.md](PROJECT_PLAN.md)。
