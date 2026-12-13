# SRXRev

结构卡 `831bdb5bcefb7c` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 对本机原生 PVF 库进行只读解析 | 系统样式表起点对应文件偏移 0xE8B0，每项 0xD8，文件名在每项 +0x90 | 来源未说明 | 0xE8B0, 0xD8, +0x90 | 历史静态声明；当前输入未复验 | 9 |
| SCE | 为 SCE Matisse JPN / SCEMatisseJPNPro-M，明朝体 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 10 |
| 对应证据 | 原字体调用证据.json | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 14 |
| 来源记录 | 中文字体来源.json | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 26 |
| CPU | 是实际字体轮廓的静态 CPU 栅格预览，不是游戏截图 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 35 |
| 用户确认后继续 | 完成可见界面的补译及匹配审查，冻结译文 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 46 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 3.
- Match the active font and texture consumer before changing layout; preserve its geometry and verify glyph coverage against the current resource set. Evidence line(s): 3.

## 已记录的结构观察

## 证据边界

各类事实行计数： coverage=5, display=1, failure=4, fonts=20, input=2, names=3, structure=4, verification=9.

历史能力标签： runtime-explicitly-unverified, failure-or-partial, static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

本来源提供项目或维护证据，尚无可归一的二进制格式关系。收录用于对账，不据此发明新方言合同。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 剧情子系统 | Pndr / LukPlus 的 Lua 剧情层 | 报告声明 | `section-5` / 7 |
| 脚本/字库/数据格式 | Lua 字节码/源代码 | 报告声明 | `section-5` / 7 |
| 脚本/字库/数据格式 | PVF 字体 | 报告声明 | `section-5` / 9 |
| 脚本/字库/数据格式 | PVF 字体 | 报告声明 | `section-28` / 32 |
| 脚本/字库/数据格式 | PVF 字体 | 推测/未证 | `section-28` / 35 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

工具状态：此来源未建立可唯一选择的同源入口。按资源签名查询统一材料目录，不能按同名脚本从其它作品拼装依赖。

按已确认资源层选择主册：[lua-pndr.md](../../formats/lua-pndr.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

