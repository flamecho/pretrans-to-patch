# M2 ADVENGINE：MDF/PSB、Scn 剧情与字体资源

M2 ADVENGINE是运行时，PSB是结构化数据格式，MDF是外包装，Squirrel/Sqrat参与系统逻辑。PSB也被其他运行时用作媒体，不能见 `.psb` 就选本剧情解析器。《Beyond The Future》《恋戦》PSP与《雅恋 あわゆき》提供了不同层的实证。

## 根索引、安装镜像和成员

`fileinfo.psb.m`可为MDF包装根PSB，里面 `umd_root` 记录成员长度和偏移。某些构建全部body只在 `INSTALL.BIN`，先验证其PGD认证包装并按已证数据相对位置读取；把密文偏移当明文会出现看似“PSB键错误”的随机数据。

`*_info.psb.m` 与 `*_body.bin` 成对：info的 `file_info` 定位body中的成员，成员再按其命名和头识别MDF或原始数据。裸 `voice_body.bin`、图片body不应盲目解MDF。源BOOT.BIN全零占位也不是当前运行时代码，分析应取有效EBOOT解出的ELF。

MDF的算法输入可能包含外部配置与完整逻辑文件名；同名路径、后缀或大小写会影响结果。来源特定输入由用户提供/本地恢复，不在手册附值。解壳后再验证PSB头、索引和资源引用；单一可读JSON不足以证明body正确。

## Scn 结构与播放顺序

场景PSB可含 `scenes[]`、`texts[]`、`lines[]`、`selects[]`、`selectInfo` 和 `nexts[]`。已证 `texts` 的一项可为 `[speaker,?,text,voice,flags,state]`，state还含窗口与对象参数。按字段身份读取，不把JSON所有字符串扁平导出。

`scenelist`的 storage/target/title/textCount/selects提供播放和登记线索，先与实际场景集合交叉。菜单标题不等于剧情标题卡。未被主列表引用但有文本的成员另审，不按文件名统一删。

`textCount`可计入选择或其他节点，必须先确认当前定义，再与 `len(texts)` 对账。`nexts`与选择目标保留分支，编译文件顺序不自动是阅读顺序。

## 消息、选择和动态姓名

文本字段内LF、速度/颜色和停顿控制分别解析；一项是否一次点击由显示调用和窗口状态确认，不能只看表数组。名札为独立字段，即使阅读版不冠名也保留源身份。

`selects[].text`用于普通选择，map/chara/town可能另有地点或人物选择。互斥条件下同目的地的两条记录不可在结构化记录中删除；阅读需要折叠时说明依据。`selectInfo.message`可能重复前一提示，也可能有独有显示，须查消费者。

`$f.name;`、`$playerName;`、`$cf.playerName;`属于不同构建语法，默认值从当前初始化/override提取，保留宏和顺序。出现另一分册角色的选项不证明当前资源包含该路线正文，需查实际成员及入口。

## 字库要从元数据追到真实像素

PSB/MPSB的字体元数据、texture page、palette、rect和字形前进量形成完整链。某已验收字体有六槽、三字号和两个变体，共36份资源；替一张16px不能代替全部槽。

《雅恋 あわゆき》的对应盘点是六槽、8／16／24px、变体 0／1 共 36 份。普通对白仍请求 16px，辞典标题可请求 24px；大字号资源存在不意味着正文会自动切换。不同槽和重复资源即便共用轮廓，也各自保留原生栅格网格。

CI4必须按当前16项调色板量化，透明项不一定为0。填充、黑描边和运行阴影分开；共同基线不以每字墨迹居中替代。高倍采样一次缩小后再量化，预览经过真实编码及独立回读。

《雅恋 あわゆき》r2 全量构建中，四份 24px variant 1 的量化字形比原前进宽度多 1px，构建因而失败；r3 仅对超格字形做已批准的局部拟合，保留原前进宽度后重新量化验证，没有裁掉笔画或扩大字距。对每种字号／变体重新检查格外墨迹及样本一致性，包含逗号、句号和 ASCII 自然步进，不能将该修复推广为所有汉字统一缩窄。

## 写回与封包

选择外部编译器前记录PSB版本、资源类型、解编译选项和依赖，保留未知字段。编译后重新打开PSB和body，检查索引、调色板、UV/stride与必需字形。字体增长还要核对加载缓冲和缓存，不只看JSON计数。

外层有认证安装镜像时，重新生成后独立解密并与目标明文比较。安装程序外观/ISO布局修订应冻结已验收原生资源摘要，避免包装修订意外重烘字库。

源码调用和图集资源检查并非完整峰值内存测试。包装 EXE 与原生资源分别验收，完整 ISO 不收入补丁 ZIP；最终扁平交付 ZIP 的成员／哈希检查不能替代 EXE 内部差分、PSB／body 及图集回读。

## 工具与检查

在[材料检索](../../scripts/materials/index.md)查询 `btf_mdf.py`、`btf_carve.py`、`iza2_unpack.py` 和《雅恋》字体重建/回读工具。外部 FreeMote/PsbDecompile/PsBuild 从[依赖说明](../dependencies.md)取得，不附第三方实现或游戏配置。

《雅恋》工具可按 `audit_visible_surfaces.py`（槽与资源盘点）、`rebuild_patch_fonts_rasterized_20261205_r3.py`（r3 全量重建）、`verify_rasterized_fonts_20261205_r3.py`（独立回读）及 `preview_native_font16_vs24_20261205_r1.py`（原生 16／24px 对照）定位；这些快照依赖该作元数据、36 份基线及外部编译器，不是通用 PSB 命令。通用[扁平交付 ZIP 检查器](../../scripts/verify_release_bundle_zip.py)只验证其声明的包装范围。外部工具从各自上游取得，许可证及版本记录另行保留；案例中的全量约 117k 映射验证、批准样本及 GUI 未实操边界分别记录。

资料定位：`e671634d12e9a3`、`8775d5a83aaa39`、`63feae47aa9ba0`；字体细节见[已验收栅格化案例](m2-psb/cases/miyako-aw-psp-font-rasterization-20261205.md)。分开报告解壳读取、PSB无改写往返、字体像素回读、封包与实际游戏运行。
