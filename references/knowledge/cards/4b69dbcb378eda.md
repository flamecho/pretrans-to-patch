# Daytime and Night

结构卡 `4b69dbcb378eda` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| [plc]（宏） | 引擎实现: マクロ.ks：[l]\ [label]\ [ct]\  /  等点击＋清屏  /  页界（一次点击＝一行）  /  4,366 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数; retain macro arguments; default expansion is a derived view | 47 |
| [l] | 引擎实现: l :（MainWindow）; showLineBreak() ; conductor.wait(click)（L4068） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 48 |
| [l] | 语义: 等点击、不清屏 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 48 |
| [l] | 提取处理: 段界 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 48 |
| \（行末）  /  KAG 的改行记号  /  排版换行  /  删除该字符（不当正文、不当边界）  /  每行几乎都有 | 记号: \（行末）  /  KAG 的改行记号  /  排版换行  /  删除该字符（不当正文、不当边界）  /  每行几乎都有 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 49 |
| [p] / [np] | 语义: 点击＋清屏 | 来源未说明 | 尚未独立确定 | title/build-specific observed value; 报告给出显示/等待用途；须匹配当前处理函数 | 50 |
| [p] / [np] | 提取处理: 页界（本作 0 处，全用 plc） | 来源未说明 | 尚未独立确定 | title/build-specific observed value; 报告给出显示/等待用途；须匹配当前处理函数 | 50 |
| [s] | 引擎实现: s : ; return -1（実行停止） | 来源未说明 | 尚未独立确定 | inferred, requires consumer confirmation; ordering/interpretation constraint reported | 51 |
| [s] | 语义: 停下等用户动作 | 来源未说明 | 尚未独立确定 | inferred, requires consumer confirmation; ordering/interpretation constraint reported | 51 |
| [s] | 提取处理: 收段（已显示的字不可能与之后同屏） | 来源未说明 | 尚未独立确定 | inferred, requires consumer confirmation; ordering/interpretation constraint reported | 51 |
| [間]（宏） | 引擎实现: \ ＋ [wait time=%time\ / 700]  /  改行＋停顿，不点击  /  合并  /  1,535 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数; retain macro arguments; default expansion is a derived view | 52 |
| [名前]/[名後]（宏） | 引擎实现: font color/size/bold ＋ nowait ＋ hr repage=false×2 ＋ locate（名前）；endnowait＋resetfont＋locate（名後） | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 53 |
| [名前]/[名後]（宏） | 语义: 名字画在同一 message0 层（只改字体/位置） | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 53 |
| [名前]/[名後]（宏） | 提取处理: 名字文本照收，与台词接同行 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 53 |
| [選択肢]/[選択済み]（宏） | 语义: 文字选项 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 54 |
| [選択肢]/[選択済み]（宏） | 提取处理: 按 link…endlink 取文本、插在 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 54 |
| [ct]/[cm]/[er] | 引擎实现: 清屏 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 55 |
| [ct]/[cm]/[er] | 语义: 清屏（非点击） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 55 |
| [ct]/[cm]/[er] | 提取处理: 缓冲区非空 ; 先收页 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 55 |
| [立ち絵]/[ロク顔]/[同時替え]/[メッセージ出現] 等 | 语义: 换立绘/CG，内部含清屏 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 56 |
| [立ち絵]/[ロク顔]/[同時替え]/[メッセージ出現] 等 | 提取处理: 由其体内的 ct/er 触发收页（此时缓冲区通常已空） | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 56 |
| 2.1 [plc] | 一次点击的证明（两条独立证据） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 58 |
| 1. 宏体 | @macro name="plc" ＝ [l]\ [label]\ [ct]\ | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 60 |
| 组合语义 | 点击后清屏，即一屏结束 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 61 |
| 2. [l] 确实是真点击 | showLineBreak() 在 canIgnoreL() 为假时执行 conductor.wait(%[click:…]) | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 62 |
| chNonStopToPageBreak | 报告中的初始化/默认值： false | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 64 |
| KAG | 是改行（与 [r] 同级，不点击） | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 72 |
| L0 | schema: 断框判据：L0 —— 宏 plc 展开为l（等点击）＋ ct（清屏）; 一次点击、一个文本框； | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数; retain macro arguments; default expansion is a derived view | 80 |
| 4. 名札 | 同一 message0 层内换字体/坐标，保留接同行 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 92 |
| link | 按位插入 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 227 |

## 已记录的结构观察

资源标识：

- `daytime_and_night.iso` — 来源提及，尚未分类; 来源行 7, 25.
- `data.xp3` — input; 来源行 8, 27, 38, 39, 199.
- `*.ks` — 来源提及，尚未分类; 来源行 9.
- `Night.exe` — input; 来源行 24.
- `night.exe` — 来源提及，尚未分类; 来源行 33.
- `extrans.dll` — 来源提及，尚未分类; 来源行 34.
- `krflash.dll` — 来源提及，尚未分类; 来源行 34.
- `krmovie.dll` — 来源提及，尚未分类; 来源行 34.
- `wuvorbis.dll` — 来源提及，尚未分类; 来源行 34.
- `systembutton3.ks` — 来源提及，尚未分类; 来源行 153.
- `rclick_tjs21.ks` — 来源提及，尚未分类; 来源行 153.
- `ZoomRot.ks` — 来源提及，尚未分类; 来源行 153.
- `oldMovie.ks` — 来源提及，尚未分类; 来源行 153.
- `snow.ks` — 来源提及，尚未分类; 来源行 153.
- `rain.ks` — 来源提及，尚未分类; 来源行 153.
- `autoInsertLabel.ks` — 来源提及，尚未分类; 来源行 153.
- `gvolume.ks` — 来源提及，尚未分类; 来源行 153.
- `first.ks` — coverage; 来源行 154.

报告中记载的工具文件名：

- `check_text.py` — verification; 来源行 14, 175, 217.
- `xp3.py` — 来源提及，尚未分类; 来源行 38.
- `ks_kag_text.py` — display, failure; 来源行 213, 221.

格式与编码词元：

- `ISO9660` — 来源提及，尚未分类; 来源行 7, 25.
- `XP3` — input; 来源行 8, 27, 38, 39, 199, 204, 237.
- `zlib` — input; 来源行 8, 38.
- `CP932` — 来源提及，尚未分类; 来源行 9.

语法控制线索：

- `@macro` — display; 来源行 60, 223.
- `@open` — 来源提及，尚未分类; 来源行 192.
- `@endmacro` — 来源提及，尚未分类; 来源行 223.

## 证据边界

各类事实行计数： coverage=28, display=26, failure=2, fonts=5, input=3, names=6, structure=2, verification=14.

历史能力标签： reading-export-reported. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 报告声明 | `table-row-5` / 5 |
| 剧情子系统 | KAG | 报告声明 | `table-row-5` / 5 |
| 容器 | XP3 | 报告声明 | `table-row-8` / 8 |
| 压缩/变换 | zlib / DEFLATE | 报告声明 | `table-row-8` / 8 |
| 平台封装 | ISO9660 / 光盘扇区 | 结构段提及 | `section-21` / 25 |
| 容器 | XP3 | 结构段提及 | `section-21` / 27 |
| 剧情子系统 | KAG | 结构段提及 | `section-21` / 31 |
| 运行引擎/宿主 | 吉里吉里 / KiriKiri | 结构段提及 | `section-21` / 33 |
| 剧情子系统 | KAG | 报告声明 | `table-row-49` / 49 |
| 容器 | XP3 | 结构段提及 | `section-196` / 199 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-0c6b6c0b4f7a8cb6-dd2beb6a` | `ks_kag_text.py` | 参数：dir, out, --mode, --only, --macros, --order, --exclude, --macro-text |
| `source-extraction-history-c342b35e520ad717-f54c0098` | `xp3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-3be8f95887fdab22` | `_archive/shinoda/xp3.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-da7300cf40e829b7` | `_archive/crimson/xp3.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[kirikiri-kag.md](../../formats/kirikiri-kag.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

