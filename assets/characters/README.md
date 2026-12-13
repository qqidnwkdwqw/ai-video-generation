# 人物资产目录

每个人物使用独立子目录，例如 `character_01/`。目录中保存角色说明、提示词、数据集清单和 Caption；大体积图片默认保存在本地，不直接提交 Git。

推荐每个角色包含：
- `README.md`：角色设定、触发词、数据集版本和训练状态。
- `reference_images/`：基准图和参考图（本地）。
- `dataset/images/`：训练图片（本地）。
- `dataset/captions/`：逐图 Caption。
- `dataset/manifest.csv`：数据集清单。
- `prompts/`：生成提示词及版本记录。

不要把不同人物的数据混在同一个训练集内。涉及真实人物时，必须确认肖像、隐私和训练使用授权。
