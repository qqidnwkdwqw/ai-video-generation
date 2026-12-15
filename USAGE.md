# 使用说明与素材管理

## 1. 创建角色

网页只需要填写角色称号和人物描述。例如“二师兄”“小师妹”“大师姐”“师尊”。

系统自动生成拼音 ID 和配置文件名。重名时自动追加序号。角色 ID 是程序内部编号，不需要手动输入，也不是 LoRA trigger word。

点击“生成角色方案”会调用文本模型，生成待确认的人物设定和中英文提示词；此时不保存文件、不生成图片。确认后点击“保存角色档案”，才会写入：

\`\`\`text
项目目录/
└─ config/
   └─ characters/
      └─ ershixiong.json
\`\`\`

保存不会覆盖已有角色，也不会自动推送 GitHub。

## 2. 正面候选：数量手动确定

在“本轮生成数量”中输入 1～100 的整数，再点击“生成正面候选”。

- 预览提示词：按当前数量生成提示词预览，不调用图像 API、不保存文件。
- 生成正面候选：调用图像生成 API，创建新的时间戳批次。
- 可以输入 25、40、60、100 等数量，不再固定为3张或25张。
- 原始角色配置有25种细节组合。超过25张时，系统循环组合并标记独立重采样轮次；图像模型每次请求仍会独立采样。
- 每次生成都会新建批次，不覆盖之前的图片。可以在历史批次下拉框中回看并从旧批次选 Master。

超过25张时，如果希望人物身份尽可能稳定，建议先从满意的候选中建立 Master，再使用下一节的参考图扩展功能。

## 3. 从正面候选创建 Master

在右侧“正面候选与历史批次”中选择任意历史批次。每张候选图下方都有“设为新外观 Master”。

点击后程序会：

1. 验证来源图片是否完整可读取。
2. 自动创建 Look 编号，例如 \`look_001\`。
3. 将候选图复制为该 Look 的 \`master.png\`。
4. 写入 \`look.json\`，记录来源批次、来源文件、角色、创建时间。
5. 保留原始候选图，不移动、不覆盖。

同一张候选图不能重复登记为多个 Look。若希望保留不同面孔或外观，可从其他候选创建新的 Look。

## 4. 基于 Master 继续生成正面照

在“当前外观版本”中选择 Look，在“本轮扩展数量”中输入 1～100，再点击“继续生成正面候选”。

程序调用图像编辑接口，将当前 Look 的 \`master.png\` 作为参考图，每次生成一张独立图片。结果保存在：

\`\`\`text
D:\\AI_Assets\\characters\\<character_id>\\
└─ looks\\
   └─ look_001\\
      ├─ master.png
      ├─ look.json
      └─ variations\\
         └─ <run_id>\\
            ├─ candidates\\
            ├─ exports\\9x16\\
            ├─ manifest.jsonl
            └─ run_config.json
\`\`\`

此功能用于从已选定的正面形象继续扩展，不需要重新从文本提示词开始。Master 原图始终保留。

## 5. 基于 Master 生成多角度素材

在同一 Look 下勾选需要的角度：

- 左侧45°、右侧45°。
- 左侧90°、右侧90°。
- 背面。
- 半身、全身。

“每个选中角度生成数量”可输入 1～20。总量为“选中角度数量 × 每个角度生成数量”，单轮最多100张。

例如：选择左侧45°、右侧45°、背面，每个角度生成2张，则本轮共生成6张。

每张图片都以该 Look 的 Master 为参考。多角度结果保存到：

\`\`\`text
D:\\AI_Assets\\characters\\<character_id>\\
└─ looks\\
   └─ look_001\\
      └─ views\\
         └─ <run_id>\\
            ├─ candidates\\
            │  ├─ left_45_001.png
            │  ├─ left_45_002.png
            │  ├─ right_45_001.png
            │  └─ back_001.png
            ├─ exports\\9x16\\
            ├─ manifest.jsonl
            └─ run_config.json
\`\`\`

图像参考可以增强身份和服装一致性，但不能保证每张结果绝对不发生身份漂移。正式用于角色资产前仍应按 \`SPEC.md\` 审查。

## 6. 完整素材目录

默认素材根目录为 \`D:\\AI_Assets\`，可通过 \`.env\` 中的 \`AI_ASSETS_ROOT\` 修改。

\`\`\`text
D:\\AI_Assets\\characters\\<character_id>\\
├─ casting\\
│  ├─ latest_run.json
│  └─ <run_id>\\
│     ├─ candidates\\
│     ├─ exports\\9x16\\
│     ├─ manifest.jsonl
│     └─ run_config.json
└─ looks\\
   ├─ look_001\\
   │  ├─ master.png
   │  ├─ look.json
   │  ├─ variations\\
   │  │  ├─ latest_run.json
   │  │  └─ <run_id>\\
   │  │     ├─ candidates\\
   │  │     ├─ exports\\9x16\\
   │  │     ├─ manifest.jsonl
   │  │     └─ run_config.json
   │  └─ views\\
   │     ├─ latest_run.json
   │     └─ <run_id>\\
   │        ├─ candidates\\
   │        ├─ exports\\9x16\\
   │        ├─ manifest.jsonl
   │        └─ run_config.json
   └─ look_002\\
      └─ ...
\`\`\`

文件用途：

- \`candidates/\`：模型返回的原始图片。
- \`exports/9x16/\`：从原图裁切出的9:16副本，不覆盖原图。
- \`manifest.jsonl\`：逐张记录中英文提示词、来源 Master、角度、模型、请求 ID、文件路径和状态。
- \`run_config.json\`：本轮数量、模型、尺寸、时间、成功数和失败数。
- \`latest_run.json\`：指向该类型最近一轮批次。
- \`master.png\`：该 Look 的身份与外观参考图。
- \`look.json\`：Look 编号、来源候选和创建信息。

网页可以查看正面海选历史，以及每个 Look 的正面扩展和多角度历史批次。新批次不会覆盖旧图。

## 7. API 与费用边界

人物方案生成需要文本模型 API。正面候选生成调用图像生成接口。Master 扩展和多角度生成调用图像编辑接口 \`POST /v1/images/edits\`，并上传 Master 参考图。

当前默认模型为 \`gpt-image-2.5-flare\`。OpenAI 官方 GPT Image 模型支持图像编辑；若使用中转服务，必须确认其支持图像编辑端点和文件上传。只支持 \`/images/generations\` 的中转无法完成 Master 参考图流程。

实际生图会按服务商规则计费。提示词预览和 Python 自动化测试不调用真实图像 API。项目不集成视觉质检 API，审查由 ChatGPT/Gemini 网页版按 \`SPEC.md\` 执行。
