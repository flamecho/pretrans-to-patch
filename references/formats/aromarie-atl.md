# ATL 剧情数据库：SQLite 指令与显示顺序

本页处理《月ノ光太陽ノ影》及其附加篇已经证实的 ATL/SQLite 剧情层。Aromarie 是作品品牌，不能用品牌将其他游戏自动归入此格式；《蝶の毒 華の鎖》两份旧候选实际采用 XP3/KAG。

## 最短识别与读取路线

先只读检查 `scene.db` 的 SQLite 头和表结构，再核对程序中的 SQL。已证程序按 `sceneId,lineNo` 找指令，以 `ORDER BY type,param` 执行同一行号的记录，并按 `phrase` 拼接 `talkText`。这个执行依据比数据库物理行序或文本池序可靠。

`script.axr` 的 AXRe 封装在该输入中属于资源扩展回退链，正文已存在于 `scene.db`。没有必要为了提取正文先逆向全部媒体容器，但应核对 `system.db`、用户初值库和系统显示字段是否属于本次完整汉化范围。

## 记录身份与连接键

正文身份至少包含 `sceneId, lineNo, type, param, talkId, phrase`。不能仅以 `talkId` 连接不同场景，也不能把一条 `phrase=0` 当作整句。

1. 由 `line.type=1` 的 `param` 定位该场景 `talkId`。
2. 取同场景同 `talkId` 的全部 `talkText`，按 `phrase` 排序。
3. 名框模板和 `target` 单独保留，不能让语音文件名或编辑器 AtomTable 混入正文。
4. `line.type=6` 引用 choiceId；选项按 `no` 排列，保留 `eval` 和分支目标。
5. 对未引用 talkText、找不到目标的 line 和未被引用 choice 分别出差异表。

## 不能机械取最大 param

附加篇报告发现同一 `lineNo` 上的两个 `type=1` 记录，运行时按排序后写覆盖，语音也由旧录音批次变为新录音批次。这个证据支持该批记录的阅读视图保留生效稿；它不等于任意数据库都可以 `MAX(param)`。

新输入必须先证明中间写入不触发显示、等待或日志；结构化记录仍保留被覆盖记录及其原身份。条件互斥的同文选项也只能在阅读投影中折叠，不能删除两个原始条件分支。

## 姓名、清洗与写回风险

`%NAxx%` 的值取自初始化和变量表。名框空模板可回退到 `target`，旁白槽可初始化为空；这些状态必须逐槽区分。历史阅读稿隐藏名框、展开默认名和删去样式码，不代表原数据库字段可以被这些显示结果覆盖。

制作补丁时保持表主键、条件、脚本字段和行序不变，先验证数据库无修改重建或等价打开，再检查每个更新字段的读取结果。此处报告建立了提取与版本回归，没有提供跨所有 ATL 构建的通用写回器。

## 字段、算法与显示参考

### SQLite 表

以 scene.db 及运行时 SQL 确认格式，资源 AXRe 与文本库分别处理。

| 表 | 用途 |
|---|---|
| line | sceneId、lineNo、type、param 指令序列 |
| talk / talkText | talkId 关联、话者与按 phrase 排序的正文片段 |
| choice | choiceId、no、text、eval 与分支目标 |
| scene / next | 场景信息与跳转 |
| talkCode / talkVoice / AtomTable | 演出、语音、编辑器池，不直接作为正文 |

### 执行与显示

匹配枚举中 type=1 引用 talk，type=6 引用 choice；其余类型按调用解释。
同一 talk 的 phrase 先按序拼接；choice 按 no 读取，并保留显示条件。
同 lineNo 可有多条指令，按运行时 ORDER BY type,param 执行。只有已证明中间状态不显示且后写替换时才折叠；不能一律取最大 param。
未引用 talkText 与场景菜单标题分别核对，不为补池覆盖加入正文。

### 姓名与条件

talk.name 是名框模板，可回退到 target。正文 `%NAxx%` 的槽位、初值及空值取自 NameEditOnStart 与 VariableTable。
不保存固定姓名值。互斥同文选项仅在条件证明为替代版本后折叠，跨事件重复仍保留。

## 资料与工具定位

通过[材料检索](../../scripts/materials/index.md)查下列证据编号或工具名，打开命中的结构卡与输入说明；选择来源后在新目录准备源码及同源依赖。

| 证据编号 | 作品或记录 |
|---|---|
| `knowledge-790bc873b848bd` | 月ノ光太陽ノ影 |

工具检索词：`moon_atl_extract.py`。工具归档、帮助检查、原资源提取、原生写回和游戏运行是不同验证层级；以选定来源的当前状态为准。

原报告的历史阅读排除项不缩减本次完整汉化范围；文字、姓名、选择、系统及资料载体按当前任务分别检查。
