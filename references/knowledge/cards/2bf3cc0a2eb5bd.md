# SWEET CLOWN ~午前三時のオカシな道化師~

结构卡 `2bf3cc0a2eb5bd` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 1.1.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| SCRDATA.BIN | ordered record fields; interpret length and payload extent from the schema; tuple: SCRDATA.BIN: "LSDARC V.100"(12) + u32 count + count×{u32 isPacked, u32 off, u32 unpackedSize, u32 size, name\0} | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 84 |
| 自校验 | off[i]+size[i] == off[i+1] 链式连续 386/386 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 89 |
| SCR | schema: "SCR 3.00"(8) + u32 A + u32 B | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 96 |
| opcode | schema: u16 opcode  /  u16 size（整条长，含 6B 头） /  u16 id  /  operand*:<u8 type><data> | u16, 6B, u8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 97 |
| size | 按 size 逐条前进恰好铺满、零失步（含全部无文本脚本） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 101 |
| 0x5a | 语义: 消息框正文 = 一次点击 | 来源未说明 | 0x5a | 报告给出显示/等待用途；须匹配当前处理函数 | 107 |
| 0xfc | 语义: 带 %s 的正文（%s 源＝其后 type-6 槽，本作仅 1802=姓 / 0c02=名） | 来源未说明 | 0xfc | title/build-specific observed value | 108 |
| 0xf0 | 语义: 扉文/章题（如 Ａ ｓｗｅｅｔ ｎｉｇｈｔｍａｒｅ） | 来源未说明 | 0xf0 | 历史静态声明；当前输入未复验 | 109 |
| 0x5c | 语义: 选项：(u32 个数, "显示文本 ,FLAG", …)，显示文本＝最后一个 ASCII 逗号之前 | u32, 474 行 | 0x5c | 历史静态声明；当前输入未复验 | 110 |
| 0x10c | 语义: sprintf; 槽（组名札/文件名） | 来源未说明 | 0x10c | 历史静态声明；当前输入未复验 | 111 |
| 0xfd | 语义: 槽/立绘/名札赋值（3403=名札占位、b803=资源槽） | 来源未说明 | 0xfd | 历史静态声明；当前输入未复验 | 112 |
| 0x107 | 语义: 图片文件名拼接（_07_N.bmp） | 来源未说明 | 0x107 | 历史静态声明；当前输入未复验 | 113 |
| 0x3c/0x3d | 语义: SE / BGM 文件名 | 来源未说明 | 0x3c, 0x3d | 历史静态声明；当前输入未复验 | 114 |
| 0x1e/0x1d/0x102 | 语义: 调脚本(label) / 尾调用 / 条件调用 | 来源未说明 | 0x1e, 0x1d, 0x102 | 历史静态声明；当前输入未复验 | 115 |
| \n（5C 6E） | 语义: 框内软换行，不点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 121 |
| \c（5C 63） | 语义: 换页＝清框并等待按键（A 类） | 394 条 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 122 |
| \c（5C 63） | 处置: 断行 = 一次点击一行 | 394 条 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 122 |
| B 类（不清框的框内等待） | 语义: 不存在 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 123 |
| 0x5a | default-name initialization field | 来源未说明 | 0x5a | title/build-specific observed value | 168 |
| 0x5a | 是 连续两次静默点击，属原文演出） | 来源未说明 | 0x5a | 报告给出显示/等待用途；须匹配当前处理函数 | 170 |
| 跨点击引号 | （/ | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 184 |
| 引号不配对 | 1077（跨点击 + 1 处源不闭合，#@open-quote） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 200 |
| 2. Takuyo gss 的 \c | 清框换页（A 类）、\n = 框内软换行，本族无 B 类 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 223 |

## 已记录的结构观察

资源标识：

- `SCRDATA.BIN` — failure, input, structure, verification; 来源行 6, 35, 76, 81, 84.
- `sjistext.csv` — names; 来源行 7, 37.
- `SCRDATA.DAT` — failure, input; 来源行 35.
- `o_filelist.csv` — names; 来源行 37.
- `100SCRDATA.ARC` — input, verification; 来源行 46.
- `SCRDATA.ARC` — input, structure, verification; 来源行 46, 47, 76, 81, 85.
- `PRG_NAME.SCR` — names; 来源行 133.
- `Init.SCR` — 来源提及，尚未分类; 来源行 144.
- `PRG_ROUTE.scr` — 来源提及，尚未分类; 来源行 144.
- `com001.SCR` — 来源提及，尚未分类; 来源行 144.

报告中记载的工具文件名：

- `check_text.py` — verification; 来源行 12, 191, 220.
- `nso_x.py` — 来源提及，尚未分类; 来源行 38, 220.
- `gss_codec.py` — 来源提及，尚未分类; 来源行 88.
- `sweetclown_extract.py` — display; 来源行 219.
- `gss_lsdarc.py` — 来源提及，尚未分类; 来源行 220.
- `gss_scr3.py` — 来源提及，尚未分类; 来源行 220.

格式与编码词元：

- `NSP` — structure, verification; 来源行 4, 40, 76.
- `SCR` — names, structure; 来源行 6, 79, 93, 96, 133, 144, 220.
- `LSDARC` — input, structure; 来源行 6, 81, 84, 220.
- `GSS` — display; 来源行 6, 88, 220, 223.
- `UTF-8` — 来源提及，尚未分类; 来源行 10.
- `XCI` — input, structure, verification; 来源行 19, 21, 22, 222.
- `HFS0` — structure, verification; 来源行 20, 22, 23, 24, 222.
- `NCA` — 来源提及，尚未分类; 来源行 27, 28, 29, 43.
- `RomFS` — failure, input, verification; 来源行 35, 42, 46.
- `ExeFS` — 来源提及，尚未分类; 来源行 38.
- `BKTR` — input; 来源行 42, 226.
- `LSD` — 来源提及，尚未分类; 来源行 88.
- `NUL` — structure; 来源行 98.
- `CP932` — structure; 来源行 98.

语法控制线索：

- `\n` — display; 来源行 121, 167, 171, 219, 223.
- `@GameLast` — display, input; 来源行 138, 171, 219, 225.
- `@open` — display, verification; 来源行 178, 184, 200.

自动归一的关系候选：

- text-encoding: `CP932`；来源行 98; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=14, display=14, failure=2, input=9, names=9, structure=14, verification=18.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | GSS SCR2 / SCR3 | 报告声明 | `section-1` / 6 |
| 容器 | LSDARC | 报告声明 | `section-1` / 6 |
| 厂商 | Takuyo | 报告声明 | `section-1` / 6 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-16` / 25 |
| 容器 | LSDARC | 结构段提及 | `section-81` / 84 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0x05` | 字段关系 | 4B  0x02/0x04/0x06→2B  0x00→1B  0x03→NUL 结尾 CP932 串 | 98 |
| `sprintf` | 字段关系 | 槽（组名札/文件名） | 111 |
| `\c` | 字段关系 | 清框换页（A 类）、\n = 框内软换行 | 223 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-27a4496f31f527ad-d9c078ef` | `extraction/_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-3f65c284565b1e89-dc5d1500` | `_lib/gss_lsdarc.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-4aaf34e5e24b96db-c661fa1d` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-9ca56840d6affb51-7f77a4ed` | `nso_x.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-da3d835152648357-d004657e` | `sweetclown_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-445a01a983a58047` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-98801653bc6c57f1` | `_lib/gss_scr3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-cf61616e43271166` | `_lib/gss_lsdarc.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[gss.md](../../formats/gss.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

