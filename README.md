# AI Video Generation

东方写实仙侠角色视觉资产生产工具。当前工作流覆盖角色设定、正面候选海选、Master/Look 外观版本管理、基于参考图继续生成正面照，以及多角度素材生成。

## 启动

在项目根目录打开 PowerShell：

\`\`\`powershell
.\setup.ps1
.\start.ps1
\`\`\`

首次运行会安装依赖并创建本地 \`.env\`。API Key 只放在本地 \`.env\`，不要提交到 GitHub。

## 当前功能

- 只填写中文角色称号，自动生成拼音角色 ID；重名自动追加序号。
- 正面候选数量手动输入，每轮 1～100 张；超过原有25种变量组合时，循环组合并生成独立重采样提示词。
- 浏览角色所有正面候选历史批次，可从任意批次选图创建 Master。
- 同一个 Character 可创建多个 Look，每个 Look 独立保存 Master。
- 基于 Master 继续生成同角度正面候选，数量手动输入，每轮 1～100 张。
- 以 Master 为参考生成左/右45°、左/右90°、背面、半身和全身照片；可多选角度并设置每个角度的数量。
- 浏览 Look 的扩展与多角度历史批次。
- 每次生成创建独立时间戳目录，记录来源 Master、提示词、模型、角度、状态和文件路径。
- 原始图和9:16裁切副本分开保存，不覆盖历史素材。

## 素材根目录

默认：\`D:\\AI_Assets\\characters\\\`，可在 \`.env\` 中通过 \`AI_ASSETS_ROOT\` 修改。

完整文件结构、按钮说明和 API 兼容要求见 [USAGE.md](USAGE.md)。

## 测试

\`\`\`powershell
python -m pytest -q
\`\`\`

GitHub Actions 会运行 Python 测试，并检查网页 JavaScript 语法。

## API 说明

正面候选从文本提示词调用图像生成接口；Master 扩展和多角度生成使用图像编辑接口 \`POST /v1/images/edits\`，将 Master 作为参考图片输入。使用 OpenAI 官方 API 时，需使用支持图像编辑的 GPT Image 模型。若使用 OpenAI-compatible 中转服务，该服务也必须实现图像编辑接口；仅支持 \`/images/generations\` 的服务无法完成参考图扩展。

项目不集成视觉质检 API。图片审查仍由 ChatGPT/Gemini 网页版按 [SPEC.md](SPEC.md) 执行。
