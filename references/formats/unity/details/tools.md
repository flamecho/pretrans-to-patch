# Unity 工具与游戏适配器怎么选

脚本已经保存却找不到，和没有脚本一样会造成重复逆向。这里把当前可用的通用辅助件、标题适配器及构建链连到实际源码。路径都相对本技能；不是“全部文件都可直接运行”的承诺。已知源版本以 case/report/源码 assert 为准，先读入口再执行。

## 先选能力层

| 层 | 放置位置 | 可以信赖什么 | 执行前补什么 |
|---|---|---|---|
| 数据级通用 helper | `scripts/_lib`、顶层 audit/verify | 明确格式子集与拒绝条件、合成测试 | 当前输入确实符合其schema与消费者 |
| 提取用标题适配器 | `assets/extraction-history/scripts` | 原作品的读者、字段/版本断言及历史恢复方法 | 原版输入、依赖、固定路径/名字策略审核，分离reading/native输出 |
| 补丁构建/诊断快照 | `assets/cases/<case>/sources` | 项目实际做过什么、错在哪里、原生合同和检查链 | 恢复本版输入、阶段产物、外部依赖；隔离执行，不能顶层直接改成品 |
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

下列链接指向目前已保留的自制入口；同目录 `_lib` 与 JSON 表是依赖，不能只拷一个入口。最新整合提取索引见[extraction/index](../../../../scripts/extraction/index.md)，历史来源总说明见extraction-history。

| 游戏/层 | 已保存入口 | 使用注意 |
|---|---|---|
| Crown Mono/Utage | [unpack](../../../../scripts/materials/objects/8d/8db52b9d6dd179b715fa54d254481997b5b1f4149e9975af88a5d797a22b6676.py)、[extract](../../../../scripts/materials/objects/88/885c680246fc38cb64fef00524fbf2a0c14de3214248383e589e94d4d0058b10.py)、[layout nodes reader](../../../../scripts/materials/objects/53/535892d3ec51c11de5887eb34e60fcce4e76b398bea5611e619c621b4ef15a4c.py) | 固定Unity6000.5.1、795/796/797，完整消费；已有缓存另存新工作区 |
| Utage系列/Despera | [utage_extract](../../../../scripts/materials/objects/7c/7cad96014dfc607854f1d53ad2a532ced8fac760dca309b348c0366e464d91bb.py)、[book lines](../../../../scripts/materials/objects/76/7642555086a21f3df9ab317844bc6628b206e83408c92b1aa13d563f7abc8dc7.py)、[Despera](../../../../scripts/materials/objects/22/223be5ce7f5a7bbf1ae63a4cb4c8e65c7aeccce183b1b406a43b105287110a9f.py) | 读当前列/尾cache；Despera特殊头修复不能推广 |
| Naninovel CMsg | [うっかり婚](../../../../scripts/materials/objects/64/64623e0d78cce64d46ef4f46daa2bc388f85960eaef7ebf8b7cf729702182f2d.py)、[あと1%](../../../../scripts/materials/objects/91/919d104d5b18b94b755050239753213a38d126d555f62f0cf03fc37882f6681c.py)、[Love & Legends](../../../../scripts/materials/objects/39/398d7b48464e345b151304af4ecc42897ce1f3e16999069c9d1027dd2bfa239a.py)、[Astoria](../../../../scripts/materials/objects/91/9150253cb1189f9c601e9ade6820eb56cc9f37316ec9b0bea60dc989d8149492.py) | 相同RefIds框架不等于相同原生表/语言/姓名策略 |
| CMsg comment/IL2CPP表 | [Neon](../../../../scripts/materials/objects/b9/b904a409e6ae62eb1a684bfb1b5f0a66bfc3a17a5f54c49f6294c7b3ed7fcf3e.py)、[Redbell](../../../../scripts/materials/objects/fd/fd9f12affbdc0108a6df1357f515f2c4a439b9b7c6d5a6d7e7b5b302ad9c1759.py)、[KALEIDO](../../../../scripts/materials/objects/b5/b503e9d2e8f1ef77b95d9167bb0990be7626112d8d3f7b20c26ae55c16a92314.py)、[native tables](../../../../scripts/materials/objects/1e/1e8da20ecf2830a95c8069187bbafbcf21564b3f5acefc91eec9ba5b1e919e71.py) | 原生语音参数与comment正文分开；历史未决过滤见原报告 |
| CSR | [Vinculum](../../../../scripts/materials/objects/46/465c7307389e9044a1b6917205670f6682f0e2606bcbaeddb23137d4b51c5d06.py)、[Spiral](../../../../scripts/materials/objects/3e/3e592a37072a145c9b4d58240d86352f03bdf3e1c0dd0aa632bc74142c18126f.py)、[白虎隊](../../../../scripts/materials/objects/8e/8e531f393766234ddfb28ea6ee7ec70e785d82cbfe07fba02b38c12e595aa02a.py)、[帝國](../../../../scripts/materials/objects/92/92e5374e62bf09da0ba82c663f6e95387d8b93c9713f3b291ed45a0818f306e8.py) | opcode widths、题面、name init、匿名状态逐版；不是统一writer |
| SET_TALK | [HoneyVibes](../../../../scripts/materials/objects/95/9583448a4b231eb2fcc6c9db4edc03f547e07fa42081e6f12f3dc10ba2f0c5a6.py)、[CRAZY CHA!N](../../../../scripts/materials/objects/4e/4e1edd1ae2776ca6fd04c944c62da7882f01216732db761b9b48ee4467ce9e11.py)、[My9](../../../../scripts/materials/objects/f5/f573da4b91025e3d41401765ab2aae789269753477dd56666e2d230834fc57e8.py)、[MIX DUNK](../../../../scripts/materials/objects/af/af42571d6dc9afb8b26f10cdabcaf4eef12d8e5609266bb00695983d841d19ab.py) | CSV/JSON、mode、REWORD、+和宏的本版合同分开 |
| WAS | [scriptdatas reader](../../../../scripts/materials/objects/0b/0b41aed97c2ec9669374cc4960dac04635da79997fab559efe8c66cc4b45d0be.py) | 旧通用入口未必含Luckydog最新callsite/隐式TAB；新报告工具另按游戏归档检索 |
| UTXT | [BUSTAFELLOWS1](../../../../scripts/materials/objects/c6/c6ec7d2c20094f171e949331e818f55e79a5588686c68413ad285a5f840d1ea2.py)、[S2](../../../../scripts/materials/objects/78/786391d883f9435af2b269256a5974c38cbf10805d5f9faa57c459916b2be37f.py)、[Temirana](../../../../scripts/materials/objects/48/4897f52755622045ab13665851b0783b1b2e881f4c0675e6005189e27f6dc66e.py)、[Mistonia](../../../../scripts/materials/objects/4f/4fc21c05c05c97db5c08f106c654bee547cee3d5d13f91a9fea14819ace30daa.py) | 字符表/消息/choice/短信副源各自确认，旧输出有范围限制 |
| HuneX | [Starry Spring](../../../../scripts/materials/objects/1d/1db6cb8e3cac9e96c5595c637b0650afd9c258c8bc6885b519a9bee379f7c659.py)、[DYNAMIC CHORD](../../../../scripts/materials/objects/61/610f3da5d67ad0791059d9e612961c654e1b90eb3cfdd98024ece0ca030ddb5d.py)、[HLZS](../../../../scripts/materials/objects/cd/cdd88b0871678f1808631b5ae593dcc6f60b41ff4e0a5c6feed9ba0e00334235.py) | 外部HDLG与HESE对应；Starry历史尾缺及姓名未决不算全解 |
| SScn/7'scarlet | [sc7_extract](../../../../scripts/materials/objects/25/251782a87978acd8ed0b43fd978469a1ef967e9009351b552f0dd7a80c7e0de1.py) | 变换→gzip JSON→Positions/Buff，固定构建适配 |
| Konami GS | [GS1](../../../../scripts/materials/objects/e2/e2cfeaea8e3105a0ef05f577a7700efc1c5c8bb4b7296c02399188587ddd15cb.py)、[GS2](../../../../scripts/materials/objects/20/20fcca5a944de5f74c385c8d60d4945484b2c0a8beda8e8d448bcc71d7ed356e.py)、[GS3](../../../../scripts/materials/objects/33/33a745456f566279463435b5e23dfc531d9b1d6236846349b6ed081c1a18983e.py)、[GS4](../../../../scripts/materials/objects/25/25c01854d42614fea8817302b52a6c387023db153bdc11e2f4715a052f67f9ad.py) | offset-key池和series共享表风险，非通用二进制扫描 |
| AdvGame | [イヌワシ](../../../../scripts/materials/objects/38/3842b2cd615fc2e546ae7e2cb673dca38f61f170c337b82e15a44f4fd88c0796.py)、[少女首領](../../../../scripts/materials/objects/0f/0f565da70fc2518c0ab693d103d02d79c7af0462da3dbc030afd96221e5390a4.py) | 分发表、moji.tbl与branch范围，另立writer |
| LegacyGame/KAG | [喧嘩Double](../../../../scripts/materials/objects/66/66fe095c38550cbc507288332b23a1021d4c59dbea4a5500772dd5767b9cb96e.py)、[PSV 2nd](../../../../scripts/materials/objects/3f/3fb9e6fbb56d4fcaae218a01b151845ff104740d96acef0495dcbad2933a8fb6.py)、[神々](../../../../scripts/materials/objects/7b/7b06fb94e5eda01dff604e8b0ff750d25c0c601d0cca2f0f78ec3d5f2ab982a9.py)、[神凪](../../../../scripts/materials/objects/4f/4fef364451336dd97daea0a6d5b1f391729a85156079d9acf5ddc83d5319707f.py)、[Qoo.Ks](../../../../scripts/materials/objects/a0/a0ab84d00ff024d77fe6d4abfe4fe154169bb2ba4cbc9cdb752bdce3acf59ac1.py) | JSON/明文/不同encoding与屏幕契约不能混用 |
| AdvRun Lua/CSV | [PrincessCloset](../../../../scripts/materials/objects/d0/d0772bb3787312871f96d69b2add764d0c91c56d312a3427e55dad44a52b03ce.py)、[甘美](../../../../scripts/materials/objects/94/941e5d5e1b31c8d844d518b2b7ca147e0dc4b8371162b4317211018f768f50ca.py)、[魔性](../../../../scripts/materials/objects/94/9437e607761aec791a713f5f5863f34e33faade57da7ad6269c09f0391fe1685.py)、[誘惑](../../../../scripts/materials/objects/39/3956351385a1e9981ed42bdd407050c329a55845fc65546c7449da991c5cfc70.py) | raw split/两层JSON、26列表、注册范围与名字上限各自不同 |
| Vita LTE/dbin/TKG | [TYB](../../../../scripts/materials/objects/57/57c04f4d5a9d92981d8626061df2d6e3ec72531a1f6f2cabef03deb6f978d0ed.py)、[FAN](../../../../scripts/materials/objects/66/666f1b68a29989fc799407b7d8ba9c0e1489d033104ecd9a6ad2101627901e32.py)、[Heiligenstadt](../../../../scripts/materials/objects/a0/a0de46accd8099660572af507ab01234b21f52f27307e3d2dbf84163250fef03.py)、[Verite](../../../../scripts/materials/objects/da/dab92272f8fa39f4d33f62787a69bee782331970e96f5be94d65a25ff353d16d.py) | 脚本/索引/Mono-AOT配对独立，绝不以Unity版本统一处理 |

## 原生补丁与排错源码：可复用的具体做法

| 需求 | 现有源码链 | 先读的边界 |
|---|---|---|
| CSR完整重建与标签引用 | [悪役csr_native](../../../../scripts/materials/objects/6c/6cedbf9a0d83d2f3b82158ab11f204d98c28033949d98f68f4001b1a87d5aa7a.py) → [case](../cases/akuyaku-ns-20261205.md) | 只变文本/label-relative offsets；该版WIDTHS和源锁不能放宽 |
| Utage选择显示/隐式identity分离 | [builder](../../../../scripts/materials/objects/4d/4d997cadeaa97730eaec8d097a4b0d60a67e6e6b3b0228b451bce80b16ff6bfa.py) → [C#](../../../../scripts/materials/objects/40/40aeb1ff3c8d5de5756bf03391a0788547ac1fa527e2e2fed8618e6f4cecafeb.cs) → [CPU verifier](../../../../scripts/materials/objects/56/56f7883a98dc4a576365f115e304ca7a230ea41f593a1ee89d08a549f963454a.py) | 实际旧IL负控、原row回退、动态名/unknown passthrough；程序集不执行 |
| profile默认姓名最小修复 | [Crown default-name](../../../../scripts/materials/objects/db/db2be2c4c9ce7f620daf630d07f29c37f6046982e92a91d3a48193d847b106e4.py) | 只exact旧默认；不能普遍更新玩家save |
| 旧literal ID扩展中文池 | [神凪原生文本](../../../../scripts/materials/objects/8f/8f1eb88428699618acbaafd0dc2fc6affb98370e8be88fa9f9f5fa6338892b13.py) → [verify](../../../../scripts/materials/objects/77/77ac82ea2256d4023be7557484ee3606fcd8b690f8c146631eecd61976e04ef8.py) | matching metadata29 paired header,原索引与inverse；不是v39模板 |
| native slot未初始化/启动 | [KALEIDO init probe](../../../../scripts/materials/objects/a8/a8e2b138b53fb76fc7d60975cd1e7e52024d715e0a3a7921cff1ea10d2411201.py) | 实际初始化分支、cold/warm/reentry，GC/allocator stubs边界 |
| CMsg语音/回看路由 | [voice audit](../../../../scripts/materials/objects/8f/8f473d4935381339307867c8d6c71c84502d898f5c0e4d6ad26a5901745f29b9.py)、[native hooks](../../../../scripts/materials/objects/8c/8c19911591e339d506ef90d3e7ebe75f5d9ca5f6cdfeaf3f48f5f2b44b65b4d3.py) | 所有query/store/playback读者；原参数数量/actor sentinel/GC barriers |
| Addressables CRC/size/hash | [CRC audit](../../../../scripts/materials/objects/5e/5ea6dbc520a0472b649a8bbe04acd6e4daf43a9fe979ce80a5e873b52dc540e7.py)、[catalog writer](../../../../scripts/materials/objects/ac/ac2437433894e2f23ab289e59f1c1558273a3ddb80b550e56073b8322153863b.py) | 二进制catalog型/记录所有者/分解块CRC；Berezinski复用前逐字段确认 |
| Vita AOT/资源最终核对 | [MAIN verify](../../../../scripts/materials/objects/7b/7b4b796c25a7e0366c9dd7091c19953f3fc8937b7a9ce43ec598b1d6165bf387.py)、[FAN verify](../../../../scripts/materials/objects/89/89eef7c72158e7891388fc6533791b42a4848743f14166105829ac6e330137d6.py)、12月8日sources | 历史版本不同，最后用该次实际manifest/配对；不套旧64MiB纹理结论 |
| Alpha8受限动态边线shader | [TYB shader prototype](../../../../scripts/materials/objects/c8/c8b0ca5cc8d20798d00a3d786133cf4c500795f371163032bda3b0556434f873.py) | 专用native compiler/target shader与三层绑定，CPU近似非GPU实测 |

## 怎样从快照提取可复用能力

在新工作区按原目录结构复制**自己的**模块，先把输入/输出/源哈希、字体、旧稿和正式成品路径变成显式参数；不要先删掉 asserts 让它“跑起来”。从 parse/no-op/reopen/inverse开始验证，再逐项启用文本、字体、native-code、catalog及打包。把拒绝的版本、未知opcode、重复ID、越界stream当错误，而非fallback空串。

完整旧builder常包含过时状态、安装动作、被撤销候选及直接DB写入。先找主入口与所有写调用；只需要读者时提取纯函数，不将整个builder作为“只读工具”。部署/回收脚本不因已在skill内而获得新授权。
