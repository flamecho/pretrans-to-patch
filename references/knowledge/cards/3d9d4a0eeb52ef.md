# 歌姫と王様

结构卡 `3d9d4a0eeb52ef` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 歌姫と王様\歌姫と王様.exe | 大小: 225,862,787 B | 225,862,787 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 9 |
| 歌姫と王様\live.dll | 大小: 425,984 B | 425,984 B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 10 |
| 歌姫と王様\<乱码名>.txt | 大小: 4,807 B | 4,807 B, UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 11 |
| 歌姫と王様\<乱码名>.txt | 处置: 同梱 ReadMe（UTF-8）：证实引擎 Livemaker、社团 FIM FARUM、18 禁 | 4,807 B, UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 11 |
| 断框（一次点击 ＝ 一行） | TWdOpeReturn.break_type（L0） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 36 |
| LINE(0) | 框内换行 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| PAUSE(\x01PAUSE 事件) | 同框、不换页 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 37 |
| 0x07 | default-name initialization field | 来源未说明 | 0x07 | inferred, requires consumer confirmation | 54 |
| 字数 | TWdChar 206,239 ＋ 选项/默认名替换/双版合并行重复 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 87 |

## 已记录的结构观察

资源标识：

- `live.dll` — 来源提及，尚未分类; 来源行 10.

报告中记载的工具文件名：

- `check_text.py` — verification; 来源行 89, 93, 128.
- `livemaker_utahime.py` — coverage, names; 来源行 119, 126.
- `livemaker_extract.py` — coverage; 来源行 120.
- `struct_probe.py` — 来源提及，尚未分类; 来源行 130.

格式与编码词元：

- `PE` — input, verification; 来源行 9, 19.
- `UTF-8` — coverage; 来源行 11, 62.
- `LSB` — coverage, display, input, names, structure, verification; 来源行 13, 23, 27, 29, 44, 52.
- `zlib` — 来源提及，尚未分类; 来源行 22.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 62; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=19, display=4, input=10, names=9, structure=13, verification=11.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | LiveMaker / LiveNovel | 报告声明 | `table-row-10` / 10 |
| 运行引擎/宿主 | LiveMaker / LiveNovel | 报告声明 | `section-16` / 18 |
| 脚本/字库/数据格式 | LiveMaker LSB / TpWord | 报告声明 | `section-16` / 18 |
| 压缩/变换 | zlib / DEFLATE | 报告声明 | `section-16` / 22 |
| 脚本/字库/数据格式 | LiveMaker LSB / TpWord | 报告声明 | `section-25` / 38 |
| 脚本/字库/数据格式 | LiveMaker LSB / TpWord | 报告声明 | `section-59` / 66 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `name` | 字段关系 | 正文内名札 | 98 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-ac2912e048bfaab9-c7b893d8` | `struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-bac648ff0f1df0cd-b78294cc` | `extraction/struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-c16b721e06210c7a-b9fae833` | `livemaker_extract.py` | 参数：--exe, --out, --dual-pause, --inline-placeholder, --split-line, --verify |
| `source-extraction-history-199f82aeb4e858c8-9999bb71` | `livemaker_utahime.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[livemaker.md](../../formats/livemaker.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

