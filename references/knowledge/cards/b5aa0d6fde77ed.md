# Voice

结构卡 `b5aa0d6fde77ed` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| data.xp3 | 大小: 6,632,324 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 22 |
| data.xp3 | 处置: 正文/资源容器，258 成员（下详） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 22 |
| voice.eXe | 大小: 3,244,032 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| voice.eXe | 处置: KiriKiri 运行时，无文本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 23 |
| wuvorbis.dll | 大小: 196,608 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 24 |
| wuvorbis.dll | 处置: Ogg 插件，无文本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 24 |
| readme.txt | 大小: 4,601 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 25 |
| （目录）[JP]Voice | 大小: — | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 26 |
| .ks | 处置: 正文 1：scenario/first.ks | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 32 |
| .tjs | 处置: KAG3 系统脚本（断框判据、无剧情） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 33 |
| .ogg / .wav / .mid | 处置: 语音/音效/BGM，无文本 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 35 |
| .asd | 处置: LineBreak.asd / PageBreak.asd＝点击光标逐帧 @copy 动画（无文本） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 36 |
| .pix | 处置: fgimage/PREVIEW.PIX（图像缓存） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 38 |
| [plc]（1,861 次） | 语义: @p @label @cm：清屏＋点击 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 51 |
| [plc]（1,861 次） | 处理: 框结束（一次点击一行） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 51 |
| [l]（102 次） | 语义: 行クリック待ち（不清屏） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 52 |
| [l]（102 次） | 处理: 同框再一次点击 ＝ 段界 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 52 |
| [p] / [cm] / [er] / [ct] / [endtxt] | 语义: 清屏/清层 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 53 |
| [p] / [cm] / [er] / [ct] / [endtxt] | 处理: 框结束 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 53 |
| [nowait]…[endnowait] | 语义: 名字写在 message0 正文框内（【妹尾】/【亜貴】/【？？？】） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 54 |
| [nowait]…[endnowait] | 处理: 保留并与台词同行（--inline-name） | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 54 |
| plc 宏展开 | 清屏＋点击（1,861 次 [plc]） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数; retain macro arguments; default expansion is a derived view | 57 |
| [l] | 同框再点击（102 次） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 57 |
| 用户口径核对 | 一框多次点击＝99 框（[l]） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 66 |
| 一次点击多框 | 0 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 66 |

## 已记录的结构观察

资源标识：

- `data.xp3` — coverage, display, input, names; 来源行 3, 12, 22.
- `voice.eXe` — input; 来源行 12, 23.
- `wuvorbis.dll` — input; 来源行 12, 24.
- `first.ks` — coverage, display, verification; 来源行 13, 32, 42.
- `cg.ks` — coverage, verification; 来源行 32, 77.
- `end_l.ks` — coverage, verification; 来源行 32, 78.
- `end.ks` — coverage, verification; 来源行 32, 79.
- `staffroll.ks` — coverage, verification; 来源行 32, 79.
- `rclick_tjs21.ks` — coverage, verification; 来源行 32, 80.
- `autoInsertLabel.ks` — coverage, verification; 来源行 32.
- `autoInsertLabel_test.ks` — coverage, verification; 来源行 32.
- `cgv.ks` — coverage, verification; 来源行 32, 80.

报告中记载的工具文件名：

- `voice_extract.py` — 来源提及，尚未分类; 来源行 14, 109, 112, 126.
- `xp3.py` — 来源提及，尚未分类; 来源行 14, 126.
- `check_text.py` — verification; 来源行 88, 115.
- `struct_probe.py` — coverage; 来源行 92, 116.

格式与编码词元：

- `XP3` — coverage, display, input, names; 来源行 3, 12, 14, 16, 22, 28, 108, 126.
- `UTF-8` — coverage, display, names; 来源行 3, 123.

语法控制线索：

- `@staffrolltext` — coverage, verification; 来源行 32, 79, 100.
- `@copy` — display; 来源行 36, 83.
- `@macro` — 来源提及，尚未分类; 来源行 45.
- `@p` — display; 来源行 46, 51.
- `@label` — display; 来源行 46, 51.
- `@cm` — display; 来源行 46, 51.

自动归一的关系候选：

- text-encoding: `UTF-8`；来源行 3; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=14, display=18, fonts=1, input=8, names=6, structure=1, verification=10.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 报告声明 | `table-row-11` / 11 |
| 剧情子系统 | KAG | 报告声明 | `table-row-11` / 11 |
| 容器 | XP3 | 报告声明 | `table-row-12` / 12 |
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 报告声明 | `table-row-23` / 23 |
| 剧情子系统 | KAG | 报告声明 | `table-row-25` / 25 |
| 容器 | XP3 | 结构段提及 | `section-102` / 108 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `PageBreak.asd` | 字段关系 | 点击光标逐帧 @copy 动画（无文本） | 36 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-121da4afcb86318a-5200002c` | `voice_extract.py` | 参数：--xp3, --out, --verify |
| `source-extraction-history-ac2912e048bfaab9-c7b893d8` | `struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-bac648ff0f1df0cd-b78294cc` | `extraction/struct_probe.py` | 参数：paths, -v/--verbose, --limit, --kind |
| `source-extraction-history-c342b35e520ad717-f54c0098` | `xp3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-3be8f95887fdab22` | `_archive/shinoda/xp3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-da7300cf40e829b7` | `_archive/crimson/xp3.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[kirikiri-kag.md](../../formats/kirikiri-kag.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

