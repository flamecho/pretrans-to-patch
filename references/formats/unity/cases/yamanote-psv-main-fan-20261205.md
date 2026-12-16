# TOKYO Yamanote BOYS MAIN / FAN：当前状态与历史证据

## 当前基线：2026-12-08已验收的MAIN v0.2.6 / FAN v0.2.3

下文12月5日v0.2.2/v0.2.0是历史记录，不是当前最新。按12月8日结项核对：MAIN v0.2.6 SHA256 `a8e065e0ced26fc49789101b4fa5775d09aaa1cafa9c8d29edd598600a7f8bc3`、FAN v0.2.3 `dc8da9af9f07ddc318d15c1785310727f65830159822f688d0f37bba45f5e095`。文件仍标“待实机复测”，用户验收与GPU/PSV实测分开。

最终Alpha8/格式1、2048×4096、8MiB、14613字形，空默认名。字体墨迹与advance冻结，glyph透明外框扩大3px、atlas空白区放边界表，专用shader复用原lineColor/shadowColor，三层实现连续描边与右下1px柔投影近似。PSARC只resources.assets/resS变化，其他成员及压缩块相同；IL子集、ARM两基址/8对象组合、资源/ZIP回读通过。它不证明GPU、峰值内存或C2-2000-2存档问题已解决。

当前原生特效源码、[Alpha8通用条件](../details/unity-alpha8-runtime-effects.md)和本次完整进度保留构建顺序与未并入图片的范围。旧64MiB RGBA32只属于12月5日候选；原版曾被旧报告误记16MiB，后实际回读为8MiB。RGBA32→9号双通道32MiB是中途v0.2.3内存候选，不能与最终Alpha8版本混称。

## 以下为2026-12-05历史案例及后续补记


用户2026-12-05验收MAIN v0.2.2与FAN v0.2.0。以下限这些源版本和Vita3K app覆盖包，代理运行仍为false；验收不证明所有路线、模拟器版本、GPU或PSV/rePatch兼容。

## 历史验收包

两包仍在 `INPUT_PATH`：

| 作品 | 文件 | SHA-256 |
|---|---|---|
| MAIN | `TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.2_字库偏色修正_待复测_20261205.zip` | `265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a` |
| FAN | `TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.0_MAIN标准重制_待复测_20261205.zip` | `e29285b105104f02e0c0fecd6a0be31a4b2c6558151e19e6692713497b1ce9fb` |

文件名/字节含待复测照保，新验收旁记录取代其状态文字，不为改说明重建ZIP。每包恰替archive.psarc、Media/Managed/Assembly-CSharp.dll及配对Media/Modules/MonoAssembliesPSP2.suprx，无额外DLL助手、模拟器、EBOOT、整游戏、授权材料或安装器。

用户后来关于另一Vita3K卡住的反馈明确撤回为误解，不作为跨版本缺陷，也没有为已撤回反馈重做兼容。

## 共性与本作事实

通用检查读[PSV Mono/AOT与位图流程](../details/unity-psv-mono-aot-and-bitmap-fonts.md)。以下偏移、数量、编码、借用类、字体参数、大小、选择器和shader绑定仅本作。快照含旧/失败候选和安装硬路径，只供适配，不在新游戏或验收安装上直接运行。

## 原生文字与AOT配对

MAIN旧新增方法/DLL方案不能代替配对原生代码修改。最终保元数据/MVID和方法/类型布局，以精确IL位点选显示；长/共享串用已证存储，同步GOT、literal load、方法初始化清单及ABS32 addend，内部map/资源键和读音不改。

- MAIN计划2578字段，含483辞典/966字段、4名初始化；243323 ABS32两基址核。
- FAN原DLL摘要 `4f7d1038635fb3b289c3f365e3764871af5b169cf830eece5dbc81e011014a36`、MVID `f461c27f-0398-4385-ac54-2fae026d5892`，模块15 AOT image；按真名称/GUID选择Assembly-CSharp。GOT20526项、3043成品字段含1370辞典/4默认名，251200 ABS32/502400双基址重建通过。
- 两者在零静态外引用审计后借已废根Sqt.tips/tips_KEN的专用GOT：MAIN53、FAN66。FAN还用两块独占旧#US，检查token不重叠；不支持执行这些旧根表，也不泛化“未用类都安全”。
- FAN初固定分配器虽总空闲足，仍缺连续尾空间；输出前受保护重试只加入已证独占废分配。后移原规范串还须刷新索引映射。
- 默认名赋值使用String.Empty字段load，仅首次名赋值改千寻；姓/后续空赋值、玩家宏和旧存档不改。快照指令/字段偏移非模板。

成品原生SELF是源绑定C0明文/压缩容器，五段和嵌入/镜像ELF双视图经最终ZIP回读；不声称零售认证/实体机兼容。原缓存宽度和历史头像别名逻辑未由新助手重写，验收不能描述成已独立修复这些边缘。

## CRLF启动故障：观察与推断

MAIN真脚本UTF-16LE+BOM/CRLF，早重建把1046本变LF。原生BlockSearcher在注释后搜字面CRLF，另一读取器按UTF16字节长+4推进。提取工具CRCRLF或文本模式归一不是原TextAsset。

隔离比较33 IfDate/337命名块：原CRLF通过、交付LF失败、同中文字恢复CRLF后通过。144033冻结字段/控制/块键不变，171本原无尾换行仍保。

IL和日志支持反复初始化及遍历中修改List异常链，但没观察运行异常栈。该因果链标推断，不因后来验收追认已直接观察。修复保读取合同，不跳场景或禁集合检查。

## 历史批准字库、描边与颜色

两作当时使用同批准寒蝉全圆体v3.200 Regular像素/度量：14613字形、23px、填充加重0.125px、全角步进24、连续1px描边RGB68/68/68、原Font size22/行距44/像素scale0.1。控件尺寸仍各自原消费者，均限此例。

MAIN需3330固定字，FAN含托管字段需3418，缺字0；FAN保8206原输入映射，不承诺任意外Unicode姓名。

RGBA4444用户截图出现内红外青，CPU像素却灰；通道移位模拟可重现外观，没证明具体驱动/引擎边界。历史MAIN v0.2.2采用已证RGBA32、4096²/64MiB原像素，保填充/描边/alpha/度量；前一RGBA4444为32MiB，CPU解码身份不等于GPU或峰值内存。

FAN逐字节复用MAIN批准glyph矩形/真实RGBA，却保FAN原shader25 Sprites-Default2字节。去生成GpuProgramID后shader源同，但原生程序顺序不同，故不复制MAIN blob；成品字形和十字三向预览独立解码/摘要比较。

源字体/候选字重/许可/下载来源在共享fonts，特别TYB_MAIN_ChillRound_official_20261204、TYB_FAN_DISC_candidates_20261205。技能仅精简预览/元数据，不附完整字体/图集。

## 冻结文本、排版与封包

先句号/逗号，再其他合适标点，必要时自然短语；允许不齐，不为均衡拆词。>15触发评估，非统一列宽。省略号/破折号按上下文，姓名/内联事件/点击页不变。

- MAIN保1046 UTF-16LE/CRLF及冻结控制。
- FAN重排99701正文，重建1085脚本和1085 ALR；累积读取审98082原生页，溢出0，等待不清框；99342单行字段也适配新步进。
- FAN首累积测试发现21溢出页，虽逐记录都能放；减22记录可选软行后通过，未改页界/字号藏问题。
- FAN旧memory_dialogue假设16，经真对象名/配置链修为14；同族配置不足。
- 五条继承英文/结尾卡直接补译，一二行摘要按源语境修，各自记账再冻结。两辞典解释人工短语换行；托管修复不重做已证正文资源，按台账/摘要接续。
- 保135908 ALR和原12不可达锚/旗标。四长重复叹号串有明确续写例外，不推广一般行首标点。
- FAN当时PSARC仅改Media/resources.assets，另五成员及原压缩块不变。5710 Unity对象中3537非目标raw相同，2170脚本/索引及3字体/材质/纹理为目标。

最终ZIP检查白名单、CRC、完整清单/摘要、真字形/选择器/原生模块及隔离复制/成组恢复。验收安装、源、译库、备份和成品不清，图片和签名奖杯不改。译库自述未审机器翻译，rengong不使其人工。

## 长期资料与收尾

assets/cases/yamanote-psv-main-fan-20261205保：

- sources/main、sources/fan：精确历史读取器、构建、原生审计、字体/排版与成品验证，取代候选按原路径区分。
- evidence：精简回读、源锁及真实储存字形对比，acceptance.json分用户验收/代理测试。
- manifests/local_archive_index.json：哈希、旧位置、依赖和长期路径；回收后加实际凭证，不授权再清理。

全文、大原生/IL映射和语义审计在 `INPUT_PATH`压缩归档。保原PKG、译库、私有许可输入、共享字体/许可与有用SDK/工具。验证归档后只回收列明派生提取、候选、字体/纹理阶段、字节码缓存、副成品/回读和隔离恢复测试；不回滚安装或改已完成补丁。

## 2026-12-08 Alpha8描边/投影修订

用户2026-12-08验收MAIN v0.2.6、FAN v0.2.3，这是上述12月5日后的独立修订，不抹历史身份；未做GPU/运行测试，仍runtime_tested:false。

| 篇章 | 版本 | SHA-256 | 静态效果检查 |
|---|---:|---|---|
| MAIN / PCSG01048 | 0.2.6 | `a8e065e0ced26fc49789101b4fa5775d09aaa1cafa9c8d29edd598600a7f8bc3` | ZIP/清单通过；PSARC只改resources.assets/resS |
| FAN / PCSG01049 | 0.2.3 | `dc8da9af9f07ddc318d15c1785310727f65830159822f688d0f37bba45f5e095` | ZIP/清单通过；PSARC只改resources.assets/resS |

外纹理保Alpha8/format1、2048×4096、8,388,608字节，14,613glyph mask/步进全保。几何加三像素透明边，把有界glyph矩形表放已证未用texel；Font矩形映射和一个材质shader引用变，atlas Texture对象及其他既有Unity对象raw相同，不能说“字体对象/材质没变”。

Shader复用原每glyph lineColor/shadowColor层，加黑96/255 alpha、图集右下各一像素投影。普通文字CPU公式与批准目标接近但非逐像素一致；柔影是低采样GPU近似，最终外观要实际GPU验证。十字预览/CPU比较留evidence/revision-20261208。

配对托管/AOT改三方法CreateText、SetPosition、SetSortingOrder。静态覆盖层序、缺层组合、两人工基址、原颜色角色、未变X/Y/draw count及空默认名；不证明能启动、GPU、内存峰值或C2-2000-2存档问题已修。

精确阶段/构建/验证快照在sources/revision-20261208，保硬编码TitleID、路径、对象/Shader假设，不当新游戏构建器。精简结果/预览在evidence同修订目录，全文留 `INPUT_PATH`。案例不附游戏包、成品ZIP、完整图集、shader二进制、原程序或译库。
