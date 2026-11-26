<img src="docs/icon.png" width="96" alt="AI 小助手图标" align="right">

# AI 小助手 V2.1

一个面向儿童的离线学习助手。保留原 AI 小助手 V1.0 的主界面、开场动画和四个功能，使用 Python 与 Pygame 重写，并加入约 29.8 MB 的 TinyStories 中文 15M 故事模型。

![AI 小助手 V1.0 原版主页封面](docs/cover.png)

项目图标使用原网页元数据里的 smallFaceUrl，封面使用 imgUrl。

## 下载

[Windows x64 发布包](https://github.com/UknownPerson/AI-XiaoZhuShou/releases/latest)

## 界面

![AI 小助手 V2.1 主页](docs/home.png)

## 功能

- **单词纠正器**：离线查词、拼写纠正和生词保存。
- **再也忘不了**：按月日时分设置提醒，支持到期提示和错过的提醒补报。
- **试试谁最强**：按年级生成加减乘除口算题。
- **故事制造机**：在本机 CPU 上生成童话结尾，可增加地点、困难和解决办法。模型不可用或超时会自动使用模板。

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
python -m pip install pyinstaller==6.12.0
python build_windows.py --work build --output dist
```

构建脚本会校验模型哈希，并把程序、模型、分词器和推理引擎一起打包。

## 数据位置

年级、外观、单词、备忘和自定义故事条件保存在：

```text
%LOCALAPPDATA%\AI小助手\2.0\助手.sqlite3
```

V2.1 沿用 2.0 的数据目录，升级后原有数据仍然保留。

## 模型与许可证

- 故事模型：`adam89/tinyllamas-chinese` 的 `stories15M.bin`
- 分词器：`tok5000.bin`
- 推理器：`jia-zhuang/chinese-llama2.c`
- 模型和分词器合计约 29.8 MB，生成通常约 0.2–0.3 秒

项目代码采用 MIT 许可证，详见 [LICENSE](LICENSE)。模型、推理器和第三方依赖的许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
