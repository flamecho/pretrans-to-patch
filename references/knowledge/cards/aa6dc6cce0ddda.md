# Spiral Memoria～私と出逢う夏～

结构卡 `aa6dc6cce0ddda` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： NS.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 姓名 | 按本版程序恢复可见名札，默认姓名为 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 14 |
| 范围 | 序章、四条角色路线的全部章节与结局分支 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| 作品归属由程序 GameManager.TITLE_ID = "spm"、CSR 加载格式 adv{0 | D3}.CSR、角色选择按钮的 sosuke/hayato/kazuma/rin 状态、相应原生名札和各路线正文共同确认 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| CSR | 为另一语言副本，不加入日文文本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 25 |
| 按 CSR1.00\0 头及 {label | u32, offset:u32} 表定位代码，固定整数为小端，指令码为两个 u8 | u32, 小端, u8 | 尚未独立确定 | title/build-specific observed value | 29 |
| AdvRun.getText 0x4C36B0 | 已确认行为: 新建正文 StringBuilder；UTF-8、NUL 结束，01 为框内换行 | UTF-8, NUL | 0x4C36B0 | 历史静态声明；当前输入未复验 | 38 |
| 名札 switch 0x4D11EC | 已确认行为: 日文显示名、匿名及主角相关姓名分别求值 | 来源未说明 | 0x4D11EC | 历史静态声明；当前输入未复验 | 40 |
| 选择文案注册 0x4D30D4 | 已确认行为: 04 11 文案写入选择数组，后读取 u32 跳转目标 | u32 | 0x4D30D4 | 历史静态声明；当前输入未复验 | 42 |
| UTF | 按精确 UTF-8 字符序列识别名字插入，默认展开与原文的一致，不产生占位符 | UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 46 |
| UTF | 为 0 | UTF-8 | 尚未独立确定 | field meaning unresolved; retain macro arguments; default expansion is a derived view | 62 |
| 品检结果 PASS | UTF-8 BOM、LF、行数、无空行、控制码、姓名、宏及字符基线检查均通过 | UTF-8 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 70 |

## 已记录的结构观察

报告中记载的工具文件名：

- `spiral_csr.py` — verification; 来源行 74.
- `spiral_memoria_unpack.py` — 来源提及，尚未分类; 来源行 79.
- `spiral_memoria_extract.py` — input; 来源行 80.
- `check_text.py` — 来源提及，尚未分类; 来源行 81.
- `nso_x.py` — verification; 来源行 84.

格式与编码词元：

- `Unity` — coverage, input, names, structure, verification; 来源行 4, 25, 84, 88.
- `UTF-8` — coverage, display, failure, fonts, input, names, structure, verification; 来源行 13, 38, 46, 62, 70.
- `RomFS` — input; 来源行 21.
- `TextAsset` — coverage, input, names, structure, verification; 来源行 25.
- `IL2CPP` — 来源提及，尚未分类; 来源行 31.
- `NUL` — display, structure; 来源行 38.
- `NCA` — structure, verification; 来源行 68.
- `ExeFS` — structure, verification; 来源行 68.
- `NSP` — coverage, fonts, input; 来源行 90.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 13, 38, 46, 62, 70; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=11, display=3, failure=2, fonts=2, input=9, names=9, structure=12, verification=9.

历史能力标签： failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Unity | 报告声明 | `document` / 4 |
| 平台封装 | Switch NCA / RomFS / BKTR | 结构段提及 | `section-72` / 80 |
| 运行引擎/宿主 | Unity | 报告声明 | `section-72` / 84 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `BGM` | 字段关系 | L905 对应 adv102.CSR 偏移 44470 | 70 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-3e592a37072a145c-b0e894df` | `spiral_memoria_extract.py` | 参数：--resources, --out, --audit |
| `source-extraction-history-ab6fba2369e49ca1-d6fb1bfb` | `spiral_memoria_unpack.py` | 参数：--source, --keys, --out |
| `source-extraction-history-119a2ea2d2bfaf72-9200ba82` | `_lib/spiral_csr.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-9ca56840d6affb51-7f77a4ed` | `nso_x.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-2819aa1c2a41a47a` | `_lib/spiral_csr.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[unity.md](../../formats/unity.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

