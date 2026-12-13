# Lasting Snow

结构卡 `c8c4baba390f4a` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 分发包 | 大小: 596,614,212 B | 596,614,212 B | 0x48e00 | 历史静态声明；当前输入未复验 | 22 |
| 分发包 | 说明: RAR5 自解压包（SFX）：PE 外壳 ＋ 内嵌 Rar!\x1a\x07\x01 归档（偏移 0x48e00） | 596,614,212 B | 0x48e00 | 历史静态声明；当前输入未复验 | 22 |
| 解 SFX | 大小: 634,791,936 B | 634,791,936 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| 解 SFX | 说明: 标准 ISO 9660 光盘镜像 | 634,791,936 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| 脚本 | 文件: system\text_data.wbc | 622,970 B | 尚未独立确定 | title/build-specific observed value | 25 |
| 脚本 | 大小: 622,970 B | 622,970 B | 尚未独立确定 | title/build-specific observed value | 25 |
| 脚本 | 说明: 文本/脚本数据（本作唯一文本源） | 622,970 B | 尚未独立确定 | title/build-specific observed value | 25 |
| ver | schema: 偏移 0 : 8 字节头 = ver:u32(=1) + size:u32 | 8 字节, u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| TLV | 是 TLV（类型-长度-值）脚本，文本字段两种 framing | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 48 |
| (a) | 形态: [cmd] <len:u8> 00 <cp932 文本(len 字节)>（00 = 字段分隔符） | u8, cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 52 |
| (a) | 适用: 正文 / 名称 / 大多数文本 | u8, cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 52 |
| (b) | 形态: [cmd] <len:u8> <cp932 文本(len 字节)>（无 00 分隔） | u8, cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 53 |
| (b) | 适用: 选项行 / 系统行（如 ●龍介を誘う） | u8, cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 53 |
| 读取法 | 锚定 <len:u8∈[4,250]> 后接 SJIS 引导字节（0x81–0x9f / 0xe0–0xef），贪婪读最大 cp932＋ASCII＋0x0a run | u8, cp932 | 0x81, 0x9f, 0xe0, 0xef, 0x0a | 历史静态声明；当前输入未复验 | 55 |
| 框内软换行 | 0x0a 在框内＝软换行，合并为一行（一个文本框＝一行，符合"一次点击＝一行"口径） | 来源未说明 | 0x0a | 报告给出显示/等待用途；须匹配当前处理函数 | 56 |
| 框边界 | 长度前缀字节（len:u8）＋ SJIS 引导字节 | u8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 65 |
| 验证 | 覆盖率核对显示真实漏提仅 6 处选项行（framing (b) 未捕获），放宽锚点接受两种 framing 后已全捕获 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 67 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Use original byte and command provenance to classify punctuation anomalies; keep editorial repairs separate from lossless source records. Evidence line(s): 130.
- Prefer the current typed record and consumer contract over extension, title-family or readable-string similarity; retain unresolved records and coverage evidence. Evidence line(s): 130.

## 已记录的结构观察

资源标识：

- `LastingSnow.exe` — input; 来源行 12, 24, 27.
- `mscoree.dll` — 来源提及，尚未分类; 来源行 12.
- `Snow.exe` — input, structure; 来源行 22.
- `Snow.iso` — input; 来源行 23.

报告中记载的工具文件名：

- `lasting_snow_wbc.py` — 来源提及，尚未分类; 来源行 14, 109, 121.
- `check_text.py` — verification; 来源行 97.

格式与编码词元：

- `PE` — input, structure; 来源行 22.
- `DEFLATE` — structure; 来源行 34, 38.
- `zlib` — structure; 来源行 38, 41.
- `CP932` — coverage, input, structure, verification; 来源行 52, 53, 55, 104.
- `UTF-8` — 来源提及，尚未分类; 来源行 87, 120.

语法控制线索：

- `@no` — input, verification; 来源行 104.
- `@open` — names; 来源行 105.

自动归一的关系候选：

- 源姓名/宏标签线索: `西塚`；来源行 5, 74; 须与当前源资源及处理函数核对。
- xor-byte-key: `0x84`；来源行 42; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 52, 53, 55, 104; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=6, display=5, failure=1, fonts=2, input=10, names=7, structure=15, verification=6.

历史能力标签： reading-export-reported, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Witch / Katze | 报告声明 | `section-9` / 12 |
| 压缩/变换 | zlib / DEFLATE | 结构段提及 | `section-32` / 38 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `ver` | 字段关系 | u32(=1) + size:u32 | 37 |
| `len` | 字段关系 | u8> 00 <cp932 文本(len 字节)>（00 = 字段分隔符） | 52 |
| `len` | 字段关系 | u8> <cp932 文本(len 字节)>（无 00 分隔） | 53 |
| `len` | 字段关系 | u8∈[4,250]> 后接 SJIS 引导字节（0x81–0x9f / 0xe0–0xef） | 55 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-637fdd5a0537eefa-505cae1b` | `lasting_snow_wbc.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[other-runtimes.md](../../formats/other-runtimes.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

