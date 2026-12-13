# 咕咕嘎嘎桌宠 · 七日换装版

**[下载安装版 EXE](https://github.com/Orange200/guga-desktopPet/releases/latest/download/GogaPet-Windows-Setup.exe)**　·　[下载免安装版 ZIP](https://github.com/Orange200/guga-desktopPet/releases/latest/download/GogaPet-Windows-Portable.zip)　·　[查看正式发布页](https://github.com/Orange200/guga-desktopPet/releases/latest)

适用于 Windows 10 / 11 x64，已包含 Python 和依赖。更换版本前先右键退出正在运行的桌宠。

- 安装版适合日常使用。双击安装程序，按向导完成安装，开机自启可选。
- 免安装版请先完整解压到自己可写的目录，再打开 GogaPet 文件夹，双击 GogaPet.exe。保留同级的 _internal 文件夹。
- GitHub 的 Code → Download ZIP 和 Source code 是源码。要直接运行，请选择上面的 EXE 或免安装 ZIP。

Windows 桌宠，跟着键盘输入打字，移动鼠标时伸手握鼠标，按回车拍桌。保留上班计时、待办清单和下班动画。

<p align="center">
  <img src="assets/skins/mon_suit/poster.webp" width="18%" alt="周一藏蓝西装">
  <img src="assets/skins/tue_shirt/poster.webp" width="18%" alt="周二白衬衫">
  <img src="assets/skins/wed_plaid/poster.webp" width="18%" alt="周三格子衬衫">
  <img src="assets/skins/thu_knit/poster.webp" width="18%" alt="周四燕麦针织衫">
  <img src="assets/skins/fri_hoodie/poster.webp" width="18%" alt="周五绿卫衣">
</p>

周一到周五依次穿西装、白衬衫、格子衬衫、针织衫和绿卫衣。周六换粉色小猪装，周日换小熊家居服。

## 从源码运行（开发者）

需要 Git 和 Python。开发环境使用 Python 3.13。仓库已包含七套皮肤和下班动画，下载后无需重新生成素材。

~~~powershell
git clone https://github.com/Orange200/guga-desktopPet.git
cd guga-desktopPet
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe main.py
~~~

排查启动问题时，用同一目录的 python.exe 运行 main.py 可以在终端看到错误信息。程序限制同时运行一个实例，切换版本前请右键退出旧版本。

## 使用

- 单击打开计时卡，双击打开待办清单。拖动桌宠可以调整位置。
- 右键打开菜单，可以调整大小、置顶、切换皮肤或退出。手动换装后会停用自动换装，重新勾选「按星期自动换装」即可恢复。
- 默认开启「按键冒泡动效」，输入时屏幕上会短暂显示按键。录屏、共享屏幕或输入敏感信息前，建议在右键菜单关闭该选项。
- 设置和待办分别保存在本机的 config/settings.json 与 config/todos.json。迁移电脑时请先退出桌宠，再复制自己的 config 目录。仓库只包含示例配置。

## 动作与测试

新版本分开合成衣身、袖子、手和键盘，修复了小熊系列举起键盘时的遮挡和缺帧。原片缺失的部分采用相邻帧重建。视线和手指动作取自预录素材。完整说明见 [动作修复记录](MOTION_FIXES.md)。

在已安装依赖的环境里，运行以下命令可逐帧查看动画并执行测试。

~~~powershell
.\.venv\Scripts\python.exe scripts/review_clips.py
.\.venv\Scripts\python.exe scripts/test_interaction.py
.\.venv\Scripts\python.exe scripts/verify_work_skins.py
.\.venv\Scripts\python.exe scripts/test_render_replay.py
~~~

工作服可以用仓库中的底图和小熊 WebP 重新构建。上游原始视频处理脚本需要另备原始视频，正常运行桌宠无需执行这些脚本。

## 来源与许可

本项目基于 [zhx-ic/goga-pet](https://github.com/zhx-ic/goga-pet) 的 88d856c 版本修改，保留原作者的 [MIT 许可](LICENSE)。新增工作日服装使用 AI 生成的服装底图。
