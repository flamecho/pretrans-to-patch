# エーデルブルーメ

结构卡 `b4be955feda41e` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PS2.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 版式 | 单版（本作只有一套点击指令：0xd3/0x34/0xe7/0x3f/0x35/0x1ad 均＝框末＝一次点击 | 来源未说明 | 0xd3, 0x34, 0xe7, 0x3f, 0x35, 0x1ad | title/build-specific observed value; 报告给出显示/等待用途；须匹配当前处理函数 | 7 |
| 0xd2 | 框内软换行、不点击 | 来源未说明 | 0xd2 | 报告给出显示/等待用途；须匹配当前处理函数 | 8 |
| 0x04 | schema: u32 0x10000 ← 版本; tuple: 0x04 u32 0x10000 ← 版本 | u32 | 0x04, 0x10000 | 历史静态声明；当前输入未复验 | 85 |
| 0x08 | schema: u32 80 ← 条目数; tuple: 0x08 u32 80 ← 条目数 | u32 | 0x08 | 历史静态声明；当前输入未复验 | 86 |
| 0x0C | schema: u32 1; tuple: 0x0C u32 1 | u32 | 0x0C | 历史静态声明；当前输入未复验 | 87 |
| 0x800 | schema: 起 16 B/条 = [u32 FileID][u32 startCluster][u32 sizeClusters][u32 sizeBytes]; tuple: 0x800 起 16 B/条 = [u32 FileID][u32 startCluster][u32 sizeClusters][u32 sizeBytes] | 16 B, u32 | 0x800 | 历史静态声明；当前输入未复验 | 89 |
| payload | schema: payload = [u32 槽×3] [u32 0][u32 L/4][u32 1][u32 L][cp932 text(L B)] [u32 0][u32 cmd][u32 flag] | u32, cp932, L B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 115 |
| 0xd2 | 不是点击 | 来源未说明 | 0xd2 | ordering/interpretation constraint reported; 报告给出显示/等待用途；须匹配当前处理函数 | 163 |
| 0x0 | default-name initialization field | 来源未说明 | 0x0 | 历史静态声明；当前输入未复验 | 201 |
| cmd | 报告中的初始化/默认值： 0x0 | 来源未说明 | 0x0 | 历史静态声明；当前输入未复验 | 201 |
| Name | 是真插入宏，不可当空控制码丢掉 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported; retain macro arguments; default expansion is a derived view | 203 |
| 合并成一次点击 | 一行时，第 2 段起剥掉行首 U+3000（排版缩进，非正文用字） | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点; 报告给出显示/等待用途；须匹配当前处理函数 | 211 |
| Color[7]#Scale[1.8]（每文件 1 条，k=24 cmd=0xbc） | 样式设置 op，其文本剥净后为空 | 1 条 | 0xbc | 历史静态声明；当前输入未复验 | 225 |
| lines | 按 04-lines-names.md B10保留 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 273 |
| startCluster | 必须用STCM2 偏移 − startCluster×0x800实测，套同族值会直接 0 记录 | 0 记录 | 0x800 | title/build-specific observed value; ordering/interpretation constraint reported | 321 |
| FileID 不是 FAT 序号 | 本作正文在 100–113，调试菜单在 900–907 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; ordering/interpretation constraint reported | 322 |

## 已记录的结构观察

资源标识：

- `3.DAT` — 来源提及，尚未分类; 来源行 76.
- `DUMMY.DAT` — 来源提及，尚未分类; 来源行 76.

报告中记载的工具文件名：

- `iso9660.py` — input, structure; 来源行 12.
- `edelblume_extract.py` — input, structure; 来源行 12, 299.
- `check_text.py` — names, verification; 来源行 13, 164, 197, 254, 303.
- `probe_edel.py` — 来源提及，尚未分类; 来源行 14.
- `audit.py` — verification; 来源行 15.

格式与编码词元：

- `ISO9660` — input, structure; 来源行 4, 12, 23.
- `ABC` — display, structure; 来源行 8, 164.
- `CP932` — structure; 来源行 27, 115, 124.
- `STCM2L` — structure; 来源行 104.

语法控制线索：

- `\n` — names; 来源行 97.
- `#C` — 来源提及，尚未分类; 来源行 225, 226.

自动归一的关系候选：

- text-encoding: `cp932`；来源行 115, 124; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=26, display=16, failure=4, fonts=1, input=10, names=24, structure=36, verification=14.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 显式作品名表中的线索

来源显式列出这些作品名，供检索定位；尚未合并为独立游戏身份，也不增加运行支持。

- プティフール (PS2) — no formal carrier identifier recorded in this row; evidence line 318.
- 本作 (PS2) — no formal carrier identifier recorded in this row; evidence line 319.
- デス・コネクション (PSP) — no formal carrier identifier recorded in this row; evidence line 320.

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 脚本/字库/数据格式 | STCM2 | 报告声明 | `section-1` / 9 |
| 厂商 | Otomate | 报告声明 | `section-1` / 9 |
| 脚本/字库/数据格式 | STCM2 | 结构段提及 | `section-62` / 70 |
| 脚本/字库/数据格式 | STCM2L | 否定/排除 | `section-102` / 104 |
| 脚本/字库/数据格式 | STCM2 | 结构段提及 | `section-292` / 298 |
| 脚本/字库/数据格式 | STCM2 | 报告声明 | `section-313` / 321 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0xd2` | 字段关系 | 框内软换行、不点击 | 8 |
| `0xd2` | 字段关系 | 框内软换行（合并）／0xd3・0x34・0xe7・0x3f・0x35・0x1ad＝框末（一次点击） | 28 |
| `0xd2` | 字段关系 | 框内软换行（采用） | 160 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-54920a820646035e-8335c699` | `extraction/iso9660.py` | 参数：image, --extract, --output |
| `source-extraction-history-1196f4c3878a1904-d668558e` | `iso9660.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-27df52b4caaa8433-5c4459a7` | `edelblume_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-0051b8c470dd0490` | `source/audit.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[stcm2l.md](../../formats/stcm2l.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

