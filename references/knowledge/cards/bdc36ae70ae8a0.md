# きまぐれストロベリーカフェ

结构卡 `bdc36ae70ae8a0` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PS2.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 版式 | 单版（0x10 ＝ 行末标记／同框续行不点击、0x02…0x19 <msgid> ＝ 一次点击 | 来源未说明 | 0x10, 0x02, 0x19 | 报告给出显示/等待用途；须匹配当前处理函数 | 17 |
| 主角名 | 水原 苺（みずはら いちご，vndb c46657 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 23 |
| 可改名，正文内以 0x0d | 姓 / 0x0e＝名 宏内联） | 来源未说明 | 0x0d, 0x0e | retain macro arguments; default expansion is a derived view | 23 |
| .EVT 不压缩、不加密 | 首字节即指令流，0x0c 长度 cp932…\0 直接可读 | cp932 | 0x0c | 历史静态声明；当前输入未复验 | 70 |
| 0c <u8 len> <cp932…> 00 | 含义: 显示 1 行；len 含结尾 NUL（3,670 条抽样中 3,670 条满足 len == 串长+1） | u8, cp932, 1 行, NUL, 3,670 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 80 |
| 02 <属性…> 19 <u16 msgid> | 含义: 新消息＝一次点击；msgid 逐条 +1 | u16 | +1 | 报告给出显示/等待用途；须匹配当前处理函数 | 82 |
| 02 03 [<u8 id>] ＋ 0c 串 | 含义: 名字窗模式 ＋ 名札串（本作仅走这条） | u8 | 尚未独立确定 | title/build-specific observed value | 83 |
| 05 <cp932…> 00 | 含义: 名字窗字符串（栗田/葛城/猪口/梨香/あやか/雅行…） | cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 84 |
| 0d / 0e / 0f <0..4> | 含义: 行内人名宏：姓 / 名 / 固定角色姓 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; retain macro arguments; default expansion is a derived view | 85 |
| 1c <u8 id> <u32 off> | 含义: 文件头场景表（分支块入口，不出文本） | u8, u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 86 |
| 10 1d 0a 05 0b 15 1e 3c 00 01 | 含义: 块尾（场景结束） | 0b, 01 块 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 87 |
| 头内属性按字节串出现，实测集合 | 03 <id>（名字窗 id）、04（无名）、05 <串>（名字串） | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 91 |
| 0x0c | 是假起点（0x0c 落在别的参数里，长度对不上 NUL） | 10 条, NUL | 0x0c | 历史静态声明；当前输入未复验 | 98 |
| 0x0d | 含义: 主角姓 水原 | 来源未说明 | 0x0d | 历史静态声明；当前输入未复验 | 106 |
| 0x0e | 含义: 主角名 苺 | 来源未说明 | 0x0e | retain macro arguments; default expansion is a derived view | 107 |
| 0x0f 00 | 含义: 水原（同上，固定名版） | 来源未说明 | 0x0f | title/build-specific observed value | 108 |
| 0x0f 01..04 | 含义: 町谷／猪口／葛城／千頭 | 来源未说明 | 0x0f | 历史静态声明；当前输入未复验 | 109 |
| 识别规则（防误伤 msgid） | 宏字节的前一字节必须是 00（上一条文本的 NUL）或 10（框内改行） | NUL | 尚未独立确定 | ordering/interpretation constraint reported; retain macro arguments; default expansion is a derived view | 111 |
| 1. 一次点击 ＝ 一框 | 19 <u16> 收尾的消息头断框 | u16 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 124 |
| 断框判据 | L1 消息头收尾 19 <u16 msgid>（9,930 次 / 每文件 msgid 逐条 +1：F0000 相邻 260 对中 258 对差 1）/ 框内改行 0x10（21,661 次）/ 行记录 0c <len><串>NUL（22,597 次） | u16, NUL | +1, 0x10 | 历史静态声明；当前输入未复验 | 143 |
| 0x0d | 按主角姓展开（已在 §4 举证） | 来源未说明 | 0x0d | 历史静态声明；当前输入未复验 | 145 |
| 0x10 | 是行末标记、0x1d 是块尾 | 来源未说明 | 0x10, 0x1d | 历史静态声明；当前输入未复验 | 149 |
| 决定性结构事实 | 全量 0 行超过 18 字（硬顶＝框宽），而句末行多为 8–14 字、句中行多为 16–18 字 | 0 行, 18 字, 14 字 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 168 |
| id | 由文件头 1c <id> <u32 off> 场景表 ＋ 旗标决定（如 F0101 同场景两版：葛城/木原 各一段） | u32 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 197 |
| 0x0d | default-name initialization field | 来源未说明 | 0x0d, 0x0e | retain macro arguments; default expansion is a derived view | 207 |
| 0x0e | default-name initialization field | 来源未说明 | 0x0d, 0x0e | retain macro arguments; default expansion is a derived view | 207 |
| 3. 主角名可改 | 0x0d/0x0e 展开为默认名（水原／苺） | 来源未说明 | 0x0d, 0x0e | retain macro arguments; default expansion is a derived view | 207 |
| 品检实绩 | 行数 9,930 / 字节 799,011 / 最长 74 宽 / 中位 26 宽 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 228 |

## 已记录的结构观察

报告中记载的工具文件名：

- `iso9660.py` — structure; 来源行 24, 219.
- `strawberry_extract.py` — structure; 来源行 24, 221.
- `check_text.py` — verification; 来源行 25, 223.

格式与编码词元：

- `UTF-8` — verification; 来源行 16.
- `ABC` — coverage, display, structure; 来源行 18, 150.
- `LSB` — 来源提及，尚未分类; 来源行 22.
- `ISO9660` — input, structure; 来源行 24, 34, 60.
- `NUL` — display, input, structure, verification; 来源行 36, 80, 98, 111, 133, 143.
- `CP932` — coverage, failure, input, names, structure; 来源行 36, 70, 80, 84, 97, 186.
- `ELF` — coverage, input; 来源行 61, 69, 186.

自动归一的关系候选：

- 源姓名/宏标签线索: `水原`；来源行 6; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 16; 须与当前源资源及处理函数核对。
- text-encoding: `cp932`；来源行 36, 70, 80, 84, 97, 186; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=11, display=16, failure=2, fonts=2, input=7, names=18, structure=39, verification=18.

历史能力标签： failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-57` / 60 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-213` / 219 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `EVT` | 字段关系 | 未压缩字节码 | 36 |

### 当前适配器候选

标题匹配只用于减少找工具的步骤。每个入口的版本、输入层级和验证范围须单独核对；同名不自动证明兼容。

- [きまぐれストロベリーカフェ：输入与调用说明](../../../scripts/adapters/titles/ps2-evt/kimagure-strawberry-cafe/README.md)；材料编号 `adapter-kimagure-strawberry-cafe`。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-54920a820646035e-8335c699` | `extraction/iso9660.py` | 参数：image, --extract, --output |
| `source-extraction-history-1196f4c3878a1904-d668558e` | `iso9660.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-2b6a0de57fbf0057-ab3928c6` | `strawberry_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

