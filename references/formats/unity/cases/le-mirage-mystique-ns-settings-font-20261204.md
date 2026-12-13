# Le Mirage Mystique Switch：设置页字体引用修复

本例仅保留已记录的技术分析。本例有静态成品验证，没有代理游戏运行测试，runtime_tested保持false。

## 症状与实际原因

用户Eden截图表明正文换字库正常，设置说明仍缺简体字。继续翻标签不能修复：设置页TextMeshPro直接序列化引用一套小型日文字幕字库，正文经另一显示路径用别的字体。包里有替代字体或中文语言映射，不证明设置组件实际引用了它。

调查level7/level8相关组件，沿各自externals解析PPtr，比较FOT-TelopMinProN-D SDF字符表。旧资产仅178项，十字样本缺4字；包内已有批准替代SDF共10572 glyph，样本全覆盖。

## 受限修复与检查

两个设置说明组件改绑已有替代字体；27.08字号、400字重、style、自动字号、overflow及行距保持。各level序列化对象集合不变，只改一个目标TMP组件raw字节。

v1.0.8以验收v1.0.7为基线，CRC、重复成员、运行清单和封包回读通过，未改成员逐字节保持。设置组件从成品回读为新引用，原布局参数保持。用户验收不升级为代理游戏/模拟器通关。

静态追踪还确认scene_jp正文、名札、名字输入组件指向font_jp的10572 glyph汉化TMP face。这证明序列化映射和表，不证明新运行画面效果。

## 仅本作的身份

level7组件2149、level8组件2145；旧PPtr为{m_FileID:4,m_PathID:76}指sharedassets7.assets，新PPtr为{m_FileID:5,m_PathID:4461}指resources.assets。字体名、字数、摘要、Title ID及路径均只属于本版；换游戏/构建重新解析externals、活跃语言、组件和字体。

按[材料检索](../../../../scripts/materials/index.md)查找对应组件/字体引用的自制检查源码，先核对源版本与对象身份。原始游戏资产、完整字体、译库、模拟器镜像及用户补丁不随技能分发。
