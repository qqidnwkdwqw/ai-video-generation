# 人物数据集与 Caption 规范

## 1. 目录约定

每个人物单独建立目录，不混用不同角色的数据：

```text
assets/characters/
└── character_01/
    ├── README.md
    ├── reference_images/     # 基准图与参考图（默认仅本地保存）
    ├── dataset/
    │   ├── images/            # 训练图片（默认仅本地保存）
    │   ├── captions/          # 与图片同名的 .txt
    │   ├── manifest.csv       # 图片元数据、筛选结果
    │   └── rejected.csv       # 被剔除图片及原因
    └── prompts/
        ├── master_prompt.md
        └── generation_prompts.md
```

数据集媒体文件默认被 .gitignore 排除。需要共享时，先确认素材权利和文件大小，再决定使用 Git LFS、Release 或其他存储方式。

## 2. 基准图要求

建议从正面半身或胸像开始：
- 平视视角，面部清晰，五官无遮挡。
- 光线均匀，避免强烈彩色光、过曝和明显阴影。
- 表情自然，避免夸张表情。
- 头发、配饰不要遮挡关键身份特征。
- 保存原始生成图和完整提示词/参数，不要只保留放大后的版本。

基准图不是唯一训练样本，也不能保证后续生成完全一致；它是后续身份筛选的参考锚点。

## 3. 初始数据集覆盖建议

可先生成 20–25 张候选图，再按质量筛选。数量分配仅作起点：

| 类型 | 建议候选数 | 覆盖内容 |
|---|---:|---|
| 面部特写 | 6–8 | 正面、左右 45°、侧脸、轻微俯仰、自然表情 |
| 半身像 | 8–10 | 不同服装、姿态、室内外背景 |
| 全身像 | 4–6 | 站姿、坐姿、行走等基础姿态 |
| 备用/补充 | 0–3 | 针对覆盖不足的视角或场景补充 |

注意：
- 先保证同一人物身份稳定，再追求服装和场景多样性。
- 不要把明显不同脸型或五官比例的图片混入同一人物数据集。
- 避免大量近乎重复的图片。
- 不要为了凑数量保留手部、肢体或面部严重崩坏的图片。
- 训练集应覆盖目标用途；若主要生成半身短视频，不必过度堆积无关全身姿态。

## 4. Caption 原则

每张训练图片使用同名 TXT 文件，例如：
- `001.png`
- `001.txt`

建议 Caption 结构：

```text
<unique_trigger>, <shot type>, <pose/action>, <clothing>, <expression>, <environment>, <lighting>, <style>
```

初始策略：
- 使用唯一、低歧义的触发词，例如自定义组合词；正式使用前检查它是否与常见词、已有角色或模型概念冲突。
- Caption 描述图片中变化的内容，例如服装、动作、景别、表情、背景和光照。
- 如果目标是让触发词学习角色身份，通常不必在每张 Caption 中重复穷举所有固定面部特征。
- 但不能把“未写入 Caption 的特征一定会自动绑定到触发词”当作绝对规律。最终效果取决于底座、训练方法、数据分布和标注策略。
- 不要写入图片中不存在的内容；不要用过长、互相矛盾的描述。

示例（仅为格式示意）：

```text
linxiaoya_v1, medium shot, sitting by a cafe window, white cotton shirt, gentle smile, soft daylight, shallow depth of field, realistic photography
```

## 5. manifest.csv 建议字段

| 字段 | 含义 |
|---|---|
| image_id | 图片唯一编号 |
| file_name | 图片文件名 |
| caption_file | Caption 文件名 |
| split | train / validation（如训练流程需要） |
| view | front / three_quarter / profile / other |
| shot | close_up / medium / full_body |
| pose | 姿态或动作 |
| clothing | 服装描述 |
| background | 背景描述 |
| identity_check | pass / review / reject |
| quality_check | pass / review / reject |
| source | 生成工具或素材来源 |
| prompt_id | 对应提示词记录 |
| notes | 备注 |

## 6. 图片质检清单

每张图片至少检查：
- [ ] 是否属于目标角色，五官比例是否稳定。
- [ ] 眼睛、鼻子、嘴部、耳朵是否自然。
- [ ] 发型、发色和关键身份特征是否一致。
- [ ] 手部、手指、肢体和服装结构是否合理。
- [ ] 是否存在明显重复或近重复构图。
- [ ] 视角、景别和场景是否对数据集有增益。
- [ ] Caption 是否准确对应图片。
- [ ] 文件编号、尺寸和元数据是否正确。

## 7. 版本与追踪

每次数据集冻结时记录：
- 数据集版本，如 `character_01_dataset_v001`。
- 图片数量、分辨率范围、文件格式。
- 每张图片的 SHA-256。
- Caption 版本和触发词。
- 纳入/剔除规则与原因。
- 数据生成模型、版本、提示词和生成日期。

只有冻结的数据集版本才用于正式训练。后续修改应生成新版本，不覆盖旧实验所用数据。
