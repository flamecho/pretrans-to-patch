# Unity Switch汉化：有效资源到最终安装

经验来自UNLOGICAL与CRAZY CHA!N，每个游戏/更新重新证明类名、布局配置、资源路径和格式。JSON读取失败、无假名漏项、滚动文字和后期字符变更见[补译与发布冻结](unity-late-text-and-release-freeze.md)；[Kamigami Unite](../cases/kamigami-unite-ns-20261206.md)的线性Alpha8和全部布局/地址限定该标题。

活动字体是动态Font.m_FontData而非TMP图集时读[内嵌字体回读](unity-embedded-font-readback.md)，外部预览/恢复TTF不证bundle已替换。旧位图CharacterRects、UInt8对齐/PPtr、物理行和同索引字面串见[旧字体与字面量池](unity-legacy-fonts-and-literal-pools.md)及[Kannagi案例](../cases/kannagi-ns-20261206.md)。Utage AdvImportBook、IL2CPP31/39、TMP3/Unity6000见[Utage流程](utage-unity-tmp-workflow.md)，其中Blackish House涉及命令缓存、实际语言、译库错位、同对象叠加编辑及全部原生字距分支。

## 主流程

1. 证明有效输入：记本体/更新/DLC身份及hash，验证实际RomFS/ExeFS。简单叠目录可能漏更新提供的文件/区段，构建和回读都用已证合成资源并保提取报告。
2. 盘实际读取者：对白、独立脚本、JSON UI、原生串、序列化组件和DLC分开。追语言选择启动及运行调用，看到日/中文表或静态名表不证使用；默认名初始化与动态宏独立追，文件/场景名不证文字显示。
3. 重复译行按上下文：用相邻行、同序列和源版本配候选，较大SQLite行号、短句重复或归一命中可来自别线/重录。按场景槽或对象字段记录所选译库行及原因，同原文异义可各决策。
4. 同步已证镜像：实例有ScenarioData.text、scriptText_Line、合并scriptText及独立TextAsset。先比完整脚本/精确行证明关系，再按序列化文件/pathID、场景/槽定位，编辑前断言基值/行范围，只改已证载体中目标跨度。BOM/终止/尾行/命令/分支/声音/点击页不变。UnityPy1.25.4用save_typetree(tree)再保存真实bundle并重开，save(asset)不是替代API，无关对象raw字节比较。
5. 按表面保排字：追模式切换、prefab覆盖及实际font/material，保点数、scale、bearing、基线、行距/几何，不全缩成一字号遮宽度。最终文字/动态名/fallback收字符集；静态图表与动态TTF/旧cache/fallback分别验。FontInfoData.CN不盖组件直接PPtr，局部缺字需追m_fontAsset或m_FontData.m_Font及external，必要只改该标签组件，排版保持，见[字体绑定](unity-settings-font-binding.md)。
6. 遵守纹理存储：字体能重读也可能Alpha8像素乱。实例目标Tegra块线性，候选却线性；保platform、format、m_PlatformBlob、m_IsPreProcessed、尺寸及stream关系。[Alpha8工具](../../../../scripts/switch_alpha8.py)只支持已证对齐单mip子集，其他拒绝。核每path/offset/length及独占不重叠范围，区外字节保持；替UnityPy stream reader保原flags。保存重开独立解码alpha/尺寸/朝向，比对象及无关流，用非对称测试检翻转，同一实现自往返不够。
7. 从出货译文排版：按[软换行发布](../../../soft-wrap-and-versioned-release.md)，用实际模式/最终度量，保护姓名/术语/词/宏/富文/成对标点。断点两侧上下文复核，分词可漏项目词。遵用户当前行数规则，保平铺译文/点击；旧源行配额不能否定后来允许合并软行。全量审计，披露逐项/抽样/原生自动折行范围。
8. 封包与安装分验：精确ZIP的CRC/清单/hash/文字镜像/字体。Eden读实际load_directory及版本loader规则；已证layout是load/<TitleID>/<Mod>/romfs和exefs/<完整Build ID>.ips，Atmosphère暂存路径不等安装路径。DLC Data ID及相对路径各验，有DLC/旧报告不证明今天本体已装。活动扫描树外暂存、移出旧同标题冲突、核集/hash并安装后逐TitleID核磁盘，无运行仍runtime_tested:false。

## 部分UI字形缺失的图集诊断

1. 取缺字/能显示邻字，定位真实标签、widget、字体材质，PPtr追到纹理。查控制器选择数组和直接TMP：正文可走Addressables，按钮/图表/预览可能静态副本，每组合核；sprite独立。
2. 用目标纹理格式及自底向上的glyph矩形，解精确安装/包内图，核码位→字符→glyph→atlas页→像素。其他字库完整表/非空PNG不证此链。改材质尺寸前比实际TMP mesh UV和shader关键词；基础face可由font asset归一UV，而bevel/underlay不同方式用_TextureWidth/Height。
3. 图集扩容时模拟按原序列化stream大小短读：取真实块线性前缀，仅模拟补零，以新尺寸解码再采同格。CRAZY CHA!N的4096×4096 Alpha8由16MiB到32MiB，16MiB前缀重现空标签、幸存字和半截字。支持修复方向，不证明运行时何处截读；尺寸不是平台极限。
4. 该故障优先保原纹理合同：将字形重排进原宽高，格式/blob/atlas页/path/offset/byte长不变，只改原extent。从完好带padding SDF格起，收空边并校bearing，墨迹位置、advance、距离场边保留。[TMP重排器](../../../../scripts/tmp_sdf_repack.py)只在此前提成立用；仍装不下时复核表面字符集或证明支持新策略，缩UI不修错流。
5. 从最终ZIP逐atlas/原extent独立解码，比目标alpha/代表几何以及间隙/区外全部字节。两atlas共resS要合并不交叉替换并核两者。保故障UI前后图，获准时测该屏及每种预览字体；某build确认不沿用后ZIP。

## 单独组件缺字

正文正常、局部方框时进入[字体绑定诊断](unity-settings-font-binding.md)，那里保留组件/owner、m_FileID→external→m_PathID、font/material、所有排版字段、目标字符链、窄PPtr修复及最终回读步骤。不存在合适字体再走批准字体流程，不能拿另一font cmap当该标签使用证明。

只读scripts/trace_unity_level_font_refs.py给level*与external线索，不判断活动场景/语言。复核错误数，重开最终包确认，参见[Le Mirage Mystique](../cases/le-mirage-mystique-ns-settings-font-20261204.md)，其ID/路径/字体不外推。

结项的来源台账、计分/对象路径图及验收放临时构建树外。回退ZIP须已查，或只留唯一回退文件。技能保方法/代码，发布hash、游戏脚本、偏移、原资源和完整译文台账留项目。见[已完成项目清理](../../../workflow.md#阶段与交付条件)。
