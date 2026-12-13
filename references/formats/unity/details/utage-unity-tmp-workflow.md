# Utage/Unity/TMP：按实证制作补丁

用于序列化AdvImportBook、语言表、IL2CPP显示字面量及TMP字库。来自Blackish House两修订，相关标题Unity世代、元数据、ID、宏大小写和名字键均不同，下面无地址/字体ID/尺寸可作他作默认。

Mono构建改DLL或查选择/默认名时另读[显示与保存状态](unity-mono-display-and-state.md)，[Crownbearer](../cases/crownbearer-pc-20261207.md)补托管静态验证、隐式选择/赋值回退及TMP稀疏追加，但方法ID/字体/UI不推广。

## 有效输入与格式

- XCI沿root HFS0名为secure项，不能取前N MB最大的HFS0，固件更新分区可能更大。核分区、选CNMT/Program hash及有效BKTR/IVFC；旧报告“更新无文本变化”不证assets/metadata/catalog/纹理没变。
- 真实Unity/IL2CPP版本先记：一作Unity2022/TMP3/metadata31，另一Unity6000/metadata39。31为256B配对头及length/offset，39为380B三元头与n+1偏移数组。段数、原生读取、offset和非字面量表都查，版本整数不足。
- 场景、配置网格、本地化TextAsset、程序串、Addressables独盘，全部bundle元数据查。图像切片组件确认类/字段才排；日文正则零不等覆盖。

## Utage网格完整读取与写回

1. 整AdvImportBook包括每sheet展开命令cache，不丢未知尾。已证StringGrid.text_length为**全部格含表头的UTF-16码元和**，不是byte offset或正文数量。
2. file/pathID/sheet/物理row/column选格并断原值，索引/flag/命令/资源ID/声音/cache/点击页保留。一作空cache不允许忽略另一作非空cache。
3. 追LanguageManager启动/模式，Text/Japanese相同可为镜像，English可含Input控制值，仅改已证消费者/镜像，其他列精确保。
4. 章节/配置尾可与剧情book不同，一修订要四字节尾另一精确EOF；不把book或兄弟尾规则套无关类。
5. [_lib/utage_book.py](../../../../scripts/_lib/utage_book.py)仅有界序列化；patch_cells(raw,{(sheet,row,column):(source,target)})证明逆字节、cache跨度保持、重算UTF-16和，不判断可见/可译。

UnityPy同对象多编辑必须读当前内存，如bytes(obj.data) if obj.data is not None else obj.get_raw_data()。已见get_raw_data在set_raw_data后仍取原后备，后改字体指针把先译标签悄然覆盖；保存独立重开验证合并结果，内存账不够。

IL2CPP [_lib/il2cpp_literals.py](../../../../scripts/_lib/il2cpp_literals.py)显式已证schema，保ID/占位合同和全部非literal表，仅改UTF-8、长度/offset及按原对齐移后段。拒其他布局且每改断原文字；原生地址图留标题审计。

## 译库与名字

- 先读说明/许可再称人工，rengong和唯一精确源也可能未校对机译。
- 已知空白/全角空格/默认名差只提候选，查邻接及含义。连续日文键精确也可能中文整体错一行；按稳定源/真实译库ID修，夹杂正确行保持，缺最后译直接补不借后续无关句。
- 冻结账含源、译库/原匹配ID、宏和来源，措辞修正与软行例外分开。软行要求平铺富文同；改措辞要前后/原因并新查字符。
- 宏拼法精确且标题化，Name/name曾不同；默认、存档自定义、reset、各字段字符/编码字节限分别追。
- 可见名字也可能本地化/资源键，一作NameText经Localize.csv选宏，译键坏动态名；另一作无此合同。已证字面名札译，键保持。
- 检截断、简繁混、性别/称谓、主语缺失/倒置及形近误字，伪装/身份悬念看源上下文后才批量改敬称，自动异常不证全人工逐句校对。

## 字库、实际预览及advance

- 原字体真实SDF/位图/fallback与**写后重开**候选atlas生成样本，保各表面点数/基线/材质色/边/bold/几何。游戏外十个TTF字不够，批准绑定实样；后构建遵已批准，不重开确认。
- 稀疏主/回退、TMP_Settings、动态源TTF、材质和旧UGUI各盘，换正文会漏起名/系统。
- 保FaceInfo/bearing/advance，明确修复才动。动态名还要源face覆盖，剧情/UI/ruby最后修改重收字符；旧烘焙数量只是历史。
- 保合法name，派生改内名只改目标name ID，轮廓/布局表不变，仅head必要checksum。
- 保纹理格式、Switch块线性、stream及fallback。稀疏辅助符号可收零边/校bearing而保SDF边，不缩glyph；独立解实际保存图并逐字像素比。

TMP公式须追完整原生分支。已证TMP3 UGUI正交路径：

```text
advance = glyphAdvance * currentSize / pointSize * faceScale
        + (characterSpacing + normalSpacingOffset + activeBoldSpacing)
          * baseSize * .01
        + currentCSpacing
```

相邻非正交路径额外乘.1，仅读那里误提.001。查实际组件bool/运行覆盖。size=+n用baseSize+n，字形用current但字距仍base；材质bold不启FontStyles.Bold/附字距，选择自有size/style及负字距。这些是实测例，不作全TMP版本规则。

该标题ruby固定12点prefab，mesh另横缩放但扩展比raw TMP preferredWidth；正文ruby宽时可加cSpacing。不假设ruby半正文，也不按mesh scale缩阈值。emphasis/cspace/size连状态追，局部advance比局部rect，祖先变换常同时缩两者，不重复施加。

## 复核、冻结、封包与结项

- 用户仅允许原显式软行时，原单行不加新行，仅在已证处用原生折行；适用记录保源行数/页，标点/完整短语择优。
- 分词提候选，按稳定选择器逐审短语，标点另抽样，每富文模式/窗口覆盖。审行数与断点数分开；人工/措辞改后重算，旧规划宽不代表出货。
- 公式变时按选择器/精确文字保旧决策，重排/比实际差再审锁证，报告hash变不必否定未变批准断点。
- 构建前冻文字/排版/UI/字体/源hash，验证器写独立报告不覆盖冻结字体批准。晚措辞、来源/许可及最终覆盖入发布来源。
- 重开保存文件和ZIP，比非目标raw、引用/cache/宏/全部语言列/布局尾及解码字体。重核支持原文件，再隔离精确覆盖/还原，未运行仍false。
- 技能留方法/工具，标题持久归档留紧凑身份、最终账、修正、脚本和验收。归档hash过后回收重生原资源/候选/字格/回读树，用户说无需还原则记用户管理身份，不搜索重建。
