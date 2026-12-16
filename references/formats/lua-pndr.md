# LukPlus ADV / Pndr：Lua、PVF字体与Vita SELF

资料层级：剧情系统、语言、字体及平台容器分层。

## 同IP不等于相同运行时

SRX Rev Vita为LukPlus ADV/Pndr加Lua；PSP STARDUST LOVERS为PACK/YOX。即使共用主角和@Vs宏，指令、容器与显示完全不同。先定位source/compiled Lua及本版版本、端序、number/instruction尺寸；Lua语言本身也不是统一ADV引擎。

多数Rev脚本UTF-8/BOM，easing.lua为CP932，逐成员严格解码。编译Lua的Proto、常量类型/长度/索引要同步重建，不替换裸二进制字符串后直接保存。

## Msg、名札与选择的真实路径

本作Msg(id,text)进入MsgAnimation，无条件先FontIdClear再建新文字缓冲。@K只跳过后置FontClear，通常把文字留给选择浮层，下一Msg仍重画。因此“无清框标志”不等于自动追加，也不需生成两份相同点击/整框文本。

MsgName写独立FONT_MSG_NAME；MsgSelect是变参，stMsg是额外剧情包装。@Vs00/01按ReplaceCharName处理，而@I在本作被直接剥除、无分页语义。默认名、显示别名与语音/资源/bonus lookup键分离，不能翻译一个角色串后破坏所有查找。

静态角色显示映射先于玩家自定义姓名替换；语音／特典菜单可能还需要独立显示别名，查找键仍保持原样。保留执行语法、返回值、格式宏及多词姓名／敬称原子，追加或过滤变化须追到真实消费者。

本篇、news、special、章节选择和系统UI逐通道盘点。旧阅读未收系统确认/标题标签，完整汉化应另核对；图片profile不猜写成文字。

## PVF字体与容量

跟踪scePvfOpen参数和系统face索引；本作index1实际是jpn1.pvf / SCE Matisse JPN，不能凭外观称Rodin。字体文件的Optical Regular和原生weight500分别是字族属性与调用参数，不自动改成替代字体500。

按实际pt/DPI、字距、轮廓hinting、cmap/GID和基线做原生样本对比。源字体子集需验证批准样本、所有必需字符、原kana/Latin/symbol与合法姓名输入域。文件小于pool不证明峰值内存安全，任意Unicode输入也不保证。

子集还须保留并检查 family／PostScript 名称与已批准的轮廓／栅格结果。先证明实际选择的是平台 PVF 还是用户字体路径；附近固件中存在某份字体不等于对白使用它。替换轮廓须有适用许可，固件模块／字体及重建的原生可执行文件不作为技能归档发布物附带。

## SELF、ELF和部署

原EBOOT的SELF头、嵌入ELF、附加PH表与segment分片分别映射。某Vita3K路径从另一mirrored ELF头取copy长度，只有确认该loader及源结构后才修双视图；不能推广为所有PSV的补丁步骤。

明文ELF可解析或CPU函数能输出中文不证明SELF能启动。不得把ELF改名eboot或保留失效认证。FSELF、rePatch和模拟器overlay明确适用环境，最终ZIP回读Lua/font/CPK/EBOOT与头视图。

加密 SELF 改字节后，原认证不再有效；修订保留目标所需的容器、段标志和压缩。只有追到镜像头／表的实际复制区间后才启用双视图检查，明文或压缩 FSELF 解码成功仍不证明能启动。随附受限读取器与条件审计器会拒绝不支持的格式，不执行、签名或解密游戏可执行文件。

详见[SRX Rev案例](lua-pndr/cases/srx-rev-psv-20261205.md)与[PVF/Lua/SELF专项](lua-pndr/details/vita-pvf-lua-and-self-debugging.md)。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `srxrev_extract.py`：在技能目录运行 `python -B scripts/materials/find.py srxrev_extract.py --kind source`。

- `build_scripts.py`：在技能目录运行 `python -B scripts/materials/find.py build_scripts.py --kind source`。

- `query_native.py`：在技能目录运行 `python -B scripts/materials/find.py query_native.py --kind source`。

- `read_vita_fself.py`：在技能目录运行 `python -B scripts/materials/find.py read_vita_fself.py --kind source`。

- `verify_vita_fself_dump_view.py`：在技能目录运行 `python -B scripts/materials/find.py verify_vita_fself_dump_view.py --kind source`。

- [Vita3K v0.1.2 双头修复构建](../../scripts/materials/objects/f6/f6bc4ae9b008071c4036aa32e0d90da867fbbb4fa4e2792ec1cd1f2bca9d2625.py)与[最终转储视图验证](../../scripts/materials/objects/e5/e53eb7d80eeff34c0a184a3e1979262a9c126cae33eab271e0471d5f053f0ef1.py)：仅对应 SRX Rev 已证加载路径。用户接受该版与硬件包未实测分别记录。

- Scared Rider Xechs Rev：结构知识卡。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
