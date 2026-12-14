# 快速使用

本项目当前用于二师兄角色海选：生成候选定妆照、自动质检，并导出 9:16 图片。

## 1. 首次准备

在项目根目录打开 PowerShell。先激活你用于本项目的 Python/Conda 环境，然后运行：

```powershell
.\setup.ps1
```

打开项目根目录的 `.env`，填写：

- `OPENAI_API_KEY`：同一个服务同时提供生图和视觉模型时使用。
- 或分别填写 `IMAGE_API_KEY`、`VISION_API_KEY`。
- 使用中转服务时，填写 `OPENAI_BASE_URL`，或分别填写 `IMAGE_BASE_URL`、`VISION_BASE_URL`。

其他配置先保持默认即可。

## 2. 预览提示词（免费，不调用 API）

```powershell
python -m src.app preview --count 25
```

## 3. 生成 3 张测试图

```powershell
python -m src.app cast-test
```

## 4. 自动质检最近一轮

```powershell
python -m src.app inspect-latest
```

## 5. 一条命令完成 3 张生成和自动质检

```powershell
python -m src.app test-flow
```

这一步会调用生图 API 和视觉 API，按实际服务价格计费。

## 6. 正式生成 25 张候选图

```powershell
python -m src.app cast-prod
```

## 结果在哪里

默认输出到 `D:\AI_Assets\characters\er_shixiong\casting\`。

每轮生成目录包含：

- `candidates/`：原始候选图，供自动质检。
- `exports/9x16/`：由原图居中裁切得到的 9:16 PNG，不覆盖原图。
- `approved/`、`rejected/`：自动质检通过和淘汰的图片。
- `reports/`：逐张质检报告和汇总结果。
- `manifest.jsonl`：每张图片的提示词、生成状态和文件记录。
- `run_config.json`：本轮模型、尺寸和运行参数。

`latest_run.json` 保存在角色的 `casting/` 目录下，供程序自动找到最近一轮结果。

**注意：** 自动通过不等于最终定角，仍需人工挑选。9:16 图片是从原始图居中裁切的版本；原图始终保留。当前 API 原图默认尺寸为 1024×1536（2:3），裁切后输出严格 9:16。
