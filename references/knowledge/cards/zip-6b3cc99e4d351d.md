# 雅恋月咏之梦

结构卡 `zip-6b3cc99e4d351d` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v1.4.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 已有输入 | PC 游戏目录含 320 个 MES 剧本、GRP 图像/字体/PCK、音乐与音效 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 7 |
| PC | 为已汉化 PC 数据，320 个剧本及六个字体与已验收 PC v1.4 资源逐项哈希一致 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 9 |
| VOICE.DAT | 按需读取、zlib+定点变换及音频线程接入 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 33 |
| bank3 | 按原脚本设置模式/热键及淡出音乐，停0x9e1的0x0d(2,0) | 来源未说明 | 0x9e1, 0x0d | 历史静态声明；当前输入未复验 | 165, 173 |
| 0x418c10 | 为完成事件，Esc/小键盘0及右键抬起设置中止标记 | 来源未说明 | 0x418c10 | 历史静态声明；当前输入未复验 | 193 |
| 首次/已有设置×自然完成/显式跳过共4条真实START顺序链，0x39保持等待，完成后执行另一1000ms等待，均明确停0xa06的bank99/25 | 0未支持写入 | 4条 | 0x39, 0xa06 | 报告给出显示/等待用途；须匹配当前处理函数 | 207 |
| bank99 | 不能将它随意实现为存储变量 | 来源未说明 | 0x41fae0 | ordering/interpretation constraint reported | 217 |
| 0x2e | 是替换当前脚本，不是普通函数调用 | 来源未说明 | 0x2e | ordering/interpretation constraint reported | 219 |
| 执行main的热键/文本速度恢复及0x0f清变量，明确停main | 0x13的bank99/242跳过状态写入 | 来源未说明 | 0x0f, 0x13 | 历史静态声明；当前输入未复验 | 233, 249 |
| r16 | 为audio-r16-complete-run.log，失败现场保留 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 263 |
| 默认main的0x21使gate | 报告中的初始化/默认值： 1 | 900b | 0x21, 0x432 | ordering/interpretation constraint reported | 283 |
| 首次/已有设置×影片完成/跳过四条原START链进入main，通过标题BGM25、背景逐帧淡入和0x26樱花初始化，默认分支停main | 0x432的0x3c，标题按钮未执行 | 来源未说明 | 0x26, 0x432, 0x3c | 历史静态声明；当前输入未复验 | 289 |
| native | 不能补零冒充原版存档 | 来源未说明 | 尚未独立确定 | field meaning unresolved; ordering/interpretation constraint reported | 577 |
| 自动存档尚未接入，以下原生边界与r24相同 | 八条真实START链保留逐帧标题菜单/捕获/淡出/闲置影片返回和47帧碎裂回归 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 603 |
| 0x2c2 | 不能用0x2c2旧捕获冒充0x2cf自动存档 | 来源未说明 | 0x2c2, 0x2cf | ordering/interpretation constraint reported | 611 |
| 0x41f330 | 是从0x468f6c句柄复制内存图像，并非普通资源文件 | 来源未说明 | 0x41f330, 0x468f6c | 历史静态声明；当前输入未复验 | 653 |
| ARM | 按钮计数/满容量/分配故障及独立格式和序章检查 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 733 |
| 代码复核新增事件内完成语义 | 0x1a/0x16回调尚未更新last_opcode，专用capture_event保存即将完成指令且不消费标签 | 来源未说明 | 0x1a, 0x16 | 历史静态声明；当前输入未复验 | 805 |
| poll | 按依赖逐级确认，首次错误持续保留，poll/frame/start在故障后拒绝 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 979 |
| final1 | 为-253，已修正并保留现场 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 1239 |
| VM | 为MES和六字体建立完整根核验后的私有消费缓冲，VM/绘字直接使用该缓冲，避免核验后重新打开 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 1305 |
| 继续r78 PCK真实消费者 | 认证索引/单成员后交同一私有CRX压缩缓冲，不分配整个PCK，不触碰生产 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 1377 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Prefer the current typed record and consumer contract over extension, title-family or readable-string similarity; retain unresolved records and coverage evidence. Evidence line(s): 43, 53, 55, 157, 159, 167, 183, 205, 211, 227, 251, 259, 261, 279, 301, 303, 305, 313, 315, 329, 339, 345, 361, 377, 413, 453, 489, 499, 501, 509, 549, 551, 559, 591, 655, 793, 823, 879, 899, 903, 1009, 1137, 1143, 1147, 1149, 1153, 1163, 1307, 1309, 1311, 1313.
- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 51, 155, 165, 173, 187, 297, 299, 305, 313, 345, 483, 487, 489, 499, 549, 791, 793, 797, 799, 809, 813, 819, 851.
- Consult the matching prior format evidence before repeating exploratory work; recheck its source revision and consumer assumptions. Evidence line(s): 129, 657, 687, 689, 789, 873, 1159, 1161, 1167, 1169, 1185, 1187, 1213, 1215, 1259, 1261, 1263, 1265, 1301.
- Match the active font and texture consumer before changing layout; preserve its geometry and verify glyph coverage against the current resource set. Evidence line(s): 213, 283, 299, 305, 313, 399, 401, 417, 461, 475, 513, 565, 623, 657, 687, 789, 873, 877, 1023, 1159, 1161, 1167, 1169, 1185, 1187, 1213, 1215, 1259, 1261, 1263, 1265, 1309, 1311, 1313, 1315.
- Resolve header variants and coordinate bases from the current binary before applying offsets; compressed-file positions and loaded-module positions require separate mappings. Evidence line(s): 401, 591, 859, 865, 875, 1025, 1277.
- Validate the actual format variant with complete extents and decoder output; a failed heuristic or plausible string does not prove compression, encoding or support. Evidence line(s): 663, 685, 1271, 1273, 1275, 1277, 1279, 1281, 1301, 1379, 1383.
- Retain speaker roles and dynamic-name macro arguments separately from default-name reading substitutions; verify the current initialization and consumer paths. Evidence line(s): 791, 793, 797, 809, 819, 847, 1335.
- Use original byte and command provenance to classify punctuation anomalies; keep editorial repairs separate from lossless source records. Evidence line(s): 1317.

## 已记录的结构观察

资源标识：

- `vitasdk-install.json` — coverage, structure; 来源行 13.
- `archive-audit.json` — input, structure; 来源行 27, 29.
- `names.dat` — failure, fonts, structure, verification; 来源行 129, 1309, 1311.
- `unit-store-r25-final.bin` — failure, input, verification; 来源行 613.
- `save-resource-plan-r26.json` — coverage, display, structure; 来源行 653.
- `composite-validation-r48-final1.json` — input, verification; 来源行 1049.
- `preservation-r51.json` — input, verification; 来源行 1083.
- `miyako_vm.h` — failure; 来源行 1433.

格式与编码词元：

- `zlib` — failure, fonts, input, structure, verification; 来源行 9, 15, 33, 311, 327, 337, 359, 379, 415, 459, 511, 563, 667, 673, 679, 1325, 1329, 1331, 1333.
- `ELF` — failure, input, structure, verification; 来源行 15, 103, 107, 143, 1015.
- `CP932` — failure, structure, verification; 来源行 15.
- `PE` — coverage, failure, input, structure, verification; 来源行 85, 163, 165, 173, 323, 325, 331, 335, 343, 357, 373, 411, 455, 507, 561.

## 证据边界

各类事实行计数： coverage=147, display=36, failure=332, fonts=69, input=276, names=37, structure=375, verification=425.

历史能力标签： runtime-explicitly-unverified, static-or-synthetic-only, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 压缩/变换 | zlib / DEFLATE | 报告声明 | `section-1` / 9 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

工具状态：此来源未建立可唯一选择的同源入口。按资源签名查询统一材料目录，不能按同名脚本从其它作品拼装依赖。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

