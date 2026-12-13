# 神さまと恋ゴコロ

结构卡 `8e4caefc4ebc1a` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 主角默认名 | 水無川 愛梨（姓 slot 1802 / 名 slot 0c02 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| SCRDATA.BIN | ordered record fields; interpret length and payload extent from the schema; tuple: SCRDATA.BIN: "LSDARC V.100"(12) + u32 count + count × {u32 isPacked, u32 off, u32 unpackedSize, u32 size, name\0} | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 43 |
| off | schema: off[size[i]] = off[i]+size[i]（链式累加，本作 343/343 零差；size 为 0x800 的倍数） | 来源未说明 | 0x800 | title/build-specific observed value | 44 |
| 打包块头 | "LSD\x1a" + enc(1) + pack(1) + u32 unpacked_size | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 48 |
| SCR | schema: "SCR 3.00"(8) + u32 A + u32 B | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 76 |
| opcode | schema: u16 opcode  /  u16 size（整条字节长，含 6B 头） /  u16 id（源码语句号） | u16, 6B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 78 |
| operand | schema: operand*: <u8 type><data> | u8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 79 |
| PSV | 由 1B 变 2B，头由 3B 变 6B | 1B, 2B, 3B, 6B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 82 |
| 0x5a | 语义: 消息框正文（一次点击＝一行） | 来源未说明 | 0x5a | 报告给出显示/等待用途；须匹配当前处理函数 | 91 |
| 0x5a | 处理: 收 | 来源未说明 | 0x5a | 报告给出显示/等待用途；须匹配当前处理函数 | 91 |
| 0xfc | 语义: 带 %s 的消息 | 来源未说明 | 0xfc | 历史静态声明；当前输入未复验 | 92 |
| 0xfc | 处理: 收；%s ← 其后 type6 槽位顺序替换 | 来源未说明 | 0xfc | 历史静态声明；当前输入未复验 | 92 |
| 0xf0 | 语义: 扉文/标题卡 | 来源未说明 | 0xf0 | 历史静态声明；当前输入未复验 | 93 |
| 0xf0 | 处理: 收（直接上屏） | 来源未说明 | 0xf0 | 历史静态声明；当前输入未复验 | 93 |
| 0x5c | 语义: 选项：(u32 个数)("文本,FLAG", …) | u32 | 0x5c | 历史静态声明；当前输入未复验 | 94 |
| 0x5c | 处理: 收；显示文本＝最后一个 ASCII 逗号之前 | u32 | 0x5c | 历史静态声明；当前输入未复验 | 94 |
| 0x10c | 语义: sprintf 到槽（PRG_NAME 组名札 @w %s 、PRG_BG 组文件名） | 来源未说明 | 0x10c | 历史阅读预设分类；完整补丁范围须另行清点 | 95 |
| 0x10c | 处理: 不收（名札/文件名） | 来源未说明 | 0x10c | 历史阅读预设分类；完整补丁范围须另行清点 | 95 |
| 0xfd | 语义: 槽位赋值（3803 名札、a403 背景/立绘…） | 来源未说明 | 0xfd | 历史阅读预设分类；完整补丁范围须另行清点 | 96 |
| 0xfd | 处理: 不收 | 来源未说明 | 0xfd | 历史阅读预设分类；完整补丁范围须另行清点 | 96 |
| 0x1e/0x1d/0x102 | 语义: 调脚本(文件,标签) / 尾调用 | 来源未说明 | 0x1e, 0x1d, 0x102 | 历史静态声明；当前输入未复验 | 97 |
| 0x1e/0x1d/0x102 | 处理: 只用于调用图 | 来源未说明 | 0x1e, 0x1d, 0x102 | 历史静态声明；当前输入未复验 | 97 |
| 0x1a/0x18 | 语义: 标签 / 条件跳转 | 来源未说明 | 0x1a, 0x18 | 历史阅读预设分类；完整补丁范围须另行清点 | 98 |
| 0x1a/0x18 | 处理: 不收 | 来源未说明 | 0x1a, 0x18 | 历史阅读预设分类；完整补丁范围须另行清点 | 98 |
| 0x3c/0x3d/0x3e/0x3b | 语义: SE / BGM / 视频 / 图片 | 来源未说明 | 0x3c, 0x3d, 0x3e, 0x3b | 历史阅读预设分类；完整补丁范围须另行清点 | 99 |
| 0x3c/0x3d/0x3e/0x3b | 处理: 不收 | 来源未说明 | 0x3c, 0x3d, 0x3e, 0x3b | 历史阅读预设分类；完整补丁范围须另行清点 | 99 |
| 0x89/0xd/0x107/0x108/0x118… | 语义: 变量/flag/运算/串拼接 | 来源未说明 | 0x89, 0xd, 0x107, 0x108, 0x118 | 历史阅读预设分类；完整补丁范围须另行清点 | 100 |
| 0x89/0xd/0x107/0x108/0x118… | 处理: 不收 | 来源未说明 | 0x89, 0xd, 0x107, 0x108, 0x118 | 历史阅读预设分类；完整补丁范围须另行清点 | 100 |
| 串内控制符 | \n（1616 处）＝框内换行 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 102 |
| 名札 | 说话人名经 0xfd(3803) ＋ PRG_NAME.SCR/NAME 显示为 【名】 | 来源未说明 | 0xfd | 历史静态声明；当前输入未复验 | 104 |
| tools/gss_codec.py | 作用: LSD LSD\x1a 编解码：unpack_h / unpack_d / unpack_r / decrypt（N/B/W/S） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 188 |
| tools/gss_lsdarc.py | 作用: LSDARC V.100 索引读取 + 逐条解包（read_index / unpack_entry / unpack_all） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 189 |
| tools/gss_scr3.py | 作用: SCR 3.00 反汇编器（disasm） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 190 |
| tools/kamikoi_extract.py | 作用: 本作驱动：调用图 DFS 排序 ; 成行（含 NAME_SLOTS / TEXT_PATCH / ☆ 过滤 / 排除表） | 来源未说明 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 191 |

## 已记录的结构观察

资源标识：

- `SCRDATA.BIN` — failure, input, structure; 来源行 34, 40, 43.
- `SCRDATA.DAT` — failure, input, structure; 来源行 34, 144.
- `STAND.ARC` — fonts; 来源行 35.
- `o_*.csv` — fonts; 来源行 35.
- `sjistext.csv` — names; 来源行 36, 164.
- `lsd.exe` — 来源提及，尚未分类; 来源行 36.
- `gss.exe` — 来源提及，尚未分类; 来源行 36.
- `SCRDATA.ARC` — 来源提及，尚未分类; 来源行 40, 45.
- `PRG_NAME.SCR` — names; 来源行 104.
- `Init.SCR` — 来源提及，尚未分类; 来源行 110.
- `PRG_ROUTE.scr` — 来源提及，尚未分类; 来源行 110.
- `SCRDATA.H` — structure; 来源行 144.
- `SCRDATA.LST` — failure; 来源行 145.

报告中记载的工具文件名：

- `cafe_extract.py` — 来源提及，尚未分类; 来源行 7.
- `check_text.py` — names, verification; 来源行 12, 193.
- `kamikoi_extract.py` — input, names, structure; 来源行 31, 138, 167, 177, 191.
- `gss_codec.py` — 来源提及，尚未分类; 来源行 61, 188.
- `gss_lsdarc.py` — input; 来源行 189.
- `gss_scr3.py` — 来源提及，尚未分类; 来源行 190.

格式与编码词元：

- `SCR` — failure, input, names, structure, verification; 来源行 6, 7, 30, 45, 56, 69, 73, 76, 82, 104, 110, 144, 145, 190.
- `GSS` — input; 来源行 6, 36, 60, 61, 165, 189, 190.
- `LSDARC` — failure, input, structure; 来源行 7, 30, 40, 43, 145, 189.
- `LSD` — input, structure; 来源行 7, 30, 36, 45, 48.
- `UTF-8` — 来源提及，尚未分类; 来源行 10.
- `NCA` — 来源提及，尚未分类; 来源行 22, 24.
- `NSP` — 来源提及，尚未分类; 来源行 22.
- `PFS0` — 来源提及，尚未分类; 来源行 22.
- `RomFS` — failure, input; 来源行 34.
- `RLE` — 来源提及，尚未分类; 来源行 66.
- `NUL` — structure; 来源行 80.
- `CP932` — structure; 来源行 80.

语法控制线索：

- `@w` — names; 来源行 95.
- `\n` — display, verification; 来源行 102, 132.

自动归一的关系候选：

- text-encoding: `CP932`；来源行 80; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=11, display=4, failure=3, fonts=1, input=8, names=14, structure=14, verification=8.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | GSS SCR2 / SCR3 | 报告声明 | `section-1` / 6 |
| 厂商 | Takuyo | 报告声明 | `section-1` / 6 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-19` / 22 |
| 容器 | LSDARC | 结构段提及 | `section-19` / 30 |
| 容器 | LSDARC | 结构段提及 | `section-40` / 43 |
| 容器 | LSDARC | 报告声明 | `section-142` / 145 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `word` | 字段关系 | u32@(next_pos+bit/8) | 64 |
| `0x00` | 字段关系 | 1B, 0x01→4B, 0x02→2B, 0x03→NUL 结尾 CP932, 0x04→2B, 0x05→4B, 0x06→2B | 80 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-dedc42b279c4738d-172c0463` | `cafe_extract.py` | 参数：datadir, -o/--out, --stats |
| `source-extraction-history-27a4496f31f527ad-d9c078ef` | `extraction/_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-3f65c284565b1e89-dc5d1500` | `_lib/gss_lsdarc.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-4aaf34e5e24b96db-c661fa1d` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-7254deab64aa8a18-ddaaf12b` | `kamikoi_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-445a01a983a58047` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-98801653bc6c57f1` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-cf61616e43271166` | `_lib/gss_lsdarc.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[gss.md](../../formats/gss.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

