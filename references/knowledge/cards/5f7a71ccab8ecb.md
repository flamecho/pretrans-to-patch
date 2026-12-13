# 魔界王子と魅惑のナイトメア ～甘美の口づけ～

结构卡 `5f7a71ccab8ecb` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| Nintendo | 代表验证 Nintendo 签名或全 NCA 的全部哈希层 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 30 |
| 文案整字段经 getText(0) 交给选择控件，原有 【1】 | 等编号及三条全角冒号变体保留 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 52 |
| 165 个章节标题的后续同文记录具有淡出标志 [14] | 3、标题标志 [11]=1，用于标题淡出，不产生新文本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 54 |
| AdvRun..cctor 的日文初始化给出 /last_name/ | 関口、/first_name/ = マユ、/pet_name/ = ロビン | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 56 |
| goto | 是外部脚本跳转，不输出脚本 ID | 12 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| 120 条“＜選択してください＞”为选择界面操作提示，名札空且 [24] | 1 | 120 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| UI | 按系统 UI 排除，实际 360 条选项均保留 | 360 条 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 58 |
| 四条源正文末尾 TAB 是排版控制，去除该尾部控制符 | 1110707_00101.csv:103、1110707_00201.csv:70、1150718_20101.csv:172、1151008_20101.csv:184 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| BonusstoryMain | 是旧入口残留，本 ROM 没有 test.csv，不生成猜测的附加文本 | 来源未说明 | 尚未独立确定 | inferred, requires consumer confirmation | 77 |
| 品检 check_text.py --report … --name マユ --allow … | PASS | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 83 |
| 16 种非日文字符均回源核实 | 原文省略号、长横线、双引号、音符、选项编号与冒号、编号名札、混用括号、半角闭引号、原文空格，以及“NO”的字母 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 83 |
| 成品大小 | 2,320,647 字节 | 2,320,647 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 90 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Retain speaker roles and dynamic-name macro arguments separately from default-name reading substitutions; verify the current initialization and consumer paths. Evidence line(s): 81.

## 已记录的结构观察

资源标识：

- `1110707_00101.csv` — coverage, names, structure; 来源行 58.
- `1110707_00201.csv` — coverage, names, structure; 来源行 58.
- `1150718_20101.csv` — coverage, names, structure; 来源行 58.
- `1151008_20101.csv` — coverage, names, structure; 来源行 58.
- `test.csv` — coverage, fonts, names; 来源行 77.
- `0000003_00101.csv` — 来源提及，尚未分类; 来源行 87.
- `1110805_00101.csv` — 来源提及，尚未分类; 来源行 87.
- `1110807_00101.csv` — 来源提及，尚未分类; 来源行 87.
- `1110822_00501.csv` — 来源提及，尚未分类; 来源行 87.
- `1110903_00101.csv` — 来源提及，尚未分类; 来源行 87.
- `1121031_30101.csv` — 来源提及，尚未分类; 来源行 87.
- `2110001_00301.csv` — 来源提及，尚未分类; 来源行 87.
- `2110004_00501.csv` — 来源提及，尚未分类; 来源行 87.

报告中记载的工具文件名：

- `check_text.py` — coverage, names, verification; 来源行 83, 103.
- `makai_adoration_unpack.py` — 来源提及，尚未分类; 来源行 101.
- `makai_adoration_extract.py` — input; 来源行 102.
- `il2cpp_fields.py` — input, structure; 来源行 106.

格式与编码词元：

- `IL2CPP` — input, structure; 来源行 4, 106.
- `Unity` — 来源提及，尚未分类; 来源行 4.
- `UTF-8` — failure; 来源行 13, 50.
- `NCA` — input, structure, verification; 来源行 24, 25, 30.
- `RomFS` — input, structure; 来源行 26, 27.
- `NUL` — structure; 来源行 92.
- `NSP` — fonts, input; 来源行 108.

自动归一的关系候选：

- 源姓名/宏标签线索: `関口マユ`；来源行 5; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 50; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=13, display=2, failure=3, fonts=2, input=8, names=9, structure=15, verification=11.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Unity | 报告声明 | `document` / 4 |
| 剧情子系统 | Voltage AdvRun | 报告声明 | `document` / 4 |
| 平台封装 | Switch NCA / RomFS / BKTR | 报告声明 | `section-16` / 30 |
| 剧情子系统 | Voltage AdvRun | 报告声明 | `section-48` / 50 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-94` / 102 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `SnrAdd` | 角色关系 | 读取数组偏移 +0x80、+0x88 | 52 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-3bbc2decb927cfb9-ebd9d214` | `makai_adoration_unpack.py` | 参数：source, --keys, --out |
| `source-extraction-history-941e5d5e1b31c8d8-55d78246` | `makai_adoration_extract.py` | 参数：--romfs, --manifest, --out, --audit-dir |
| `source-project-tools-35e47b6db1beee30` | `sources/extraction-adapters/makai_adoration_unpack.py` | 保留停止屏障；须在副本适配，参数：source, --keys, --out |
| `source-project-tools-8af998faffd75ab8` | `sources/extraction-adapters/makai_adoration_extract.py` | 参数：--romfs, --manifest, --out, --audit-dir |
| `source-extraction-history-94eeadcdac458afb-4a0cef62` | `il2cpp_fields.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[unity.md](../../formats/unity.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

