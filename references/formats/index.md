# 分层格式索引

NS《軍靴をはいた猫》的 SCRIPT.PAK、跨指令续写、姓名双分支和系统菜单回填见 [軍靴 PAK](gunka-pak.md)。

SMILE GAME BUILDER 的 SGBDAT、YUKAR、名札与消息分页见 [TrueEyes PC 2.0](sgb-trueeyes.md)。

见 [KCAP 与 MSGFILE 双层点击](hadaka-fd.md)，适用于裸執事ファンディスク的 SCRIPT_LIST、编译脚本与创作源交叉验证。

先用当前资源证据选择一层，再打开相应主册。主册把同一工作链的读取、显示和写回经验放在一起；
一页涉及多层不证明它们相互等价。厂商、平台和歧义后缀只用于定位，不选择解析器。

按作品查工具用[资料检索](../../scripts/materials/index.md)；未收录游戏用[结构参考](../extraction/structural-reuse.md)。

```text
python -B scripts/materials/classify.py 游戏名 --json
python -B scripts/materials/find.py --format stcm2l
python -B scripts/materials/find.py --container cpk
```

分类查询保留报告章节、表行、跨平台对照和否定/推测状态。历史声明不代表当前资源已复验；同报告的不同作用域不能拼成运行链。

## 运行引擎/宿主

`msg.dat` 和 `snr.dat` 分别以 HMO、HSL 开头时，查 [HMO/HSL 的等待和选择](hmo-hsl.md)。

遇到 `pac2` 内连续 `SCR:2006` 块时，先查 [ScrPlayer 字表、名札与等待](scrplayer.md)。

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `unity` | [Unity](unity.md) |
| `kirikiri` | [吉里吉里 / KiriKiri](kirikiri-kag.md) |
| `reallive` | [RealLive](reallive.md) |
| `avg32` | [AVG32 / AVG2000](avg32.md) |
| `siglus` | [Siglus](siglus.md) |
| `bgi` | [BGI / Ethornell](bgi.md) |
| `artemis` | [Artemis](artemis.md) |
| `himauri` | [Himauri Script Engine](himauri.md) |
| `livemaker` | [LiveMaker / LiveNovel](livemaker.md) |
| `System39.ain` + `*SA.ALD` | [AliceSoft System 3.9](alice-system39.md) |
| `nscripter` | [NScripter / ONScripter](nscripter.md) |
| `yuris` | [YU-RIS](yuris-ypf.md) |
| `director` | [Adobe / Macromedia Director](director.md) |
| `BTMD` / `BTSL` / `BTOD` | [消息表与场景脚本](other-runtimes.md#btmd-v100) |
| `godot` | [Godot](godot-dialogic.md) |
| `renpy` | [Ren’Py](renpy.md) |
| `rpgmaker` | [RPG Maker / RGSS](rpgmaker.md) |
| `wolf` | [WOLF RPG Editor](wolf-rpg.md) |
| `smile` | [SMILE GAME BUILDER](smile-game-builder.md) |
| `scenario-kun` | [シナリオくん](scenario-kun.md) |
| `saisys` | [SaiSys](saisys.md) |
| `gswin` | [GsWin](gswin.md) |
| `ddengine` | [DDEngine / DDSystem](ddengine.md) |
| `lte-runtime` | [LTEngine（不等于 Unity 的 LTE 剧情层）](lte.md) |
| `malie` | [Malie](malie.md) |
| `madoka` | [Madoka / GScript](madoka-gscript.md) |
| `monoceros` | [Monoceros](monoceros.md) |
| `n2system` | [N2System](nitroplus.md) |
| `system-nnn` | [System-NNN](system-nnn.md) |
| `taskforce2` | [Taskforce2](taskforce2.md) |
| `advhd` | [AdvHD（报告声明的运行时名称）](advhd-wsc.md) |
| `yuuki` | [Yuuki! Novel](yuuki-novel.md) |
| `lovepeace` | [LovePeace ADV（报告用名）](lovepeace-adv.md) |
| `gcore` | [GCore](kogado-gcore.md) |
| `cotopha` | [Cotopha](entis-cotopha-sakura.md) |
| `flash-player` | [Flash Player](flash-avm1.md) |
| `adobe-air` | [Adobe AIR](air-woga.md) |
| `nwjs` | [NW.js 宿主](tyrano.md) |
| `almight` | [AlmightJS 哈希索引与项目宏](almight-past.md) |
| `blueimpact` | [BlueImpact（报告运行时名）](blueimpact-bsf1.md) |
| `overflowadv` | [OverFlowADV](overflow-adv.md) |
| `liam` | [LIAM（Takuyo 报告运行时名）](other-runtimes.md) |
| `foris-os` | [FORIS-OS](vividcolor.md) |
| `hsp` | [Hot Soup Processor / HSP](other-runtimes.md) |
| `katze` | [Witch / Katze](other-runtimes.md) |
| `homogeinst` | [HOMOGEINST](other-runtimes.md) |
| `comicply` | [ComicPly](other-runtimes.md) |
| `diesel` | [DieselEngineStudio](nitroplus.md) |
| `boys3` | [Boys3](other-runtimes.md) |
| `c-system` | [TextScript c-system](other-runtimes.md) |
| `pisys` | [pisys](other-runtimes.md) |
| `eme-rre` | [EME / RRE](other-runtimes.md) |
| `clearcolor` | [ClearColor（报告运行时名）](other-runtimes.md) |
| `m2-advengine` | [M2 ADVENGINE](m2-psb.md) |
| `phyreengine` | [PhyreEngine](other-runtimes.md) |

## 剧情子系统

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `utage` | [Utage](unity.md) |
| `naninovel` | [Naninovel](naninovel.md) |
| `dialogic` | [Dialogic](godot-dialogic.md) |
| `lte` | [LTE / TYB 剧情层](lte.md) |
| `sscn` | [SScn 剧情层](sscn.md) |
| `kag` | [KAG](kirikiri-kag.md) |
| `tyrano` | [TyranoScript / TyranoBuilder](tyrano.md) |
| `nml` | [NML_CODE / NML 运行层](nis-nml.md) |
| `pndr` | [Pndr / LukPlus 的 Lua 剧情层](lua-pndr.md) |
| `m2` | [M2 资源处理层（需另证剧情运行时）](m2-psb.md) |
| `orange-adv` | [Orange ADV / AdvGame 剧情层](orange-adv.md) |
| `voltage-advrun` | [Voltage AdvRun](unity.md) |
| `qoo` | [QuinRose Qoo 脚本层](kirikiri-kag.md) |

## 脚本/字库/数据格式

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `stcm2` | [STCM2](stcm2l.md) |
| `UNI2` / `Minku 07.0` / `SLPM_665.82` | [PS2 光盘、四字段 STCM2 与推进边界](stcm2l/cases/kohitsuji-ps2-20261214.md) |
| `SLPM_550.53` / `紫の焔` / `Shi no Homura` | [PS2 混合 UNI2、正文与定长辞典](mura-ps2.md) |
| `stcm2l` | [STCM2L](stcm2l.md) |
| `gss-scr` | [GSS SCR2 / SCR3](gss.md) |
| `scne` | [SCNE](bezel.md) |
| `scb` | [索引 SCB](bezel.md) |
| `hesl` | [HESL / HESE](hesl-hdlg.md) |
| `hdlg` | [HDLG / HDGL（报告拼写分别保留）](hesl-hdlg.md) |
| `ika-seq` | [IKA SEQ](ika-seq.md) |
| `als` | [ALS 消息与控制串](als-controls.md) |
| `wsc` | [WSC 字节码](advhd-wsc.md) |
| `ws2` | [WS2 字节码](advhd-wsc.md) |
| `gstl` | [GSTL 字符串表](stcm2l.md) |
| `gbnl` | [GBNL 表](stcm2l.md) |
| `uf` | [UF / FU / FFU 字库（分别匹配布局）](stcm2l.md) |
| `pgf` | [PGF 字库](kirikiri-kag.md) |
| `gim` | [GIM 图形](kirikiri-kag.md) |
| `bffnt` | [BFFNT 字库](bezel.md) |
| `pvf` | [PVF 字体](lua-pndr.md) |
| `psb` | [PSB / MPSB 类型化资源](m2-psb.md) |
| `cz2` | [CZ2 图集](cz2-info.md) |
| `sptheader0` | [SPTHEADER0 脚本](system-nnn.md) |
| `yox` | [YOX 脚本](yox-pack.md) |
| `aml-vml` | [VML 指令流（方言另判）](fpk-vml.md) |
| `ydp1` | [YDP1 / YDP-LSB](ydp1-lsb.md) |
| `live-lsb` | [LiveMaker LSB / TpWord](livemaker.md) |
| `tatc` | [TATC](tatc-rson.md) |
| `rson` | [RSON](tatc-rson.md) |
| `sc3` | [SC3](sc3-mpk.md) |
| `ssb` | [SaiSys SSB](saisys.md) |
| `sz-game-sd` | [桜坂一丁目一番地 · SD/LB 消息、选项与回想](sz-game-sd.md) |
| `st1` | [ST1 明文脚本](scenario-kun.md) |
| `asb` | [ASB 字节码](asb.md) |
| `nml-format` | [NML 脚本/数据库成员](nis-nml.md) |
| `scw` | [SCW 字节码](gswin.md) |
| `gsc` | [GSC 字节码（按头与消费者分方言）](xfl-gsc.md) |
| `ykc-yks` | [YKS 脚本](ykc-yks.md) |
| `ystb` | [YSTB](yuris-ypf.md) |
| `sco` | [SCO / DLL VM](sco-dll-vm.md) |
| `crpt-gsce` | [CRPT / GSCE](madoka-gscript.md) |
| `code16` | [CODE16 双字节指令流](d3p-code16.md) |
| `bsf1` | [BSF1 脚本](blueimpact-bsf1.md) |
| `pscb` | [PSCB 脚本](nk-paf-pscb.md) |
| `vl-file-tml` | [VL_FILE / TML](vsc-vl-file-tml.md) |
| `pct` | [PCT 消息表](planpeace-pct.md) |
| `obj-elf` | [PS2 OBJ + ELF 外部表](gungho-ps2-obj.md) |
| `nss-nsb` | [NSS / NSB](nitroplus.md) |
| `utxt` | [UTXT 序列化剧情](unity.md) |
| `scrvita` | [SCRVITA](3daisy-scrvita.md) |
| `embins` | [EMBINS 可执行代码与数据镜像](embins.md) |
| `pasc` | [PASC 脚本节点](pasc.md) |
| `opf` | [OPF 指令流（未证归属保留）](opf-unresolved.md) |
| `sct` | [SCT 指令流](baron-arc-sct.md) |
| `yuka` | [YUKA / YUKAR 序列化事件](smile-game-builder.md) |
| `lua` | [Lua 字节码/源代码](lua-pndr.md) |
| `avm1` | [Flash AVM1](flash-avm1.md) |
| `avm2` | [AVM2 / ABC](air-woga.md) |
| `sx-csx` | [SX / CSX](entis-cotopha-sakura.md) |
| `sgbdat` | [SGBDAT](smile-game-builder.md) |
| `adp` | [ADP 指令/表](fpk-vml.md) |
| `shsys-sc` | [SHSysSC（按构建验证）](shs-shsys.md) |
| `ein-snl-square` | [EIN / SNL（Square 单作方言）](other-runtimes.md#ein--shiina-rio-snl) |
| `shiina-rio-prince-scn` | [椎名里緒 v2.34 / WARC 1.5 / SCN（ぷり・プリ）](other-runtimes.md#shiina-rio-prince-scn) |

## 容器

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `cpk` | [CRI CPK](cri-archives.md) |
| `installshield-5-sz` | [SZ_GAME 裸盘、InstallShield 5 的 HDR/CAB](sz-game-sd.md#载体) |
| `afs` | [CRI AFS](cri-archives.md) |
| `bea` | [BEA / ASST0](bezel.md) |
| `lsdarc` | [LSDARC](gss.md) |
| `xp3` | [XP3](kirikiri-kag.md) |
| `ddp` | [DDP2 / DDP3](daisy2-ddp.md) |
| `ddp01` | [DDP0 / DDP1](ddengine.md) |
| `pf` | [Artemis PF / PFS](artemis.md) |
| `hxp` | [HXP 魔数分型](shs-shsys.md) |
| `shs6` / `shs7` | [SHS6 / SHS7](shs-shsys.md) |
| `hf-u2` | [HFU2 / UFFA](ika-seq.md) |
| `ogre-mrg` | [MRG / HED（Ogre 报告变体）](ogre-mrg.md) |
| `arc0` | [ARC0 / MLK2](arc0-mlk-adv.md) |
| `cdar` | [CDAR v2/v4、EBC/ETB 稀疏表、アンジェリーク ルミナライズ](cdar.md) |
| `koei-pack` | [PACK（Koei 报告中的具体布局）](pack-h2.md) |
| `thfs` | [THFS](thfs.md) |
| `rom2` | [ROM2](rom2.md) |
| `mnp` | [MNP / ARC!](mnp.md) |
| `nsac` | [NSAC](nis-nml.md) |
| `vf` | [LiveMaker VF](livemaker.md) |
| `npk` | [NPA / NPK3](nitroplus.md) |
| `nsa` | [NSA / NS2](nscripter.md) |
| `ypf` | [YPF](yuris-ypf.md) |
| `ykc` | [YKC](ykc-yks.md) |
| `vfs3` | [VFS3](vfs3-pak.md) |
| `selfpak` | [SelfPAK](selfpak-utf16-vm.md) |
| `memfs` | [MEMFS / membody](vridge.md) |
| `rofs` | [ROFS](dcvm.md) |
| `marc` | [MARC](evb-marc.md) |
| `evb` | [Enigma Virtual Box 外包](evb-marc.md) |
| `noa` | [NOA](entis-cotopha-sakura.md) |
| `libp` | [LIBP / LIBU](malie.md) |
| `qpk` | [QPK / QPI](kirikiri-kag.md) |
| `asar` | [ASAR](tyrano.md) |
| `pck` | [Godot PCK](godot-dialogic.md) |
| `sqlite` | [SQLite 数据库](aromarie-atl.md) |
| `unityfs` | [UnityFS / AssetBundle](unity.md) |
| `glnk` | [GLNK / MLK（音频归档需排除正文）](monoceros.md) |
| `rk1` | [RK1](sandaldash-rk1.md) |

## 压缩/变换

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `lzss` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `zstd` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `zlib` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `lz4` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `crilayla` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `ddwuhxb` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `mzx0` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `hlzs` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `rotl6` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |

## 平台封装

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `switch-packaging` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `vita-packaging` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `disc` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |

## 厂商

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `hunex` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `asgard` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `koei` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `kid` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `nis` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `vridge` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `nitroplus` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `broccoli` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `zerodiv` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `otomate` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `takuyo` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |

## 报告族名（层级需另证）

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `daisy2` | [Daisy2（报告族名，组件归属另证）](daisy2-ddp.md) |
| `bezel` | [Bezel（框架名，脚本 VM 另判）](bezel.md) |

## 歧义后缀/词元

| 对象 / 检索ID | 主册或后续检查 |
|---|---|
| `mes-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `spt-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `lsb-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `fpk-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `tat-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |
| `pak-extension` | 按当前资源建立独立证据；参见[判型](../extraction/identify.md) |

## 专用适配与复合格式对照

以下册名是有边界的资料组，不声明额外运行引擎。

- [DAT / 串联 ZIP-PAK / 长度记录 SCD](dat-pak-scd.md)
- [光盘镜像与 CHD：平台包装，不是游戏引擎](images.md)
- [PSP 薔薇ノ木ニ薔薇ノ花咲ク，AFS、链式 PK 与 VMC 消息](afs-vmc.md)
- [Solomon’s Ring PSP：匿名索引PAK与原生字库](indexed-pak.md)
- [KID 系百分号文本控制：AFS/THFS内层方言](kid-cp932.md)
- [LZS 包装、SCD 指令与 BC3 字库资源](lzs-scd.md)
- [MES / RES：独立方言、字节消费者与资源镜像](mes-res.md)
- [混合编码 SPT：字段与引用尚需分型的作品](mixed-spt.md)
- [Dessert Love PS2：ARC 与明文 ADV DSL](mmv-ps2-adv-dsl.md)
- [MZ命令流与SKTH幕间文字](mz-cmdstream.md)
- [Sakura 光盘 ARC2 / CP932 ADV](sakura-disc-arc2-adv.md)
- [Regista advGame：ScrPack 与 UTF-8 命令记录](regista.md)
- [sn.bin 记录流：LZSS、chunk 表与显示指令](snbin-records.md)
- [FPK/RLE0容器与SPT到ACT文本行的引用](swallowtail-fpk-spt.md)
- [明文 TAT：标签脚本与 MEMFS/RSON/RZ 包装](tat-text.md)
- [PSV行式ADV：脚本文本、指令字典与标签表](text-mode-adv.md)
- [ぴゅあらばフレーバー：SCR/YAM字段适配](tiramisu-scr-yam.md)
- [七字节PAC目录与半字节变换SRP脚本](tmr-hiro.md)
- [TOB 脚本与 PSPFS/DSARC/gzip 包装](tob-dsarc.md)
- [尚未判定的资源：逐层保留已知与未知](unclassified.md)
- [VSC：VDP 归档与其 LSB 脚本变体](vsc-vdp-lsb.md)
- [格式对照：ARCG/Kagura、AdvHD WS2与UTF-16移植记录](will-arcg-ports.md)
- [ARCG容器与Kagura长度指令流](will-arcg.md)
- [EVNT归档与EVT指令：裏語薄桜鬼方言](zerodiv.md)

需要具体字段/失败修复时，从主册进入对应专题；需要版本参数才读案例。原始来源路径和逐行证据仅在本机资料层。
