<img src="docs/icon.png" width="96" alt="AI 小助手图标" align="right">

# AI 小助手 V2.2

一个面向儿童的离线学习助手。保留原 AI 小助手 V1.0 的主界面、开场动画和四个功能，使用 Python 与 Pygame 重写，并加入约 29.8 MB 的 TinyStories 中文 15M 故事模型。

![AI 小助手 V1.0 原版主页封面](docs/cover.png)

项目图标使用原网页元数据里的 smallFaceUrl，封面使用 imgUrl。

## 下载

[下载 Windows x64 离线包](https://github.com/dainuofei/AI-XiaoZhuShou/releases/download/v2.2.0/AI-XiaoZhuShou-V2.2-Windows-x64.zip) · [查看所有版本](https://github.com/dainuofei/AI-XiaoZhuShou/releases)

完整解压后运行 `AI小助手-V2.2.exe`。压缩包内已包含中文故事模型，无需安装 Python 或额外下载模型。

## 界面

![AI 小助手 V2.2 主页](docs/home.png)

![单词纠正器、再也忘不了、试试谁最强和故事制造机](docs/scenes.png)

## 功能

- **单词纠正器**　试试开场动画里的 `applo`。点选 `apple` 就能看到拼写提示。单词库里的词会优先出现在候选里，保存原词不会让它自动通过词典检查。
- **再也忘不了**　输入备忘名称后，时间可以写成 `12051730`、`明天下午五点半`、`下周一 08:00` 或 `10分钟后`。核对日期后选「仅一次」或「每年」。程序运行时会提醒，重开后会补报过去 24 小时内错过的提醒。
- **试试谁最强**　一、二年级练加减法，三年级起加入乘法和整除。在同一轮里答错的题，隔两题再试一次。点主页上的熊猫能换年级。
- **故事制造机**　炼丹炉会轮流抽取原作里的七组难题，也能加入自己的地点、困难和解决办法。添加的素材优先用于下一篇。点「再讲一个」抽取新素材，读到最后一页点「换个讲法」就能用同样的人物和素材再写一篇。

### 炼丹炉是怎么讲故事的？

内置的 15M 中文模型在本机 CPU 上分三段写开头、经过和结尾。程序把时间、人物、地点、困难和解决办法放进简短的引导句。模型根据前文生成每一页的情节，程序检查完整性、重复和前后联系，再挑选合适的句子。小模型有时会用错词或跑题，可以用「换个讲法」重试。

书签旁的「本地模型分段创作」表示三页都通过了检查。手动点「用模板」、缺少模型、超过 20 秒或某一页多次生成失败时，程序会明确标示模板并显示一篇完整的备用故事。阅读和创作全程离线。

程序可完全离线运行。每次启动都会播放原版开场，可以点「跳过」。分界面右上角有「返回」按钮，F11 可切换全屏。

## 从源码运行

需要 Python 3.12。

```powershell
python -m pip install -r requirements.txt
python prepare_model.py
python .
```

`prepare_model.py` 会下载并校验两个模型文件，再把随源码附带的推理引擎放进 `model` 文件夹。不准备模型也能启动，故事功能会使用模板。

## 构建 Windows 包

```powershell
python -m pip install pyinstaller==6.22.3
python build_windows.py --work build --output dist --downloads model
```

构建脚本会校验模型哈希，并把程序、模型、分词器和推理引擎一起打包。

## 数据位置

年级、外观、单词、备忘和自定义故事条件保存在：

```text
%LOCALAPPDATA%\AI小助手\2.0\助手.sqlite3
```

V2.2 沿用 2.0 的数据目录，升级后原有数据仍然保留。

## 模型与许可证

- 故事模型：`adam89/tinyllamas-chinese` 的 `stories15M.bin`
- 分词器：`tok5000.bin`
- 推理器：`jia-zhuang/chinese-llama2.c`
- 模型和分词器合计约 29.8 MB，生成速度取决于 CPU 和故事长度。

项目代码采用 MIT 许可证，详见 [LICENSE](LICENSE)。模型、推理器和第三方依赖的许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
