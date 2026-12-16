# おもちゃ箱の国のアリス PSP：已验收 v0.2.0（2026-12-08）

本页保留用户验收后的作品证据与方法，不作为其他PSP游戏模板。`user_accepted:true`。代理曾观察PPSSPP v1.20.4画面，运行事实以下述记录为准，不扩成格式通用结论。

## 保留成品与证据

- 平台/作品：PSP，おもちゃ箱の国のアリス ～ Wonderful Wonder World ～，ULJM05995。
- 工具：`INPUT_PATH`；SHA-256 `a33ae4c2cfb547ed77e3b27a7b99da225eca7aba29298c08e3e27817d7b7280b`。
- ZIP：`INPUT_PATH`；SHA-256 `2bcd00823c5884bc724d417739ae3966f1e514822e88d3c633b369229c2c9d8c`。
- 本次修改94张GIM名牌和469个脚本绘制剧情选项；此前对白/系统与四个PGF替换沿发布记录继承，不作为图片翻译默认。
- 精简证据在 `assets/cases/alice-toybox-psp-20261208/evidence/`，历史快照在sources；`archive_manifest.json`记大小、摘要与原路径，共42份源码/配置及验收、PPSSPP、GIM/PGF、预览证据。构建器保留项目路径和依赖假设，只供检查适配。
- 运行观察记录的用户ISO在2026-12-09归档时已不在原路径。历史摘要与成员比较保留，没有恢复ISO/CPK或放进技能。
- 全文、原媒体、完整CPK/ISO、译库、字体二进制和发布载荷不附技能。
- 字源在共享 `INPUT_PATH`，保留OFL1.1。Bold OTF摘要 `19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5`；不为让旧构建器自包含而复制字体到案例。

## 本作资源事实

- `PSP_GAME/USRDIR/DATA.CPK`内有image/subimage.cpk，其name目录含94名牌。
- 剧本以name-image字段选择名牌，ShortScenario.tjs直接加载。Ace金/蓝两张为name/name_o_ace.gim与name/name_p_ace.gim，两张都改为艾斯。
- 成品DATA.CPK摘要 `fb7cfce0fa1be6f70b3bf8c9ea16cc9c85872cb2c3a45664ced9c26b820c234c`。用户所测 `INPUT_PATH]おもちゃ箱の国のアリス ～ Wonderful Wonder World ～_简体中文.iso` 摘要 `d023cff928c7d9f2c89d3b79b8e4c7db3bc434341fc1c2e96fc1811f53b159a0`，嵌套Ace两GIM与发布清单一致。
- 四个活跃PGF及3317码点所需集合仅限本作；每游戏重新推字数、步进、格子和缓存余量。
- 静态检查通过5种ISO布局、8拒绝用例，实际GUI生成与45内文件独立检查；运行与验收另存evidence/status.json。

## PPSSPP观察与限制

2026-12-08，正在运行的PPSSPPWindows64.exe v1.20.4（ULJM05995）画面显示中文正文，金色Ace名牌仍是日文エース。只读句柄核对确认上述ISO，DATA.CPK及两Ace GIM均与v0.2.0摘要一致。ReplaceTextures开启，但配置memstick/PSP/TEXTURES没有替换文件。代理只取可见帧，未发送输入或关闭进程。

这证明本会话有“画面与成品资源不一致”的观察，**未确定原因**；没有证明旧缓存，也没有冷重载结果。用户后来验收仍保留，不追认代理已解决差异。调查时不强关/重置用户模拟器。

## 源码复用边界

- sources/gim_native.py是本作验证过的原生解码/索引写回器，保头/调色板/填充及改动mask外索引，仅支持声明图块、4/8bpp、swizzle和列出的调色编码，依赖NumPy/Pillow。
- pgf_native.py、pgf_verify_independent.py限此PGF实现，先核版本，不称通用PGF库。
- build_revision_fonts.py、build_sharpen_preview.py、build_revision_release.py、verify_revision_release.py保存历史逻辑，含标题路径/本地导入，不能原样当通用命令。
- CPK重建和固定ISO模板有独立技能说明，不用此作品载荷构建器替换现用 `assets/psp-iso-patcher-template/`。
