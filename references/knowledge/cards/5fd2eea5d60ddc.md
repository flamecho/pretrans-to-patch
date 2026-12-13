# 24時、君のハートは盗まれる～怪盗ジェイド～

结构卡 `5fd2eea5d60ddc` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 版式 | 单版（无软换行，一节点即一框 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 18 |
| user data 偏移 | sync(00 FF×10 00) + header(4) | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 55 |
| MPEG | 为判据） | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 56 |
| avi/op.mpg | raw 偏移: 9,480,928 = 4031×2352+16 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 60 |
| avi/op.mpg | 差值: +2000 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 60 |
| jade01.dat | raw 偏移: 81,626×2352+16 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 61 |
| jade01.dat | 差值: +2000 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 61 |
| DirectX81/BDA.cab | raw 偏移: 66,487×2352+16 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 62 |
| DirectX81/BDA.cab | 差值: +2000 | 来源未说明 | +2000 | 历史静态声明；当前输入未复验 | 62 |
| +8 | schema: u32 = 24 头长; tuple: +8 u32 = 24 头长 | u32 | +8 | 历史静态声明；当前输入未复验 | 69 |
| +12 | schema: u32 = 0; tuple: +12 u32 = 0 | u32 | +12 | 历史静态声明；当前输入未复验 | 70 |
| +16 | schema: u32 = 索引起始偏移 （= 数据区末，含名字池）; tuple: +16 u32 = 索引起始偏移 （= 数据区末，含名字池） | u32 | +16 | 历史静态声明；当前输入未复验 | 71 |
| +20 | schema: u32 = 索引长度; tuple: +20 u32 = 索引长度 | u32 | +20 | 历史静态声明；当前输入未复验 | 72 |
| idx_off | schema: 数据区 [24, idx_off)；索引 20 B/条：[name_off u32][name_len u32][data_off u32][size u32][0] | 20 B, u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 73 |
| +0 | schema: "YKS001" + u16 ver(=1); tuple: +0 "YKS001" + u16 ver(=1) | u16 | +0 | 历史静态声明；当前输入未复验 | 84 |
| +8 | schema: u32 = 40 头长; tuple: +8 u32 = 40 头长 | u32 | +8 | 历史静态声明；当前输入未复验 | 85 |
| +16 | schema: u32 块1 off +20 块2 off +24 块3 off(=块2 末) +28 块3 条数; tuple: +16 u32 块1 off +20 块2 off +24 块3 off(=块2 末) +28 块3 条数 | u32, 20 块, 24 块, 28 块, 3 条 | +16, +20, +24, +28 | 历史静态声明；当前输入未复验 | 86 |
| +32 | schema: u32 块4 off +36 块4 len; tuple: +32 u32 块4 off +36 块4 len | u32, 36 块 | +32, +36 | 历史静态声明；当前输入未复验 | 87 |
| 破码判据 | 块 4 字节 fd c3 c4 ce c5 dd e4 cb c7 cf f9 cf de ^ 0xAA = WindowsNameSet | 4 字节 | 0xAA | 历史静态声明；当前输入未复验 | 91 |
| 填充 0xAA ^ 0xAA | 0x00，与 NUL 结尾一致 | NUL | 0xAA, 0x00 | 历史静态声明；当前输入未复验 | 91 |
| 块 4 = 前缀式命令流 | 命令名\0 + 参数（u32 LE 或 NUL 结尾 cp932 串） | u32, NUL, cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 92 |
| 保留的 1 字节 token 只有 }1085、{625 | 85、&20（定界符与表达式运算符） | 1 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 106 |
| 2. cp932 字节稳定性 | 串必须 decode | cp932 | 尚未独立确定 | ordering/interpretation constraint reported | 108 |
| fa | 是 { 300 10 4 0 <color> / SelectMode 0 <color> 里的颜色值 00 fa d4 57（0x0057D4FA） | cp932 | 0x0057D4FA | 历史静态声明；当前输入未复验 | 109 |
| 3. 纯数值参数命令 | SelectMode 后固定 3 个 u32（58/58 例一致：12 字节后必为命令名），写成表 NUM_ARGS | u32, 12 字节 | 尚未独立确定 | title/build-specific observed value | 110 |
| 4. 串闸 | 长度 ≥1、全字节 ≥0x20、cp932 可解、无 0xFF、无 PUA（U+E000–F8FF）、字节稳定 | cp932 | 0x20, 0xFF | 历史静态声明；当前输入未复验 | 111 |
| 0x00 | 不是 4 的倍数，尾部 1〜3 个 0x00 视为对齐补零位（20 个文件残留恰为 00 00） | 5. 块 | 0x00 | ordering/interpretation constraint reported | 112 |
| 4.2 一行 | 一次点击（无软换行） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 114 |
| 引擎不做框内软换行，一个文本记录 | 一个文本框 = 一行，无拆分、无合并、无容量推断 | 来源未说明 | 尚未独立确定 | inferred, requires consumer confirmation | 117 |
| 断框判据 | L0 记录形态 13 本文 / 13 名前 本文 / Case 本文（一个文本记录 = 一框） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 119 |
| ff | 为数据表 ff ff cd cd 一类、正文 0 例 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 120 |
| Takashi | 按正文（Takashi\T1411.yks 的 138B 长文，其第二条缺 13 前缀） | 138B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 143 |
| 1. 含拉丁字母 20 行 | 英语课场景原文（）+ 结局标题卡（ 月村秀一郎 Good End，WindowNameSet 值本身带前后空格，字节 20 8c 8e 91 ba … 20 20 42 61 64 20 45 6e 64） | 20 行 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 167 |
| jade.exe | 为加壳 PE（5 节、段名被抹、只留 .SETTEC，ASCII 946 条全随机），StrOut/YKS001/WindowsNameSet 在 exe 中零命中 | 529,920 B, 946 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 175 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Retain speaker roles and dynamic-name macro arguments separately from default-name reading substitutions; verify the current initialization and consumer paths. Evidence line(s): 168.

## 已记录的结构观察

资源标识：

- `Alpha.ccd` — 来源提及，尚未分类; 来源行 26, 29.
- `kaitou2.bin` — input; 来源行 26, 30, 32, 54.
- `jade_NOCD.EXE` — 来源提及，尚未分类; 来源行 26.
- `Alpha.img` — input; 来源行 29, 31, 53.
- `jade01.dat` — coverage, display, input; 来源行 35, 45, 61, 65, 77, 154.
- `SetUp.lst` — coverage, display, input, verification; 来源行 39, 154.
- `jade.exe` — coverage, display, input; 来源行 42, 154.
- `jade02.dat` — coverage, display, input; 来源行 46, 154.
- `JADE02.DAT` — input; 来源行 54, 65, 78, 151.
- `J_GoodEnd.yks` — 来源提及，尚未分类; 来源行 102.
- `T1411.yks` — names, structure; 来源行 121, 143.
- `bgm.yks` — coverage, fonts, input, structure; 来源行 149.
- `cg_extra.yks` — coverage, display, fonts, input, structure; 来源行 149, 154.
- `load.yks` — coverage, fonts, input, structure; 来源行 149.
- `memory.yks` — coverage, fonts, input, structure; 来源行 149.
- `memo_hide.yks` — coverage, fonts, input, structure; 来源行 149.
- `memo_show.yks` — coverage, fonts, input, structure; 来源行 149.
- `Start.yks` — coverage, fonts, input, structure; 来源行 149.
- `submenu.yks` — coverage, fonts, input, structure; 来源行 149.
- `submenu2.yks` — coverage, fonts, input, structure; 来源行 149.
- `J6050.yks` — coverage; 来源行 169.

报告中记载的工具文件名：

- `ccdimg.py` — 来源提及，尚未分类; 来源行 29, 30, 31, 32, 63.
- `jade_yks.py` — 来源提及，尚未分类; 来源行 35, 36.
- `check_text.py` — structure, verification; 来源行 160.
- `struct_probe.py` — 来源提及，尚未分类; 来源行 161.

格式与编码词元：

- `CloneCD` — coverage, input; 来源行 28, 51.
- `ISO9660` — coverage, failure, input, structure; 来源行 28, 56.
- `YKC` — input; 来源行 34, 61, 63, 65, 68.
- `YKS` — coverage, display, fonts, input, names, structure, verification; 来源行 34, 35, 77, 81, 84, 102, 121, 143, 149, 150, 152, 154, 163, 169.
- `MODE2` — input, structure; 来源行 54, 55.
- `NUL` — structure; 来源行 74, 91, 92.
- `CP932` — coverage, structure; 来源行 74, 92, 108, 109, 111.

语法控制线索：

- `@LBA16` — input; 来源行 53.
- `\r` — 来源提及，尚未分类; 来源行 129.

自动归一的关系候选：

- xor-byte-key: `0xAA`；来源行 10, 90; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 74, 92, 108, 109, 111; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=8, display=6, failure=5, fonts=1, input=12, names=12, structure=38, verification=11.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 容器 | YKC | 报告声明 | `table-row-10` / 10 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-20` / 28 |
| 脚本/字库/数据格式 | YKS 脚本 | 结构段提及 | `section-20` / 34 |
| 容器 | YKC | 结构段提及 | `section-20` / 34 |
| 容器 | YKC | 报告声明 | `section-51` / 63 |
| 容器 | YKC | 结构段提及 | `section-65` / 68 |
| 脚本/字库/数据格式 | YKS 脚本 | 报告声明 | `section-145` / 154 |
| 脚本/字库/数据格式 | YKS 脚本 | 结构段提及 | `section-157` / 163 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `u32` | 字段关系 | 索引长度 | 72 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-063df27f03a5978a-d046a37a` | `jade_yks.py` | 参数：dat, --dump, --text, --only, --audit |
| `source-extraction-history-1d6f87b8799437fc-3a7e6c58` | `ccdimg.py` | 参数：img, --out, --only, --sector, --user-off, --shift |
| `source-extraction-history-ac2912e048bfaab9-c7b893d8` | `struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-bac648ff0f1df0cd-b78294cc` | `extraction/struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[ykc-yks.md](../../formats/ykc-yks.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

