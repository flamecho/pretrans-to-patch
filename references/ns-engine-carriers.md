# Switch视觉小说/文字冒险：载体初步定位

本页只作初查地图，来源跨十余补丁项目和27作品批次。引擎标签或兄弟作品不证明二进制兼容，厂商、容器、剧情系统与编码分别判。

| 观察到的证据 | 候选层级 | 下一步 |
|---|---|---|
| CRI CPK加STCM2L记录 | 归档与编译脚本/表 | 从读者及引用确定opcode；KLAP与SympathyKiss同build串仍有结构差异 |
| SCRIPT.PAK、PARAM.PAK、24 03型记录 | 自定义目录/字符串池 | 核目录/记录边界和脚本引用，元数据及字体另盘点 |
| allscr.mrg / script_text.mrg | Ogre系容器/脚本 | 核编码、内联或外部文本表；不与HESL/HDLG混用 |
| Unity Script中的.h命令 | 自定义剧情DSL | 分命令/字符串，查各命令族与实际场景消费者 |
| Bundle内.kaiso | Unity剧情资源 | 核UTF-16LE/BOM、资源表、Bundle版本及记录身份 |
| UTXT与chartable | 自定义字表文本 | 翻译前查码表/容量，不当普通UTF-8 |
| Utage .book | 剧情表/命令 | 保留语法、话者、row ID及封装 |
| Naninovel CMsg/序列化文字 | 剧情系统或自定义消息 | 找实际显示字段，部分自定义命令正文在前置注释/字段 |
| .nx.bea含SCNE/zstd | Bezel候选 | 核段闭合/解压池，DLC剧情可能在合并更新中 |
| .nxonnx32.bea、索引SCB/Lua、BFFNT | Bezel/Voltage方言候选 | 核语言/版本selector与逻辑索引；追加池可留未引用日文，见[索引脚本/字体](formats/bezel/details/indexed-scb-and-native-font-checks.md) |
| MEMFS与明文脚本 | 容器/文本TAT候选 | 追加载及KW等handler，不把厂商Vridge当格式 |
| HESL与外部HDLG | 独立脚本/文本链接 | 与Ogre分型，先恢复外部引用 |
| sn.bin、压缩表、未知CPK成员 | 自定义脚本待判 | 查签名/同版本记录，用结构不变量验证解码 |

## 判型顺序

1. 盘点本体/更新和目录，原输入取摘要。
2. 查同作品或相关格式的报告及extract/build/verify工具。
3. 由头、记录边界、一个原串及其引用确认候选，不以可读性决定格式。
4. 追运行时读者，判断池是正文、元数据、辞典还是遗留数据。
5. 小样本覆盖命令、姓名、空串、多字节及末记录。
6. 再选/适配写者，重解析输出并比较无关数据。

## 更新与DLC

按Title ID/CNMT及内容摘要配本体/更新/DLC。更新可能改目录、偏移和存储层，不能用本体RomFS表描述BKTR。BKTR差分与整层压缩RomFS分开，读者支持确切section；官方更新解不开时保留失败，换授权来源须符合用户范围。

DLC可能只是解锁旗标，剧情在本体/更新；先查引用和合并资源再说空或缺失。包小或通用提取失败不证明无新文字，核确切NCA section、目录和变化成员。
