# 提取辅助工具

[キンツキヨタケ](../../references/formats/kirikiri-kag.md#キンツキヨタケ) yotake-S 专用[读取器](kintsuki_kag.py)和[配置模板](kintsuki_kag.json)依赖 Python 3 标准库与同目录 dual_reading。使用 `--help`、`--self-test`，输入 XP3 审计目录和 ZIP 成员表，输出到新目录。

[export_trueeyes.py](export_trueeyes.py) 读取已核对的 SGBDAT v1 包，详见[版本与分页依据](../../references/formats/sgb-trueeyes.md)和[合成测试](test_trueeyes.py)。

Director 10.1 FGDM/FGDC 的展开资源索引与 `0002` 正文字节长度读取，见 [director_10_mmap.py](director_10_mmap.py) 和 [合成样例](test_director_10_mmap.py)。工具仅依赖 Python 标准库，可用 `--describe` 查看接口及检查边界；完整显示顺序、点击边界和剧情覆盖须另行核验。

AlmightJS 过去篇方言见[输入限制、模板和验证](../../references/formats/almight-past.md)。

PSP 明文 ELF 的只读命令字符串/交叉引用探针见 [psp_elf_command_probe.py](psp_elf_command_probe.py)。
先运行 `--describe` 或 `--help`；实际分析必须显式传 `--elf`，可用 `--dependency-dir`
指向隔离的 pyelftools 与 capstone 安装。它只列 ELF 节、地址反汇编及字符串引用，
不依据命令名/ID 推断运行时点击或分页语义。不是解密器，也不接受任意 PSP EBOOT/SELF。

通常让 AI 按任务选用工具即可。直接运行时，从本技能根目录调用；需要参数的工具可先阅读文件头或运行其 `--help`。下面的实现只负责各自明确的格式，识别命中或成功读出字符串都不能单独证明已经提取完整剧情。

## 从哪里开始

[風の殺意](../../references/formats/kirikiri-kag.md#風の殺意) 的 [MDF 清单](wind_disc.py) 和 [KAG 阅读稿](wind_export.py) 默认只核验，按哈希限定版本。两个入口均支持 `--help`。

| 任务 | 工具 | 说明 |
|---|---|---|
| 识别主要资源 | [identify.py](identify.py) | 给出签名与位置，结果是待核对的格式候选 |
| SaiSys 双指针核对 | [export_blue.py](export_blue.py) | 指定本体 SCRIPT，默认只读统计。仅已核实的《蒼の刻印》版本允许导出，见[使用条件](../../references/formats/saisys.md#双指针调用) |
| 查看局部二进制证据 | [probe.py](probe.py) | 限量输出魔数、字符串、整数、十六进制与熵；不把熵当作加密证明 |
| 保留可继续汉化的结构 | [extraction_records.py](extraction_records.py) | 核对来源字节、记录定位、姓名宏、控制码、分支和点击/页标识；阅读文本单独导出 |
| 检查阅读用原文 | [check_text.py](check_text.py) | 检查阅读导出的编码、字符台账、版式声明和显式页映射；不用于判定补丁记录中的宏是否应该删除 |
| 核对指定报告和文本 | [wrapup.py](wrapup.py) | 只检查明确传入的文件，不自动重提、修改技能、写入记忆或清理目录 |

```text
python scripts/extraction/identify.py source_resource
python scripts/extraction/extraction_records.py records.json --source-root unpacked --reading reading.txt
python scripts/extraction/extraction_records.py translated_records.json --compare-native records.json
python scripts/extraction/wrapup.py --report report.md --text reading.txt
```

`records.json` 必须由已经确认格式的适配器产生。阅读导出可显示默认姓名、合并显示软换行；后续制作补丁仍须使用保留原始身份与控制结构的记录，不能只拿阅读 TXT 写回游戏。`--compare-native` 对比原生字段、记录顺序、宏/控制码、分支及页界，允许 record 内 `text`、`display_text` 和顶层派生 `reading_rows` 变化；只改软换行还须单独冻结正文与派生映射。

## 容器和结构读取

PSP ISO 中出现 `afs01.afs`、`afs02.afs` 及 `vmc.pk` 时，见 [AFS 与 VMC](../../references/formats/afs-vmc.md)。[afs_vmc.py](afs_vmc.py) 只读目录及所需脚本，[baranoki_vmc.py](baranoki_vmc.py) 校验指定 PSP 版本并生成阅读稿。

| 工具 | 支持条件与边界 |
|---|---|
| [asar_reader.py](asar_reader.py) | Electron ASAR Pickle 头与普通打包文件表；核对填充、成员范围、可选十六进制 SHA-256 完整性、安全输出与拒绝覆盖。只读取所选成员，不执行应用。 |
| [iso9660.py](iso9660.py) | 2048 字节扇区、主卷描述符；核对大小端镜像，可显式用 `--name-encoding cp932` 读日文 PVD 文件名。拒绝多段、交错文件，不处理 Joliet、UDF 或 CUE |
| [raw_cd.py](raw_cd.py) | 2352 字节 MODE1 / MODE2 Form1 数据扇区；拒绝音轨、Form2 和残缺扇区 |
| [sz_sd.py](sz_sd.py) | [SZ_GAME SD/LB](../../references/formats/sz-game-sd.md) 的已知指令边界复查。`--offset` 接受十进制或 `0x` 偏移，`--lb` 校验选项标签。`--self-test` 只用合成数据。 |
| [cdi_iso9660.py](cdi_iso9660.py) | DiscJuggler v3 单会话、单条 2048 字节 MODE1 轨道的只读偏移视图；列成员或安全导出单个 ISO extent，不生成整盘副本；先核对 pregap、轨道长度与描述符边界。不支持混合/音轨、其他扇区模式、Joliet、Rock Ridge 或 UDF。 |
| [saisys_m.py](saisys_m.py) | SaiSys M 编号只读统计。默认 AA2B，`--dialect kago` 统计 A9FA，`--dialect kagosp` 另查特別編三段登记和消息数。`--self-test` 覆盖空白名札、缩进、选项和场景边界。详见[方言说明](../../references/formats/saisys.md)。 |
| [shs_hxp.py](shs_hxp.py) | SHS6/SHS7 魔数分型、成员跨度与 LZ 消费校验；不按 `.HXP` 后缀猜格式、不解析内层脚本或写回 |
| [xp3_audit_extract.py](xp3_audit_extract.py) · [索引测试](test_xp3_ranges.py) | XP3 单索引及[空首块链式索引](../../references/formats/kirikiri-kag.md#love-chase)静态清单，支持 `--help`；`--adlr-low-byte-xor` 仅在已证实该成员过滤顺序时显式启用，默认不变。 |
| [tsukigami_reading.py](tsukigami_reading.py) | [ツキガミ Windows 版](../../references/formats/kirikiri-kag.md#ツキガミ) 指定版本的单页阅读稿，未验证写回。 |
| [pfs0.py](pfs0.py) | PFS0/HFS0 成员表和精确名字导出；不解密，不声称验证 HFS0 内部哈希 |
| [nsac.py](nsac.py) | v2、0x26 条目表及镜像名字表；拒绝尺寸或镜像不符 |
| [libp_malievita.py](libp_malievita.py) | 明文 LIBP 的 20 字节名字、两张表及 1024 字节单位；不适用于任意加密 Malie |
| [noa_unpack.py](noa_unpack.py) | 未压缩 Entis/ERISA NOA 的 DirEntryA/DirEntry6 变体 |
| [hws_dpmx.py](hws_dpmx.py) | DPMX 32 字节条目和相对数据起点；忽略项不能当作覆盖已经闭合 |
| [air_kvs_dat.py](air_kvs_dat.py) | 简化 AIR KVS/DAT raw-deflate；报告解压/原样数量，原样回退需要核对 |
| [_lib/air_embedded_dat.py](_lib/air_embedded_dat.py) | 已证 BE-u32 尾索引偏移、raw-DEFLATE / AMF3 动态对象及内联键／二整数数组；拒绝引用变体，核对完整分区和消费，不替调用者猜成员压缩 |
| [pack_cmp.py](pack_cmp.py) | VividColor PACK 尾索引、UTF-16 名字和对应 LZSS 变体；XML 阅读视图仍需证明显示规则 |
| [evb_rpgmaker_unpack.py](evb_rpgmaker_unpack.py) | 已确认的未压缩 EVB 常规文件记录，只读出 JSON/JS，不运行程序 |
| [hunex_hlzs.py](hunex_hlzs.py) | 0x20 头、4096 字节字典、LSB flags 的 HLZS 变体；严格核对尺寸与消费量 |
| [rxdata_scripts_dump.py](rxdata_scripts_dump.py) | 通过另行安装的 rubymarshal 读取 Scripts.rxdata，再解压 Ruby 脚本；不执行 Ruby |

## 脚本与显示信息

[export_koiiro.py](export_koiiro.py) 默认[恋色の絵具 本篇](../../references/formats/saisys.md#恋色の絵具-本篇)，`--special` 选择[特別編](../../references/formats/saisys.md#恋色の絵具-特別編)。两版分别核验双哈希。按静态消息提交与剧情选择导出，不能据此推定实机点击。

[export_gekka_sp.py](export_gekka_sp.py) 直接读取[月下の契り 特別編](../../references/formats/saisys.md#月下の契り-特別編)的单轨 IMG，区分同名关联记录，输出成员表、排除清单、逐行映射和阅读稿。用 `--help` 查看四个新建目标。

[export_gekka.py](export_gekka.py) 限定[月下の契り PC 本篇](../../references/formats/saisys.md#月下の契り-pc-本篇)两份 SSB 哈希，验证 0xA9F7 消息、0xABEB 选项及 0xAC15 分组后输出静态阅读视图。实机点击边界未经验证。ISO PVD 名字编码不明时用 `iso9660.py --name-encoding raw` 保留原始标识。

[reallive_events.py](reallive_events.py) 可从已解析的事件清单复查场景摘要、直接跳转以及带正文返回选择的候选点，适用范围见 [RealLive](../../references/formats/reallive.md)。

| 工具 | 支持条件与边界 |
|---|---|
| [air_abc.py](air_abc.py) / [air_body2.py](air_body2.py) | SWF/ABC 常量池、方法体与局部反汇编；候选方法头需要结构核对，不执行 ActionScript |
| [ns_extract.py](ns_extract.py) | NScripter 明文/XOR84 阅读视图，显式 click/page/dual 与姓名策略；须保留独立的原生记录和分支依据 |
| [_lib/kag_lexer.py](_lib/kag_lexer.py) | KAG UTF-8 文本/标签与来源行列；不执行脚本，当前检查视图不展开宏体，标签名中的单引号不会误作属性引号 |
| [_lib/taskforce_text.py](_lib/taskforce_text.py) | 已证 Taskforce2 CP932 连续消息块；调用方提供姓名标记／命令表，保留姓名与语音键及源跨度；不解 DXArchive、不猜页界或密钥 |
| [_lib/lua52.py](_lib/lua52.py) | 固定小端 Lua 5.2 块头与完整原型闭合；其他字长、版本或数字表示拒绝 |
| [_lib/lua_literal.py](_lib/lua_literal.py) | 非执行的 Lua 字面量赋值与表；保留数组顺序，拒绝函数调用和重复键 |
| [_lib/csr.py](_lib/csr.py) | CSR1.00；调用方提供已经证明的命令宽度/字符串操作码，不含角色名表 |
| [_lib/kuv_tables.py](_lib/kuv_tables.py) | C0DEABC1/KUV 压栈调用及窄 RSON 表结构，不含游戏默认名和清洗逻辑 |
| [_lib/system_nnn.py](_lib/system_nnn.py) | SPTHEADER0 / XOR-FF / 字地址命令与串表；显示命令需对实际构建确认 |
| [_lib/gss_scr3.py](_lib/gss_scr3.py) | SCR3 六字节命令头和类型化参数；必须检查返回的错误位置 |
| [_lib/lsdarc_index.py](_lib/lsdarc_index.py) | LSDARC V.100 索引；压缩算法另行取得，不附带第三方实现 |
| [_lib/bezel_voltage.py](_lib/bezel_voltage.py) | SCNE/ASST0、BIN_、索引 scb_；Zstandard 另装，语义仍由原生显示调用确认 |
| [_lib/sgb.py](_lib/sgb.py) | SGBDAT v1/YUKAR v9 类型化事件；事件尾及资源版本为显式参数 |
| [_lib/tkl_type2.py](_lib/tkl_type2.py) | 已确认 TKL type2 字典树压缩变体，检查输入闭合与输出长度 |
| [npa_nrbf.py](npa_nrbf.py) | 非执行的 NRBF 检查器；旧解析器可能返回部分视图，需要另证完整消费，不附带 GARbro 数据库 |
| [parse_tyrano.js](parse_tyrano.js) | 在隔离的 Node VM 中调用输入作品随附的 `kag.parser.js`，只分词 `.ks` 并保留源行；不执行剧情标签或 Electron 游戏代码。 |
| [tyrano_v4_lexer.py](tyrano_v4_lexer.py) | [星屑へリオグラフ已证UTF-8子集](../../references/formats/hoshikuzu-heliograph.md)的独立词法器；显式单个输入和全新JSONL输出，保留token索引、物理行与字节范围；不是通用KAG解析器或阅读稿导出器。 |

## 单脚本结构检查

```text
python -B scripts/extraction/inspect_script.py scene.scr --format scr3 --out native.json
python -B scripts/extraction/inspect_script.py scene.tatc --format kuv --out native.json
```

SCR3入口要求16字节 `SCR 3.00` 头、六字节指令头、指令内终止字符串、严格CP932与完整消费；
只有已独立确认逻辑指令后恰有单NUL时传 `--final-nul`。未知类型、截断或多余尾部拒绝。
KUV入口使用C0DEABC1/KUV描述符、UTF-16LE和完整压栈调用合同，记录全部命令及参数；
不会展开默认名、裁掉控制、推断消息/点击/页界。两者均输出源摘要及精确字节跨度，拒绝覆盖。
这是结构检查JSON，尚不是已标注显示角色的提取交接，也不提供写回。

## 阅读视图诊断与测试

[reading_projection.py](reading_projection.py)只处理已确认的一次完整发言及其点击段：显式传入发言类型、姓名和补引号授权，首段冠名，保留完整原生包装，识别句首引用而不误认外框。输入分段不变，输出可交给 [dual_reading.py](dual_reading.py) 排双版。只依赖标准库；`--help`、`--example`、`--self-test` 均不访问游戏或成品，行为测试见 [test_reading_projection.py](test_reading_projection.py)。

[lm_event_segments.py](../lm_event_segments.py)仅处理已经确认语义的规范化事件，不代替各作的glyph适配器。[组合合成测试](test_lm_event_segments.py)覆盖空等待、空页号推进、软换行与定时等待、默认姓名和首段名札，以及双版的两种投影；不读取游戏、候选或正式TXT。

[scan_jp.py](scan_jp.py)、[dup_probe.py](dup_probe.py) 和 [struct_probe.py](struct_probe.py) 仅用于定位候选，不能据此删句、去重或改变页界。

```text
python -B -X utf8 -m unittest discover -s scripts/extraction -p "test_*.py"
python -B -X utf8 scripts/extraction/selftest.py
```

测试使用合成结构，不会启动游戏。`test_workflow.py` 和新结构测试可通过 `VN_TEST_TMPDIR` 指定隔离目录。阅读品检的字符台账需要先结合原文核对；不能把新生成的台账当作字符正确的证明。

第三方工具不附带；范围与来源说明见 [provenance.md](provenance.md)。

单文件含混合 ASCII 的 CP932 候选片段改用 `probe.py jp-runs 文件 --off 起点:终点 --scan-bytes 字节数`。默认最多读取 16 MiB，显式窗口上限 64 MiB；`--top` 只限制显示，不能证明扫描范围完整。目录候选排名仍用 `scan_jp.py`。
