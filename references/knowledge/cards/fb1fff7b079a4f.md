# 裏語 薄桜鬼 / ～暁の調べ～

结构卡 `fb1fff7b079a4f` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| event.enc 头 = u32 count(158)，表从 0x10 起、12 B/条 | {u32 size / 0x80000000, u32 size2, u32 offset} | u32, 12 B | 0x10, 0x80000000 | 历史静态声明；当前输入未复验 | 26 |
| bit31 | 压缩标志（132 条压缩 / 26 条未压缩） | 132 条, 26 条 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 27 |
| 本作的指令编号与无印版不同 | 台词/选项/人名/无说话人文框全部 +5（枚举表前面多了 5 项） | 5 项 | +5 | title/build-specific observed value | 32 |
| 说话人名 | 证据: 38,945 块，如；主角位为宏 &pcl | 38,945 块 | 0x2d, 0x32 | retain macro arguments; default expansion is a derived view | 38 |
| 无说话人文框 | 证据: 82 块，地の文＋系统消息混合 | 82 块 | 0x2e, 0x33 | 历史静态声明；当前输入未复验 | 39 |
| 一个 0x34 块 | 一次点击 | 来源未说明 | 0x34 | 报告给出显示/等待用途；须匹配当前处理函数 | 47 |
| 0x1612e4 | default-name initialization field | 来源未说明 | 0x1612e4 | retain macro arguments; default expansion is a derived view | 55, 133 |
| 丢弃调试 entry | entry 34（口パクテスト 唇同步/表情管理表, 8606 个文本块） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 57 |
| 0x1c4308 | default-name initialization field | 来源未说明 | 0x1c4308, 0x1612e4 | 历史静态声明；当前输入未复验 | 133 |
| opcode | 为 opcode 0x105 + 资源名，根本不进文本块 | 来源未说明 | 0x105 | 历史静态声明；当前输入未复验 | 144 |

## 已记录的结构观察

资源标识：

- `UMD.cpk` — 来源提及，尚未分类; 来源行 14, 129.
- `eventFileListTbl.dat` — 来源提及，尚未分类; 来源行 16.
- `flag.dat` — 来源提及，尚未分类; 来源行 16.
- `eve_flag.h` — 来源提及，尚未分类; 来源行 16.
- `tutorial.dat` — 来源提及，尚未分类; 来源行 16.
- `chapterSelect.dat` — fonts, names; 来源行 17, 56.
- `book.dat` — failure, fonts; 来源行 18, 95.
- `termItem.dat` — coverage, fonts, structure; 来源行 18, 91.
- `Font*.gim` — fonts; 来源行 18.
- `name_bg.gim` — fonts; 来源行 56.
- `npc_album.dat` — failure; 来源行 95.
- `TextDataEx.bin` — failure; 来源行 95.

报告中记载的工具文件名：

- `urakata_extract.py` — structure; 来源行 5, 119, 123.
- `lzo1x.py` — 来源提及，尚未分类; 来源行 5.
- `termdict_extract.py` — 来源提及，尚未分类; 来源行 93.
- `iso_cut_cpk.py` — 来源提及，尚未分类; 来源行 117.
- `check_text.py` — 来源提及，尚未分类; 来源行 120.

格式与编码词元：

- `ISO9660` — 来源提及，尚未分类; 来源行 13.
- `CPK` — coverage, failure, structure; 来源行 14, 19, 20, 91, 95, 129.
- `GIM` — fonts; 来源行 18, 56.
- `LZO1X` — input, structure; 来源行 28.
- `UTF-8` — 来源提及，尚未分类; 来源行 75.

语法控制线索：

- `@LBA` — 来源提及，尚未分类; 来源行 14.

自动归一的关系候选：


## 证据边界

各类事实行计数： coverage=14, display=3, failure=5, fonts=4, input=6, names=10, structure=15, verification=1.

历史能力标签： 未自动识别到。 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

只有格式或其他层声明；运行时未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 厂商 | Zerodiv | 报告声明 | `section-1` / 3 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-10` / 13 |
| 容器 | CRI CPK | 结构段提及 | `section-10` / 14 |
| 脚本/字库/数据格式 | GIM 图形 | 结构段提及 | `section-10` / 18 |
| 平台封装 | Vita PFS / PKG / SELF | 结构段提及 | `section-10` / 21 |
| 容器 | CRI CPK | 报告声明 | `section-89` / 91 |
| 容器 | CRI CPK | 结构段提及 | `section-112` / 118 |
| 平台封装 | Vita PFS / PKG / SELF | 结构段提及 | `section-112` / 121 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-05d023eda6b2c344-7e237399` | `iso_cut_cpk.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-815604f6f251c741-41ecb44d` | `termdict_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[cri-archives.md](../../formats/cri-archives.md)、[kirikiri-kag.md](../../formats/kirikiri-kag.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

