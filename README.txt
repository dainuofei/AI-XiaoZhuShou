AI 小助手 V2.1
==============

Windows x64

完整解压后，打开「AI小助手-V2.1.exe」。每次启动都会播放 1.0 的开场，可以点「跳过」。F11 可切换全屏。分界面右上角的「返回」和左上角的熊猫都能回到主页。

点主页的熊猫可以更改年级和外观。口算题根据年级出题。单词纠正器可以离线查词，点「记到单词库」可保存生词。

提醒时间按月日时分输入。比如 12051730 表示 12 月 5 日 17:30。点列表的一条备忘可以编辑或删除。程序打开时会提示到期的备忘，下次开启时也会补报此前 24 小时内错过的提醒。

故事制造机在本机 CPU 上运行 TinyStories 中文 15M 模型。模型和分词器合计约 29.8 MB，一次生成通常约 0.2 秒。故事页可以分段阅读，还可以增加地点、困难和解决办法。等待时可以点「用模板」继续读故事，或点「取消」。模型不可用或超过 20 秒时，程序会使用模板。整个程序可离线运行。

年级、外观、单词、备忘和新增故事条件保存在 %LOCALAPPDATA%\AI小助手\2.0\助手.sqlite3。2.1 沿用这个数据目录，升级后原来的单词和提醒仍然保留。

从源码运行

    python -m pip install -r requirements.txt
    python .

要在源码模式下启用模型，把 Windows 包内的 model 文件夹复制到源码根目录。model 文件夹里应有 stories15M.bin、tok5000.bin 和 story_engine.exe。打包需要 Python 3.12 和 PyInstaller 6.12.0，story_engine.exe 已附带在 vendor 文件夹。构建脚本会下载并校验固定版本的模型和分词器。

    python -m pip install pyinstaller==6.12.0
    python build_windows.py --work build-v2 --output dist

素材与开场来自 AI小助手 V1.0。TinyStories 中文模型来自 huggingface.co/adam89/tinyllamas-chinese，推理器来自 github.com/jia-zhuang/chinese-llama2.c，二者均按 MIT 许可证使用。第三方组件来源与许可证在 Windows 包的 licenses 文件夹。

本项目以 MIT 许可证开源。
