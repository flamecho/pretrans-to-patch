# Unity 工具与游戏适配器怎么选

脚本已经保存却找不到，和没有脚本一样会造成重复逆向。这里把当前可用的通用辅助件、标题适配器及构建链连到实际源码。路径都相对本技能；不是“全部文件都可直接运行”的承诺。已知源版本以 case/report/源码 assert 为准，先读入口再执行。

## 先选能力层

| 层 | 放置位置 | 可以信赖什么 | 执行前补什么 |
|---|---|---|---|
| 数据级通用 helper | `scripts/_lib`、顶层 audit/verify | 明确格式子集与拒绝条件、合成测试 | 当前输入确实符合其schema与消费者 |
| 提取用标题适配器 | 所选材料的来源说明 | 原作品的读者、字段/版本断言及历史恢复方法 | 原版输入、依赖、固定路径/名字策略审核，分离reading/native输出 |
| 补丁构建/诊断快照 | 所选材料的来源说明 | 项目实际做过什么、错在哪里、原生合同和检查链 | 恢复本版输入、阶段产物、外部依赖；隔离执行，不能顶层直接改成品 |
| 新归档游戏工具 | 技能游戏工具总索引 | 源路径与哈希映射、补回缺失工具 | 按索引恢复同目录内部模块，不以文件同名当同版 |

动态库、解包器、TypeTreeGenerator、Mono.Cecil、字体文件从[依赖获取](../../../dependencies.md)和项目依赖记录准备；不要为了复现混入完整游戏或第三方实现。保留原脚本不是授权重跑历史安装/数据库更新。

## 可直接检查明确输入的辅助件

| 工具 | 精确用途与边界 |
|---|---|
| [trace_unity_level_font_refs.py](../../../../scripts/trace_unity_level_font_refs.py) | 枚举Data/level的组件文字与字体PPtr；decode_errors/schema_conflicts非零说明不完整；不判断active scene |
| [verify_unity_embedded_fonts.py](../../../../scripts/verify_unity_embedded_fonts.py) | 对明确列出的bundle核对FontData字节；不确认运行时确实用了该Font |
| [audit_outline_font.py](../../../../scripts/audit_outline_font.py) | supplied TTF/CFF 的cmap/outline/raster检查；不是Unity原生atlas覆盖检查 |
| [verify_tmp_sparse_append.py](../../../../scripts/verify_tmp_sparse_append.py) | 原/新规范化TMP表及已解码Alpha8做append/pixel保护；不解析Unity资源 |
| [tmp_sdf_metrics.py](../../../../scripts/_lib/tmp_sdf_metrics.py) | 已解码平面、已证contour/polarity的质心与quad/bearing计算；不自动决定标点排法 |
| [tmp_sdf_repack.py](../../../../scripts/tmp_sdf_repack.py) | 为选定SDF子集打包带padding的glyph cell；字体选择/物理格式另证 |
| [switch_alpha8.py](../../../../scripts/switch_alpha8.py) / [readback](../../../../scripts/switch_alpha8_readback.py) | 仅已守卫的单mip、对齐Switch Alpha8 block layout；非全部Texture2D格式 |
| [utage_book.py](../../../../scripts/_lib/utage_book.py) | 受限book网格读写与逆向恢复；不决定可见列、模式、缓存语义 |
| [il2cpp_literals.py](../../../../scripts/_lib/il2cpp_literals.py) / [pair append](../../../../scripts/_lib/il2cpp_pair_pool_append.py) | 指定已证元数据schema；保持索引append池；不证明native slot初始化或本版支持relocation |
| [json_text_intake.py](../../../../scripts/_lib/json_text_intake.py) | strict JSON与单独显式容错；不是可见文本全扫描 |
| [read_vita_fself.py](../../../../scripts/read_vita_fself.py) / [dump-view verify](../../../../scripts/verify_vita_fself_dump_view.py) | 已证C0 clear/compressed ELF32 ARM SELF及镜像视图；不是零售签名/rePatch兼容保证 |
| [verify_utf16_line_endings.py](../../../../scripts/verify_utf16_line_endings.py) | 原始UTF16LE+BOM CRLF/EOF合同检查，输入已经由caller选定 |

具体CLI参数先读docstring或无副作用parser，不可对历史builder一律跑 `--help`。它可能在parse参数之前导入模块并写正式目录。

## 提取适配器：按剧本层找到原作

下列链接指向目前已保留的自制入口；同目录 `_lib` 与 JSON 表是依赖，不能只拷一个入口。最新整合提取索引见[extraction/index](../../../../scripts/extraction/index.md)，公开来源和同源依赖准备见[材料检索](../../../../scripts/materials/index.md)。

| 游戏/层 | 已保存入口 | 使用注意 |
|---|---|---|
| Crown Mono/Utage | [crownbearer_unpack.py：材料检索](../../../../scripts/materials/index.md)、[crownbearer_extract.py：材料检索](../../../../scripts/materials/index.md)、[utage_crown.py：材料检索](../../../../scripts/materials/index.md) | 固定Unity6000.5.1、795/796/797，完整消费；已有缓存另存新工作区 |
| Utage系列/Despera | [utage_extract.py：材料检索](../../../../scripts/materials/index.md)、[utage_book_lines.py：材料检索](../../../../scripts/materials/index.md)、[desperadrops_extract.py：材料检索](../../../../scripts/materials/index.md) | 读当前列/尾cache；Despera特殊头修复不能推广 |
| Naninovel CMsg | [ukkari_extract.py：材料检索](../../../../scripts/materials/index.md)、[ato1_extract.py：材料检索](../../../../scripts/materials/index.md)、[love_legends_extract.py：材料检索](../../../../scripts/materials/index.md)、[astoria_extract.py：材料检索](../../../../scripts/materials/index.md) | 相同RefIds框架不等于相同原生表/语言/姓名策略 |
| CMsg comment/IL2CPP表 | [neon_dialog.py：材料检索](../../../../scripts/materials/index.md)、[redbell_dialog.py：材料检索](../../../../scripts/materials/index.md)、[sins_kaleido_extract.py：材料检索](../../../../scripts/materials/index.md)、[kaleido_native_tables.py：材料检索](../../../../scripts/materials/index.md) | 原生语音参数与comment正文分开；历史未决过滤必须按所选材料说明复核 |
| CSR | [vinculum_extract.py：材料检索](../../../../scripts/materials/index.md)、[spiral_memoria_extract.py：材料检索](../../../../scripts/materials/index.md)、[byakkotai_extract.py：材料检索](../../../../scripts/materials/index.md)、[teikoku_kaleido_extract.py：材料检索](../../../../scripts/materials/index.md) | opcode widths、题面、name init、匿名状态逐版；不是统一writer |
| SET_TALK | [honeyvibes_extract.py：材料检索](../../../../scripts/materials/index.md)、[crazychain_extract.py：材料检索](../../../../scripts/materials/index.md)、[swallows_extract.py：材料检索](../../../../scripts/materials/index.md)、[mixdunk_extract.py：材料检索](../../../../scripts/materials/index.md) | CSV/JSON、mode、REWORD、+和宏的本版合同分开 |
| WAS | [unity_scriptdatas_text.py：材料检索](../../../../scripts/materials/index.md) | 旧通用入口未必含Luckydog最新callsite/隐式TAB；其他版本工具按游戏与源版本检索 |
| UTXT | [busta_extract.py：材料检索](../../../../scripts/materials/index.md)、[btf_s2_extract.py：材料检索](../../../../scripts/materials/index.md)、[temi_extract.py：材料检索](../../../../scripts/materials/index.md)、[mist_extract.py：材料检索](../../../../scripts/materials/index.md) | 字符表/消息/choice/短信副源各自确认，旧输出有范围限制 |
| HuneX | [sspm_extract.py：材料检索](../../../../scripts/materials/index.md)、[dyc_extract.py：材料检索](../../../../scripts/materials/index.md)、[hunex_hlzs.py：材料检索](../../../../scripts/materials/index.md) | 外部HDLG与HESE对应；Starry历史尾缺及姓名未决不算全解 |
| SScn/7'scarlet | [sc7_extract.py：材料检索](../../../../scripts/materials/index.md) | 变换→gzip JSON→Positions/Buff，固定构建适配 |
| Konami GS | [tokimemo_gs1_extract.py：材料检索](../../../../scripts/materials/index.md)、[tokimemo_gs2_extract.py：材料检索](../../../../scripts/materials/index.md)、[tokimemo_gs3_extract.py：材料检索](../../../../scripts/materials/index.md)、[tokimemo_gs4_extract.py：材料检索](../../../../scripts/materials/index.md) | offset-key池和series共享表风险，非通用二进制扫描 |
| AdvGame | [inuwashi_extract.py：材料检索](../../../../scripts/materials/index.md)、[bossgirl_adv_extract.py：材料检索](../../../../scripts/materials/index.md) | 分发表、moji.tbl与branch范围，另立writer |
| LegacyGame/KAG | [kenka_doublepack_extract.py：材料检索](../../../../scripts/materials/index.md)、[kenka2_extract.py：材料检索](../../../../scripts/materials/index.md)、[kamigami_scr_extract.py：材料检索](../../../../scripts/materials/index.md)、[kannagi_extract.py：材料检索](../../../../scripts/materials/index.md)、[manege_extract.py：材料检索](../../../../scripts/materials/index.md) | JSON/明文/不同encoding与屏幕契约不能混用 |
| AdvRun Lua/CSV | [princess_closet_extract.py：材料检索](../../../../scripts/materials/index.md)、[makai_adoration_extract.py：材料检索](../../../../scripts/materials/index.md)、[makai_captivation_extract.py：材料检索](../../../../scripts/materials/index.md)、[makai_temptation_extract.py：材料检索](../../../../scripts/materials/index.md) | raw split/两层JSON、26列表、注册范围与名字上限各自不同 |
| Vita LTE/dbin/TKG | [yamanote_extract.py：材料检索](../../../../scripts/materials/index.md)、[tyb_fd_extract.py：材料检索](../../../../scripts/materials/index.md)、[heiligenstadt_extract.py：材料检索](../../../../scripts/materials/index.md)、[verite_extract.py：材料检索](../../../../scripts/materials/index.md) | 脚本/索引/Mono-AOT配对独立，绝不以Unity版本统一处理 |

## 原生补丁与排错源码：可复用的具体做法

| 需求 | 现有源码链 | 先读的边界 |
|---|---|---|
| CSR完整重建与标签引用 | [csr_native.py：材料检索](../../../../scripts/materials/index.md) → [case](../cases/akuyaku-ns-20261205.md) | 只变文本/label-relative offsets；该版WIDTHS和源锁不能放宽 |
| Utage选择显示/隐式identity分离 | [build_choice_flow_fix.py：材料检索](../../../../scripts/materials/index.md) → [VerifyChoiceFlow.cs：材料检索](../../../../scripts/materials/index.md) → [verify_choice_cpu.py：材料检索](../../../../scripts/materials/index.md) | 实际旧IL负控、原row回退、动态名/unknown passthrough；程序集不执行 |
| profile默认姓名最小修复 | [build_default_name_fix.py：材料检索](../../../../scripts/materials/index.md) | 只exact旧默认；不能普遍更新玩家save |
| 旧literal ID扩展中文池 | [build_native_text.py：材料检索](../../../../scripts/materials/index.md) → [verify_release.py：材料检索](../../../../scripts/materials/index.md) | matching metadata29 paired header,原索引与inverse；不是v39模板 |
| native slot未初始化/启动 | [probe_and_fix_literal_initialization_20261205.py：材料检索](../../../../scripts/materials/index.md) | 实际初始化分支、cold/warm/reentry，GC/allocator stubs边界 |
| CMsg语音/回看路由 | [audit_voice_route_revision_20261205.py：材料检索](../../../../scripts/materials/index.md)、[build_voice_native_hooks_20261205.py：材料检索](../../../../scripts/materials/index.md) | 所有query/store/playback读者；原参数数量/actor sentinel/GC barriers |
| Addressables CRC/size/hash | [audit_addressables_crc_v2.py：材料检索](../../../../scripts/materials/index.md)、[build_addressables_catalog_v2.py：材料检索](../../../../scripts/materials/index.md) | 二进制catalog型/记录所有者/分解块CRC；Berezinski复用前逐字段确认 |
| Vita AOT/资源最终核对 | [verify_release.py：材料检索](../../../../scripts/materials/index.md)、[verify_release.py：材料检索](../../../../scripts/materials/index.md)、[12月8日sources](../../../../scripts/materials/index.md) | 历史版本不同，最后用该次实际manifest/配对；不套旧64MiB纹理结论 |
| Alpha8受限动态边线shader | [build_alpha8_shader_prototype.py：材料检索](../../../../scripts/materials/index.md) | 专用native compiler/target shader与三层绑定，CPU近似非GPU实测 |

## 怎样从快照提取可复用能力

在新工作区按原目录结构复制**自己的**模块，先把输入/输出/源哈希、字体、旧稿和正式成品路径变成显式参数；不要先删掉 asserts 让它“跑起来”。从 parse/no-op/reopen/inverse开始验证，再逐项启用文本、字体、native-code、catalog及打包。把拒绝的版本、未知opcode、重复ID、越界stream当错误，而非fallback空串。

完整旧builder常包含过时状态、安装动作、被撤销候选及直接DB写入。先找主入口与所有写调用；只需要读者时提取纯函数，不将整个builder作为“只读工具”。部署/回收脚本不因已在skill内而获得新授权。

