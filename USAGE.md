# 快速使用

目标是：描述人物 → 生成双语提示词 → 批量生成正面候选 → AI 初筛 → 人工确定 master。

## 1. 首次准备

在项目根目录打开 PowerShell，激活项目使用的 Python/Conda 环境，然后运行：

```powershell
.\setup.ps1
```

打开根目录的 `.env`，至少填写：

- `OPENAI_API_KEY`：文本模型、图像模型和视觉模型共用一个服务时使用。
- `OPENAI_BASE_URL`：使用 OpenAI-compatible 中转服务时填写。

如果三种服务使用不同供应商，可分别填写 `TEXT_API_KEY/TEXT_BASE_URL`、`IMAGE_API_KEY/IMAGE_BASE_URL`、`VISION_API_KEY/VISION_BASE_URL`。

文本模型默认 `gpt-4o`，可通过 `TEXT_MODEL` 修改。图片生成默认使用中文提示词；将 `IMAGE_PROMPT_LANGUAGE=en` 可切换为英文。

## 2. 创建新人物

运行：

```powershell
python -m src.app design-character
```

直接输入人物描述，可以分多行。描述完成后，单独输入 `END` 并回车。

程序会调用文本模型，自动整理人物设定、负面约束和两组各五项的细节变量，生成 25 组中英文提示词，并保存角色 JSON。程序会显示角色 ID 和下一步命令。

也可以从 UTF-8 文本文件读取描述：

```powershell
python -m src.app design-character --description-file .\character_brief.txt
```

默认不会覆盖已有角色配置。只有明确需要覆盖时才添加 `--overwrite`。

## 3. 预览提示词（不调用图像 API）

将下面的 `er_shixiong` 换成创建角色时显示的 ID：

```powershell
python -m src.app preview --character er_shixiong --count 25
```

预览结果同时包含中文和英文版本，不调用图像 API，不产生生图费用。

## 4. 生成 3 张测试图

```powershell
python -m src.app cast-test --character er_shixiong
```

## 5. 自动质检最近一轮

```powershell
python -m src.app inspect-latest --character er_shixiong
```

也可以一条命令完成 3 张测试生成和自动质检：

```powershell
python -m src.app test-flow --character er_shixiong
```

生成和质检会调用对应 API，按供应商实际价格计费。

## 6. 正式生成候选图

```powershell
python -m src.app cast-prod --character er_shixiong --count 25
```

## 结果在哪里

默认输出到 `D:\AI_Assets\characters\角色ID\casting\`。

- `candidates/`：原始候选图。
- `exports/9x16/`：严格 9:16 的导出图，原图不覆盖。
- `approved/`：AI 初筛通过。
- `rejected/`：AI 判定淘汰，暂不永久删除。
- `reports/`：逐张质检报告和汇总结果。
- `manifest.jsonl`：双语提示词、生成状态和图片记录。
- `run_config.json`：模型、参数和本轮运行信息。

**重要：** AI 初筛通过不等于最终定角。最终 master 仍由你选择；多角度身份一致性生成和数据集打包尚在后续开发中。
