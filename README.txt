AI 小助手 V2.2
==============

Windows x64

完整解压后，打开「AI小助手-V2.2.exe」。每次启动都会播放 1.0 的开场，可以点「跳过」。F11 可切换全屏。分界面右上角的「返回」和左上角的熊猫都能回到主页。

点主页的熊猫可以更改年级和外观。一、二年级练加减法，三年级起加入乘法和整除。答错后有讲解，在本轮再答两题就能重试。

单词纠正器可以离线查词。输入 applo，点选 apple 看看哪里拼错了。点「记到单词库」可以保存拼写正确的词。「保留原词」可以收下名字等词典里查不到的词，之后查询仍会检查拼写。

输入备忘名称后，时间可以填 12051730（12 月 5 日 17:30），也可以填「明天下午五点半」「下周一 08:00」或「10分钟后」。相对时间向上取整到分钟。核对日期后点「仅一次」或「每年」。点列表中的备忘可以编辑或删除。程序打开时会提示到期的备忘，下次开启时也会补报此前 24 小时内错过的提醒。

故事制造机会轮流抽取七组难题。也可以自己增加地点、困难和解决办法，点「再讲一个」时会优先采用。点炼丹炉或「下一页」翻页，最后一页的「换个讲法」会保留当前人物和素材，重新创作。

程序用简短的引导句提供素材，本机的 TinyStories 中文 15M 模型根据前文分段创作开头、经过和结尾。模型和分词器合计约 29.8 MB。小模型偶尔会跑题或用错词。等待时可以点「用模板」或「取消」。缺少模型、超过 20 秒或某段未通过检查时，会明确标示模板并显示完整的备用故事。整个程序可离线运行。

年级、外观、单词、备忘和新增故事条件保存在 %LOCALAPPDATA%\AI小助手\2.0\助手.sqlite3。2.2 沿用这个数据目录，升级后原来的单词和提醒仍然保留。

从源码运行

    python -m pip install -r requirements.txt
    python prepare_model.py
    python .

已经有 Windows 包时，也可以把包内的 model 文件夹复制到源码根目录，跳过 prepare_model.py。打包需要 Python 3.12 和 PyInstaller 6.22.3，story_engine.exe 已附带在 vendor 文件夹。构建脚本会校验固定版本的模型和分词器。

    python -m pip install pyinstaller==6.22.3
    python build_windows.py --work build-v2 --output dist --downloads model

素材与开场来自 AI小助手 V1.0。TinyStories 中文模型来自 huggingface.co/adam89/tinyllamas-chinese，推理器来自 github.com/jia-zhuang/chinese-llama2.c，二者均按 MIT 许可证使用。第三方组件来源与许可证在 Windows 包的 licenses 文件夹。

本项目以 MIT 许可证开源。
