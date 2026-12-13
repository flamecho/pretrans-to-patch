# 神足町人妖譚 ~迷イ子ノ章~

结构卡 `66fbdbfeb7217b` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| .xtx（纯 cp932 配置表） | 处置: 剔（charaname/namecol/selist/bgmlist/cglist… 非叙事） | cp932 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 26 |
| .fxf（引擎 UI 脚本） | 处置: 剔（init2/ 引擎 UI，无正文） | 来源未说明 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 27 |
| 头（0x00–0x40） | [u32 0x20][u32 0x66660001][u32 0x55550001][u32 0] ＋ 4×(u32 count ＋ u32 base) | u32 | 0x00, 0x40, 0x20, 0x66660001, 0x55550001 | 历史静态声明；当前输入未复验 | 56 |
| 字符串记录 = [data][NUL][垃圾填充至 4 字节边界] | 每条串起点落在池起点所在的 4 字节网格上 | NUL, 4 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 58 |
| NUL | 按 4 字节网格行走（读到 NUL | 4 字节, NUL | 尚未独立确定 | 历史静态声明；当前输入未复验 | 65 |
| vndb | 为 千世（vndb c49534 外部依据：本作主人公 Nameable，游戏内 charaname.xtx 仅 名前なし 占位板、无默认名 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; retain macro arguments; default expansion is a derived view | 76 |
| 4. 内联控制码 | ［Nよみ］（注音） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 77 |
| given | 为 千世（given name，去姓） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 77 |
| 主角 | 千世（#名 宏 4,075 行，已解析为 vndb canon的 given name | 4,075 行 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 82 |
| Nameable | 为 Nameable（玩家可改名），游戏内 charaname.xtx 无默认名，故取 vndb 外部依据 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 82 |
| 名札自举 | 从池1 数据挖 <core>\r\n | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 84 |
| 平铺消息池，一消息 | <名>\r\n<正文> = 一文本盒 = 一次点击 = 一行 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 89 |
| 注 | 名 宏已解析为 千世（given name，去姓 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 105 |
| vndb | 为，用户定仅取 given name | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 105 |

## 已记录的结构观察

资源标识：

- `Midori_route1.spt` — structure; 来源行 96.

报告中记载的工具文件名：

- `check_text.py` — names, verification; 来源行 5, 109.
- `koutari_extract2.py` — structure; 来源行 17, 71, 117.
- `asakiyumemishi_psp_extract.py` — structure; 来源行 71.
- `koutari_audit.py` — verification; 来源行 118.
- `koutari_extract.py` — structure; 来源行 119.

格式与编码词元：

- `UTF-8` — 来源提及，尚未分类; 来源行 4.
- `CP932` — 来源提及，尚未分类; 来源行 26.
- `NUL` — names, structure; 来源行 58, 62, 65.

语法控制线索：

- `\r` — coverage, display, names, structure; 来源行 77, 84, 89.
- `\n` — coverage, display, names, structure; 来源行 77, 84, 89.

自动归一的关系候选：

- xor-byte-key: `0xFF`；来源行 55; 须与当前源资源及处理函数核对。
- 源姓名/宏标签线索: `千世`；来源行 82; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=9, display=5, failure=2, input=2, names=12, structure=19, verification=5.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | System-NNN | 报告声明 | `section-1` / 3 |
| 歧义后缀/词元 | .spt（后缀线索） | 报告声明 | `table-row-25` / 25 |
| 运行引擎/宿主 | System-NNN | 报告声明 | `section-53` / 53 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `0x30` | 字段关系 | 魔术字 SPTHEADER0 | 55 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-29f80415236bbb05-f3dec604` | `koutari_extract2.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-4298cec07265a713-f6296f10` | `asakiyumemishi_psp_extract.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[system-nnn.md](../../formats/system-nnn.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

