# AI Video Generation

东方写实仙侠短剧人物资产生产项目。目标是从自然语言人物描述开始，自动完成正面定妆海选、多角度数据集、质检和归档。

## 快速开始

首次使用查看 **[快速使用说明](USAGE.md)**。

```powershell
# 交互式描述并创建新人物（调用文本模型）
python -m src.app design-character

# 预览指定人物的 25 组中英文提示词（不产生生图费用）
python -m src.app preview --character er_shixiong --count 25

# 生成 3 张测试候选图
python -m src.app cast-test --character er_shixiong

# 质检最近一轮
python -m src.app inspect-latest --character er_shixiong

# 生成 3 张并自动质检
python -m src.app test-flow --character er_shixiong
```

## 当前能力

- 自然语言人物描述转换为结构化双语角色配置。
- 自动生成中文和英文正面定妆提示词。
- 正面候选图异步批量生成、限流、重试和 9:16 导出。
- 视觉模型评分、硬性红线筛选和结果归档。
- 保存生成参数、双语提示词、逐张质检报告和运行记录。

默认素材目录：`D:\AI_Assets\characters\`。自动质检只是初筛，最终 master 由人工确定。

## 开发原则

先保证人物身份和图像质量，再扩大生成数量。后续在现有项目内继续开发 master 管理、多角度参考图生成、多角度专用质检、Caption 和数据集打包。

项目规划见 [PROJECT_PLAN.md](PROJECT_PLAN.md)。
