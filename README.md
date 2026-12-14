# AI Video Generation

东方写实仙侠短剧人物资产生产项目。目标是从自然语言人物描述开始，自动完成正面定妆海选、多角度数据集、质检和归档。

## 最简单的使用方式

首次配置环境后，双击或在 PowerShell 运行：

```powershell
.\start.ps1
```

浏览器会打开本地 **AI Character Studio**。输入人物描述，即可生成角色方案、双语提示词、正面候选图并运行 AI 初筛。

详细步骤见 **[快速使用说明](USAGE.md)**。

## 当前能力

- 本地 Web 操作界面与 HTTP API。
- 自然语言人物描述转换为结构化双语角色配置。
- 自动生成中文和英文正面定妆提示词。
- 正面候选图异步批量生成、限流、重试和 9:16 导出。
- 视觉模型评分、硬性红线筛选和结果归档。
- 保存双语提示词、生成参数、逐张质检报告和运行记录。

默认素材目录：`D:\AI_Assets\characters\`。当前视觉质检仍使用配置的视觉 API 完成正面候选初筛。

## 代码审查与自动化测试

- PR 代码审查由 Gemini、ChatGPT 等网页版模型人工发起，不再通过 GitHub Actions 调用模型 API。
- 完整审查规范和可直接复用的交接提示词见 **[CODE_REVIEW_GUIDE.md](CODE_REVIEW_GUIDE.md)**。
- GitHub Actions 保留 `tests.yml`，在 push 和 Pull Request 时自动运行 pytest。

## 图片筛选与数据清洗

- 项目目标是由 AI 承担批量图片筛选、排序、master 选择和脏数据隔离，用户只做抽样验收。
- 当前版本尚未实现网页版视觉模型批量审查桥接、AI 自动 master 选择和完整数据集清洗；具体差距见 **[项目规划](PROJECT_PLAN.md)** 和 **[验收规范](SPEC.md)**。

## 后续开发

继续完善 AI 主导候选筛选、master 管理、多角度参考图生成、多角度专用质检、Caption 和数据集打包。项目规划见 [PROJECT_PLAN.md](PROJECT_PLAN.md)。
