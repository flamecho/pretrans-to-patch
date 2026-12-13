# Unity TMP/SDF标点度量与软换行修订

字体已正常渲染但点/线位置、圆点形态或二次自动折行错误时用，是有条件度量修复，不是全烘焙或换批准face的理由。

## 锁定成品并证明缺陷

- 核用户当前ZIP和暂存全部运行成员清单，类似目录可不完整或早于最终README/catalog。
- 断线后恢复最新要求/实际产物，计划或长思考不证已写构建，从最近完整hash验证阶段继续。
- 图集、metric quad宽高/bearing、advance、点数、face scale、tracking和行距分开。quad变大而advance不变改变墨迹空隙不改pen，完整修订前两者复核。
- 新截图否定相应旧验收结论，旧包保历史，准确记缺陷/修订。

## 真实字形到图集

字体按序列化文件身份和pathID，不只数字。码位→character→glyph ID→atlas页→Texture2D→精确stream范围。非零PPtr fileID按owner外表解，图集可外包。要求唯一已证owner、预期序列名/ID/hash，旧清单只线索；避免合环境污染对象集可独立载外图。

测墨迹先解平台方向/存储，glyph通常底向上而数组顶向下。SDF轮廓/极性/采样通道按本字库shader，不设通用阈值/alpha。只修metric不重烘焙完好图。

## 显式选择的符号校准

矩形像素中心质心fx=(mean(x)+0.5)/rect_width、fy=(mean(y)+0.5)/rect_height；笔基线、y向下时：

```text
ink_x = bearing_x + fx * metric_width
ink_y = -bearing_y + fy * metric_height
```

明确要求中点/长破折号修正时，与同face汉字比，水平可advance/2、垂直可共汉字墨迹中心，仅改必需bearing。不是全字符垂直居中，逗号、低句号、角括号、附标位置不同，共基线及其他字保持。

已证圆句号被拉伸时看采样墨迹宽高比而不只glyph矩形；若ink_aspect=ink_bbox_w/ink_bbox_h，可选quad修正：

```text
new_width = metric_height * rect_width / rect_height / ink_aspect
new_bearing_x = old_bearing_x + fx * (old_width - new_width)
```

保墨迹中心/高度/基线/advance，不适合本来椭圆或字体外shader拉伸。重查轮廓、边、裁切及实际缩放观感。

scripts/_lib/tmp_sdf_metrics.py只算数据，要求顶向下8bit、声明contour/polarity，不解Unity、不写文件、不替你判字符。test_tmp_sdf_metrics.py无资源测质心/舍入/位置推进保持/可选对齐/畸形；序列化metric按float32比。

## 原生序列化保持

定长metric修改可通过归一原tree与目标tree定位float，但字节应写**原raw对象**且断言旧span。即使无修改保存，序列化器也可规范无关未知字节。仅布局/长/对齐已证稳定时有效，尺寸变或映射歧义拒绝，不硬套offset。

重开资源，字符/glyph ID、atlas指针、UV、advance和非目标不变，将改float回旧字节须恢复原对象完整。stream纹理独立比，共图集不同face各自校准。

## 全部当前显示面测量

- 旧换行报告只列曾改行，扫描出货全部范围，否则以前单行长串会漏。
- 查实际组件及运行/用户字号，不只默认；同消息normal/auto可宽/点数/tracking不同。
- 样式从本作style sheet解，小/大样式可不改base size却改宽。标签原位、跨软行状态保持，未审混样式报错不静默剥；样式误报与真溢出分记。
- 宏在源中原子，仅测量展开，保offset并说明测试名。默认名过不证明任意自定义。
- 按用户/宽度标点优先、确需才短语，不用被否决均衡。先人工看自动失败再缩字或造点击页。
- 原样长停顿可超普通预算，若必须保持则精确选择器/文本hash例外，不能称测量适配或豁免全部标点串。

## 最终包及结项

后续启动/声音/名札修复冻结验收字体、无关metric/图集。指针/键bug不证需改字体。图集增长若独立可疑，盘格式/尺寸/mip/外stream归属及可同时驻留集合；全bundle声明字节不是峰值，重复副本尤其如此。证限制或分配失败才改size，内存疑点留独立未解。

逻辑修复引内部tag时，运输串与实际入TMP串分开。内部delimiter/PUA不因脚本存在就进字库需求，要在选择/回看等全部通路证消费并量可见文。漏标记先属适配错误。纯逻辑应保字库字节，不能新证改atlas/scale/标点/宽。

读最终ZIP，脚本从已证基线及精确字段构整预期tree，和无关对象raw分别比。仅移批准LF应恢复同译文/宏/演员键/分支/选择/声音/页点击。

Addressables按真实格式算法重算CRC/size/catalog hash，所有交付bundle验证，不只字体。ZIP hash不证catalog。Eden/Atmosphère路径另选对应loader规则。

验收绑交付hash，构建者运行另记；接受只授权相应结项，不编造启动/截图/未见版本。回收前独有计划/清单/审计存持久归档，比验收包与冗余树，更新恢复索引，历史快照路径标过期。[sins of KALEIDO](../cases/sins-of-kaleido-ns-20261205.md)保具体尺寸/face数/轮廓/倍数/ID/loader/例外，均不默认。
