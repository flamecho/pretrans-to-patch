# 薔薇に隠されしヴェリテ

结构卡 `beaf77f87ba2fb` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 5.3.5, v1.4.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 引擎 | Unity 5.3.5p5（Media/globalgamemanagers 版本串）+ 自研 ADV 指令流（TKG） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 4 |
| 参数读取 | 第 k 个参数位于 cmd_off + 4 + prm_cursor | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| cmd_off + | size | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 37 |
| len | schema: [u16 len][UTF-8] voiceId ; align2 | u16, UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 47 |
| len | schema: [u16 len][UTF-8] speakerName ; align2 | u16, UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 48 |
| len | schema: [u16 len][UTF-8] bodyText ; align2 | u16, UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 49 |
| CHOICE_JUMP（选项） | [u16 len]key + int16 n + int32[n] | u16 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 62 |
| 编码 | UTF-8 with BOM、纯 LF（CR=0）、U+FFFD=0、无残留 $ @ # % & \ 标记 | UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 129 |
| 命令流自检 | 除 2 个开发残留外，784 个 TextAsset 全部 pos == len（完美铺满） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 131 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Prefer the current typed record and consumer contract over extension, title-family or readable-string similarity; retain unresolved records and coverage evidence. Evidence line(s): 15, 18.

## 已记录的结构观察

资源标识：

- `eboot.bin` — display, input; 来源行 15.
- `*.dll` — display, input; 来源行 15.
- `resources.assets` — input; 来源行 17, 18.
- `games.json` — 来源提及，尚未分类; 来源行 22.
- `psvpfsparser.exe` — 来源提及，尚未分类; 来源行 147.

报告中记载的工具文件名：

- `psarc_extract.py` — input; 来源行 17, 152.
- `list_ta.py` — input; 来源行 18, 153.
- `verite_extract.py` — fonts; 来源行 19, 102, 155.
- `render_glyph.py` — fonts, input; 来源行 100, 103.
- `check_text.py` — names, verification; 来源行 160.

格式与编码词元：

- `Unity` — input, structure; 来源行 4.
- `PSARC` — input; 来源行 17, 151.
- `TextAsset` — 来源提及，尚未分类; 来源行 18, 30, 74, 75, 76, 131, 151.
- `UTF-8` — structure, verification; 来源行 47, 48, 49, 105, 129.
- `AssetBundle` — 来源提及，尚未分类; 来源行 87.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 47, 48, 49, 129; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=7, display=4, fonts=5, input=13, names=2, structure=9, verification=6.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | Unity | 报告声明 | `section-1` / 4 |
| 容器 | Artemis PF / PFS | 结构段提及 | `section-141` / 146 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `size` | 字段关系 | 整条长度, 含 4 字节头 /  byte prm[size-4] | 34 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-dab92272f8fa39f4-0936d85f` | `verite_extract.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-6eaf6e40334931e7` | `_archive/verite/render_glyph.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-7ac96513ca71845e` | `_archive/tmp7/render_glyph.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-80dee80a2da7384c` | `_archive/tmp_hg/list_ta.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-ef6ec192ee0b36e4` | `_archive/verite/list_ta.py` | 保留停止屏障；须在副本适配，未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[artemis.md](../../formats/artemis.md)、[unity.md](../../formats/unity.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

