# PANDORA

结构卡 `8a41e0bdb0e5de` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 0x00 | 内容: magic "UNI2" | 来源未说明 | 0x00 | 历史静态声明；当前输入未复验 | 27 |
| 0x04 | 内容: 0x00010000（数据区起始） | 来源未说明 | 0x04, 0x00010000 | 历史静态声明；当前输入未复验 | 28 |
| 0x08 | 内容: 子文件数 = 130 | 来源未说明 | 0x08 | 历史静态声明；当前输入未复验 | 29 |
| 0x0c | 内容: 1（FAT 起始簇） | 来源未说明 | 0x0c | 历史静态声明；当前输入未复验 | 30 |
| 0x10 | 内容: 3 | 来源未说明 | 0x10 | 历史静态声明；当前输入未复验 | 31 |
| 0x810 起 | 内容: FAT，每条 16 B：[FileID][startCluster][sizeClusters][sizeBytes]（130 条，到 0x1030 止） | 16 B, 130 条 | 0x810, 0x1030 | 历史静态声明；当前输入未复验 | 32 |
| 子文件绝对偏移 | startCluster × 0x800 | 来源未说明 | 0x800 | 历史静态声明；当前输入未复验 | 34 |
| opcode | schema: 代码段 = 一串 opcode，每条 = [u32 size][payload(size-4)] | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 46 |
| opcode 内文本记录 | payload = [addr][c1][c2]…[0][len/4][1][len][cp932 text][pad] | cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 48 |
| [0][cmd][flag] 三字段 12 B opcode | 换行/新框标记 | 12 B | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 50 |
| exports_offset 不是代码链终点 | 实测 118 个文件在它之后仍连续是合法 opcode | 来源未说明 | 尚未独立确定 | title/build-specific observed value; ordering/interpretation constraint reported | 51 |
| fstart | 不能 < fstart + exports_offset 就停 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 54 |
| 记录框 | [u32 cmd][u32 arg][u32 size][payload] | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 75 |
| 4. exports_offset 截断 | 改走到子文件末尾，回收 118 文件 / 244 条记录 | 244 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 104 |
| 6. opt/mopt 人名过滤 | 同一 opcode 含人名＋正文时人名曾被当菜单项吐出（4 处裸名行） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 106 |
| 句子/心声拆到两个文本框（ 在后框），严格执行一次点击 | 一行后这些行 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 128 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Keep display blocks, added text segments and wait/clear events separate; derive reading merges from the matched handlers and preserve native boundaries. Evidence line(s): 108, 170.
- Use original byte and command provenance to classify punctuation anomalies; keep editorial repairs separate from lossless source records. Evidence line(s): 108, 170.

## 已记录的结构观察

报告中记载的工具文件名：

- `pandora_extract.py` — display; 来源行 10, 144, 145.
- `pandora_dbg.py` — display; 来源行 10, 151.
- `check_text.py` — names, verification; 来源行 11, 148, 172.

格式与编码词元：

- `ISO9660` — 来源提及，尚未分类; 来源行 19.
- `ELF` — input, structure; 来源行 23, 137.
- `STCM2L` — structure; 来源行 34, 38, 41, 95.
- `CP932` — structure; 来源行 48.

语法控制线索：

- `#C` — coverage; 来源行 67.

自动归一的关系候选：

- text-encoding: `cp932`；来源行 48; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=6, display=18, failure=4, input=6, names=9, structure=34, verification=12.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-16` / 19 |
| 脚本/字库/数据格式 | STCM2L | 报告声明 | `section-38` / 38 |
| 脚本/字库/数据格式 | STCM2L | 结构段提及 | `section-38` / 41 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `payload` | 字段关系 | [addr][c1][c2]…[0][len/4][1][len][cp932 text][pad] | 48 |
| `opcode` | 字段关系 | 换行/新框标记 | 50 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-02b653e19b6df032-e146fbd0` | `pandora_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-ef07af9d2e3e514e` | `_archive/probes/pandora_dbg.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[stcm2l.md](../../formats/stcm2l.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

