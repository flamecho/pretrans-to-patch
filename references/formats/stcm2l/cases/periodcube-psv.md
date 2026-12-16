# Period Cube PSV：已确认静态案例

记录于2026年12月2日。ピリオドキューブ～鳥籠のアマデウス～，PCSG00853，01.00，JP0031-PCSG00853_00-PERIODCUBE000000，原生PSV rePatch覆盖。这些是案例参数，不作他作默认。

## 成品身份与限制

- ZIP `PCSG00853_ピリオドキューブ_简体中文补丁_v0.1.0_静态验收版.zip`，15895369B，SHA256 `004070ac2b6f6aae8a167f043f64f21384a30534cde5d33e29b520dbbf2cc567`。
- 2026年12月2日18:20:40 +08:00记PASS_STATIC_ONLY、runtime_tested:false、bootability_verified:false。
- 成品由用户管理，清理不搜索/还原/重建；旧交付和工作路径仅历史元数据，不是重建指令。
- 运行成员严格为rePatch/PCSG00853/data/SYSTEM.cpk、data/STORY.cpk及eboot.bin；说明/许可/来源在子树外，不附整游戏、密钥、SQLite、安装器或self_auth。
- 未测FSELF加载/权限/rePatch优先及屏显，未启游戏/模拟器/硬件。图片排除，源译文是未校对机译，不是人工精修版。

## 已证合同

| 项目 | 本例确认值 |
|---|---|
| 剧本 | 四u32 STCM2L，88文件、269094命令、525884引用 |
| 显示目标 | 65532脚本字段、27725正文分支组、11系统/数据表 |
| 控制 | 462正文名宏、446正文词条标记，已查控制/printf问题零 |
| 默认名 | 三初始化为花宫/和叶/和叶，动态替换保留 |
| 辞典 | 93行，col4词头、col8可见读音、col12释义；读音改短拼音 |
| 正文 | 600×120，font slot1，render35，字距-5/-4；font40/50名义值给24.5px advance |
| 正文结果 | 每自定义名字段五字压力，最大592.2px、三行；11条宽度所迫额外软行，其余源数量保留 |
| 辞典释义 | 500×256，size36，字距-2/-6，最大494.64px，保留原显式行数，最多七行 |
| 词头/读音 | size48/24，检查宽500 |
| 字体 | adv Medium栅格38/基线38/bold0.5/stroke0.75；sys Regular27/30/0.25/0.5，原生名义度量保留 |
| 字形 | adv8854/sys8838，各增933；最终必需4700，每字体4633非ASCII原生查询 |
| 预览 | 天地世界光明永遠約束，实际FFU回读，小样与全量record相同 |
| 容器 | SYSTEM28成员改13，STORY88改86，116解压项全查，未改压缩字节保留 |
| EBOOT显示串 | ELF偏移0x1a6e28，容量20B，セーブデータ改存档数据并保留原尾空格 |
| EBOOT封装 | C0明文/压缩原生FSELF，原五段槽保留，完整解码ELF仅归属显示串变化 |

仅供本例消费者地址：正文0x8102daf0→0x81009840，辞典读音0x8101d99c，UTF-8初始化/解码/查询0x810b1546/0x810b1f6a/0x810b25fc。不得在其他程序直接调用。

## 输入及最终资源摘要

| 身份 | SHA-256 |
|---|---|
| 源PKG，2871288048字节 | `d3831d013cc9fe3fda31059e121ee1d6e022026de31339b3741f6d942e718895` |
| 译库ZIP，20261027 | `17d49b162c403302aad704af94b49f1827510cd29b4e90e2b390eb7f1b7b5d1e` |
| SQLite | `dddbbb2210d021490f932602c0b4da411a3a0ffeebe80af3cd9c68bdb6498ecc` |
| 原SYSTEM | `c6db45727dadb89081f52968fbb22c0c7fb8276c5accc32da10b6b860cc21d15` |
| 原STORY | `428275efa1051d5ad1f733834c6847cb058ffecf2e5be32077cf4842bf3b384b` |
| 最终SYSTEM | `922e94ebef9e0fd637deff266ace00193cdd2b0d1b2768e474dd279424f3dddd` |
| 最终STORY | `c7a9f6d7085d9f9a9df03956a82722bf9d5b9764036b4a3d59238c1caa3cc07c` |
| adv FFU | `56af9d591541efbc4e6e3d815cd4ee8916690ebf9e338d798a9f1f73600108cf` |
| sys FFU | `3befed3b2fda3f16bbf7d33c72bc996326dfecea09db3cd5c0730e8262e09930` |
| 最终FSELF | `6cce8748ece03fbceb8dabf1066c6b9941e6634034655d921ac4d5f14650ac43` |
| 原解码ELF | `a19cf64bc87a99d7678e397899896a554c8f4ba28a6d85951202c1e5a66267a8` |
| 最终解码ELF | `6c7f614d6b6833552b05403ca7d966f9f64a9b1a457bbeca6345ea672b26c5b0` |

原译库通知将machineTrans.rengong称未校对DeepSeek-V4.1-Flash。缺失系统/词条、五处正文差异、143教程及最终英文标签由当前模型直接补，无其他翻译API；发布携带其许可与字体OFL。

## 应保留的排除判定

dbListChara为.CL3路径，dbDataChara col0是查询键、col4..44是可见资料。dbListBonus col16及部分角色参数为键，301/302分派不同消费者且含状态ID/键，不能凭外观翻译。程序内メール受信、プレゼント、ポヨポヨルート也是旗标键；旧未引用池日文保留。

首个修改后加密SELF因旧认证失效否决。旧self2elf也不接受C0及非单调PT_LOOS，按真实头重建五段后完整ELF相等；两结论都不证明可启动。

最终ZIP24成员CRC/路径/碰撞、23清单hash、全部脚本/表/字库、完整FSELF及隔离复制/禁用/还原均通过，原hash保留。新标题用[可复用说明](../details/stcm2l-psv-localization.md)，不直接用旧工作树脚本。

## 后续独立字体修订

2026年12月3日用户提供另一个v1.0.0包，路径app/PCSG00853/data且无EBOOT。两CPK摘要与上表相同，但包身份、路径和程序成员不同。验收v1.0.1字体版以用户新包为基线，不是本历史v0.1.0。见[字体修订案例](periodcube-font-revision.md)，不可向新包重新加入旧rePatch/EBOOT或重建旧成品。
