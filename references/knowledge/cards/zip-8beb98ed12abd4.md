# Yamiiro

结构卡 `zip-8beb98ed12abd4` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： v1.1.0, v1.1.1.

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Validate the actual format variant with complete extents and decoder output; a failed heuristic or plausible string does not prove compression, encoding or support. Evidence line(s): 4.
- Match the active font and texture consumer before changing layout; preserve its geometry and verify glyph coverage against the current resource set. Evidence line(s): 15, 17, 19, 21, 23, 25, 27, 31, 33, 35, 37, 41, 43, 45, 47, 49, 51, 53, 55, 57, 61, 71, 75.
- Retain speaker roles and dynamic-name macro arguments separately from default-name reading substitutions; verify the current initialization and consumer paths. Evidence line(s): 29.
- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 59, 65, 69, 73, 77.
- Prefer the current typed record and consumer contract over extension, title-family or readable-string similarity; retain unresolved records and coverage evidence. Evidence line(s): 59, 65, 69, 73, 77.

## 已记录的结构观察

格式与编码词元：

- `RomFS` — fonts, input, structure, verification; 来源行 4.

## 证据边界

各类事实行计数： coverage=5, display=12, failure=2, fonts=32, input=5, names=7, structure=15, verification=37.

历史能力标签： runtime-explicitly-unverified, static-or-synthetic-only, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 未判定 | 当前报告没有足够肯定分类依据 | 不推断 | 文档 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

工具状态：此来源未建立可唯一选择的同源入口。按资源签名查询统一材料目录，不能按同名脚本从其它作品拼装依赖。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

