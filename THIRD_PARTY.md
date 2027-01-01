# 第三方声明与致谢

[返回首页](README.md)　·　[许可范围](LICENSE)　·　[配置说明](docs/SETUP.md)

感谢下列项目和作者。本项目的非商业限制仅适用于项目方有权许可的部分。随附的第三方作品按原许可使用和分发。分发修改版时也请一并保留适用的版权与许可声明。

## 随源码保留的内容

| 来源 | 在这里的用途 | 随附声明 |
| --- | --- | --- |
| [DEEP-IOS / Agent-memory](https://github.com/DEEP-IOS/Agent-memory) 2.0.0，含 Dennis Da Menace 的早期核心 | 原 memory.py 以 [agent_memory_core](Unity/Tools/Voice/agent_memory_core/__init__.py) 导入，供本地长期记忆使用。原代码和许可保留 | [MIT 全文，Copyright (c) 2025 DEEP-IOS](Unity/Tools/Voice/agent_memory_core/LICENSE) |
| [Johnson8187 / Chinese Multi-Emotion Dialogue Dataset](https://huggingface.co/datasets/Johnson8187/Chinese_Multi-Emotion_Dialogue_Dataset/tree/f3854f9489071a4dc0bb69f2366d95095837ce68) | 中文情绪分类的开发数据来源。随附来源及声明，未附原始语料和分类器权重 | [版本与 MIT 全文，Copyright (c) Johnson8187](Unity/Tools/Voice/emotion_zh.NOTICE.txt) |

## 引擎和资源接口

[完整 Unity 清单](Unity/Gilberta/Packages/manifest.json) 指定了内置模块和下列本地包。仓库只提供引用与配置工具，使用者须自行准备引擎及包，并保留各包所附条款及第三方声明。

| 来源 | 组件及版本 |
| --- | --- |
| [Unity](https://unity.com/) | Unity 2022.3.62f3c1、Animation Rigging 1.2.1、Timeline 1.7.7、Burst 1.8.21、Mathematics 1.2.6、Test Framework 1.1.33 |
| [UniVRM](https://github.com/vrm-c/UniVRM) | VRM、UniGLTF、VRMShaders 0.108.0 |
| [Json.NET](https://github.com/JamesNK/Newtonsoft.Json) 与 [NUnit](https://github.com/nunit/nunit) | Unity 封装包 com.unity.nuget.newtonsoft-json 3.2.1、com.unity.ext.nunit 1.0.6 |

## 单独安装的依赖

实际需要的组件取决于启用的功能。[requirements.txt](requirements.txt) 是离线测试环境的主要依赖记录。这里没有捆绑 Python 环境、可执行文件、模型服务、动态库或模型文件。模型、权重、分词器和运行代码可能各有条款，请按实际版本核对。

| 功能 | 项目 |
| --- | --- |
| 本地语言模型及视觉输入 | [Qwen](https://github.com/QwenLM)、[llama.cpp](https://github.com/ggml-org/llama.cpp) |
| 语义检索与候选排序 | [FlagEmbedding / BGE](https://github.com/FlagOpen/FlagEmbedding)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)、[Tokenizers](https://github.com/huggingface/tokenizers)、[scikit-learn](https://github.com/scikit-learn/scikit-learn) |
| 语音合成与推理 | [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS)、[PyTorch](https://github.com/pytorch/pytorch)、[TorchAudio](https://github.com/pytorch/audio) |
| 听写、逐字对齐与口型 | [FunASR / FA-ZH](https://github.com/modelscope/FunASR)、[SenseVoice](https://github.com/FunAudioLLM/SenseVoice)、[faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| 语音与语言处理 | [Praat / Parselmouth](https://github.com/YannickJadoul/Parselmouth)、[SentencePiece](https://github.com/google/sentencepiece)、[pypinyin](https://github.com/mozillazg/python-pinyin)、[jieba](https://github.com/fxsjy/jieba)、[pyopenjtalk](https://github.com/r9y9/pyopenjtalk) |
| 音频与计算 | [NumPy](https://numpy.org/)、[SciPy](https://scipy.org/)、[sounddevice](https://github.com/spatialaudio/python-sounddevice)、[SoundFile](https://github.com/bastibe/python-soundfile) |
| 桌面交互与配置 | [Python / Tkinter](https://www.python.org/)、[Pillow](https://python-pillow.org/)、[tkinterdnd2](https://github.com/Eliav2/tkinterdnd2)、[pywin32](https://github.com/mhammond/pywin32)、[psutil](https://github.com/giampaolo/psutil)、[PyYAML](https://github.com/yaml/pyyaml) |

特别提醒，Parselmouth 等依赖涉及 GPL 条款。此处没有提供含这些组件的整合包。计划发布可执行程序、安装器或包含外部库的组合版本时，须另行检查相应的许可兼容性、源代码提供义务和分发条件。本项目许可不能代替这项检查。

## 开发参考与演示

- [motion-engine](https://github.com/lhupyn/motion-engine) 的多通道调度和冷却、[AsapRealizer / BML](https://github.com/ArticulatedSocialAgentsPlatform/Asap/wiki/Supported-BML) 的同步约束、[ChatdollKit](https://github.com/uezo/ChatdollKit) 的语音队列与取消流程，供表演调度设计及对照测试参考。Unity 播放器由本项目实现。
- [emotion2vec](https://github.com/ddlBoJack/emotion2vec) 用于语音情绪候选分析。[FFmpeg](https://ffmpeg.org/) 用于制作实机演示。仓库没有附带相关程序。
- 感谢《明日方舟：终末地》原作团队及华法琳 Studio 的展示参考。原作角色、模型、动画、语音等权益归各自权利人所有。项目无官方隶属或背书关系。
- [实机视频](docs/demo.mp4) 与 [封面](docs/cover.jpg) 用于展示，含角色画面与 AI 合成声。请勿将媒体视为可自由提取或再授权的角色素材库。
