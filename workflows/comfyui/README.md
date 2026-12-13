# ComfyUI 工作流

按任务类型保存可复现的 ComfyUI workflow JSON：

- `image_generation/`：基准图和分镜图生成。
- `identity_consistency/`：参考图、身份条件和角色 LoRA。
- `image_to_video/`：I2V 工作流。
- `post_processing/`：超分、插帧及其他后处理。

每个工作流至少附带一份说明，记录 ComfyUI 版本、节点 commit、模型文件、关键参数、输入输出规格和已知问题。不要只保存 JSON 而不记录依赖版本。
