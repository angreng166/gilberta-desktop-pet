# 从源码开始

[返回首页](../README.md)　·　[隐私设置](../SECURITY.md)　·　[依赖与致谢](../THIRD_PARTY.md)

## 在干净目录测试

使用支持 Tk 的 Windows x64 Python。测试基线为 Python 3.9.13，版本记录仅用于复现，部署时请自行验证受支持版本及依赖更新。先在单独的虚拟环境里试用，避免改动已有的语音环境。requirements.txt 记录了回归测试所用的主要版本，没有包含整套模型环境。不要用它覆盖 GPT-SoVITS 自带的依赖。

```powershell
py -3.9 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe verify.py
```

已有兼容环境时可直接运行 `python verify.py`。检查只加载本项目的测试。默认模式会列出缺失的外部测试资源，其他测试照常执行。完整模式 `python verify.py --full` 要求有自己的 `cue_audio`、`acting.json` 和 `local/bge-ms`，另需兼容的 ONNX Runtime。安装了相关资源却不完整时，对应测试会失败。

## 导入工程

1. 使用 Unity 2022.3.62f3c1，安装 Windows x64 Mono 构建支持。工程目录为 `Unity/Gilberta`。
2. 从可信来源准备清单指定的 10 个已解压包。每个包文件夹名为 `包名@版本`，包含 package.json。清单见 `Unity/Gilberta/Packages/manifest.json`。执行 `python configure.py --upm "已解压的包所在目录"`，工具会验证版本并复制到本地 Unity/Upm，不会下载包或覆盖已有目录。也可自行按清单布置。
3. 打开工程等待编译。单独导入脚本时不需要角色资源。需要完整运行时，请在 Unity 关闭状态下将有使用权、且符合现有骨骼和文件格式的资源按 `config/resources.json` 放入 `Unity/Gilberta/Assets`。仅替换成任意同名文件不能保证兼容。
4. 使用 `python verify.py --assets` 检查包版本和本地文件是否齐备。该检查只验证清单和非空文件。Unity 菜单里的 **Gilberta → Check local resources** 检查启动所需核心文件。
5. 可选的换装与预览图放在 `Unity/LocalAssets`，包括 Cardigan.bytes、cat.png、icw.png、idle.png。聊天头像为 `pet-demo/portrait.png`。
6. 使用 **Gilberta → Build desktop** 生成 `Unity/Desktop/GilbertaUnity.exe`。首次完整构建可创建桌宠场景。批处理入口为 `-executeMethod BuildPet.Run -petCandidate`，输出到 `Unity/DesktopCandidate`。建议先验证候选版，不要在原件唯一的工作目录中进行首次构建。

## 本地对话和语音

- 桌宠启动时依次查找环境变量 `GILBERTA_PYTHON` 指向的 python.exe、`Unity/Tools/Voice/.venv/Scripts/python.exe`。请自行准备其中一种。完整语音需要能运行 GPT-SoVITS v2Pro、Torch、FunASR、SentencePiece 的环境。
- `GPT_SOVITS_ROOT` 指向包含 GPT_SoVITS 子目录的根目录。`GILBERTA_ASR_DIR` 指向准备好的 SenseVoiceSmall 目录。模型加载会执行其中的 model.py，务必核实来源。
- 按 `config/voice.example.json` 创建个人语音配置，设置 `GILBERTA_VOICE_PROFILE` 指向该文件。权重和参考音频路径相对于配置所在目录解析。参考文本必须与语音一致。示例仅展示结构，不提供权重。保留旧目录时可以使用 `GILBERTA_REFS_ROOT` 指定 v2Pro 参考库。
- 本地对话目录为 `Unity/Tools/Voice/local`。在其下放入兼容的 `runtime/llama-server.exe` 及依赖，至少准备 `Qwen3.5-4B-Q4_K_M.gguf` 或 `Qwen3.5-9B-Q4_K_M.gguf` 之一。可选视觉投影文件为同版本的 vision-4B.gguf 或 vision-9B.gguf。创建名为 `enabled` 的空文件启用本地模式。读取不到模型时检查文件名、设备和内存。
- `Unity/Tools/Voice` 下的语义索引、动作权重、拟声词和对齐模型均需在本地另配。缺少这些文件时，部分匹配和声音细节会降级。图片拖放增强依赖 tkinterdnd2。
- 有自备语音与问候素材后，使用选定解释器运行 `python Unity/Tools/Voice/service.py --check`。它使用样例音频，不使用麦克风。启动桌宠时不要再单独启动第二个服务。

## 目录和边界

- Unity/Gilberta/Assets 包含桌宠运行、表演、渲染和编辑器代码。
- Unity/Tools/Voice 包含语音与对话服务、测试和第三方声明。
- pet-demo 是旧版语音适配层。源码包仅保留内存事件接口，不启动旧网页服务。
- [隐私和数据](../SECURITY.md) 说明对话历史、网络、截图和调试开关。
- [第三方与资源清单](../THIRD_PARTY.md) 说明随附代码、外部依赖及参考资料。

发布前请审阅 Git 暂存内容。忽略规则不能保护已经被 Git 跟踪的文件。不要将完整工作目录、可运行的私人桌宠或历史备份直接推送到公共仓库。


## 本地语音响应速度

对话服务会在预热时检查本地模型能否正确返回预先填好的固定格式。支持时省去重复生成的开头。实际台词、语气、动作与表情仍由当前对话决定。模板不兼容时自动使用原格式。

9B 的显存调度为可选项。如果已有单 NVIDIA 显卡和支持 Vulkan 的 llama-server，可以在 local/brain.json 的 profiles 下为 9B 配置 gpu_layers 为 12、device 为 Vulkan0、adaptive_layers 为 true。启动时可用显存至少 5900 MiB 才尝试 14 层。此阈值来自 8 GB 显卡的本机测试，不适用于所有设备。检测不可用或加速加载失败时仍尝试原来的层数。运行大型游戏时可关闭 adaptive_layers，或切换 4B。可选 batch_threads 仅影响提示词处理。

参考音频的特征只保存在当前实例内，最多四组。回读结果和纠音重试只在本次合成期间复用。语音输出依然按实际波形对齐。对比首响时分别记录加载所需时间和就绪后每轮从发消息到开始播放的时间。
