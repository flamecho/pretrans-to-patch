# Lovelydoll Wildmachine -Memorial-

结构卡 `c9bce59d5a4ede` · 来源类型`project-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索： PC.
分层分类见下文；普通检索词不作为引擎归属。
版本线索：未索引到；游戏、补丁和工具版本须分别核对。

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| 范围 | 本 Memorial 版资源中的主线、人物分支、坏结局与各结局、差し入れ会話、房间闲谈、茶会与家具互动、叙事通知和序章叙述 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 14 |
| 姓名 | 使用 Hero.sgr 的源码默认名，展开 286 次 \h[000] | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| SGBDAT | 按 16 字节置换及位置减法重建 ZIP，SGR 与字体使用成员层的另一置换 | 16 字节 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 28 |
| YUKAR | 为 YUKAR v9 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 30 |
| event_direction | 报告中的初始化/默认值： False | UTF-8 | 尚未独立确定 | title/build-specific observed value | 32 |
| NET | 按长度完整消费，脚本按 .NET 的 UTF-8 变长字符串与二位打包参数类型读取 | UTF-8 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 32 |
| MESSAGE | 报告中的初始化/默认值： 29 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| DIALOGUE | 报告中的初始化/默认值： 43 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| CHOICES | 报告中的初始化/默认值： 30 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| TELOP | 报告中的初始化/默认值： 44 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| SPTEXT | 报告中的初始化/默认值： 26 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | title/build-specific observed value; 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| 正文分派为 MESSAGE | 29、DIALOGUE=43 的首个字符串，选择为 CHOICES=30 的组计数及后续字符串 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 36 |
| 19 条 TELOP | 44 中收录 13 条剧情叙述或通知，排除 5 条系统说明或署名及 1 条空内容 | 19 条, 13 条, 5 条, 1 条 | 尚未独立确定 | 历史阅读预设分类；完整补丁范围须另行清点 | 36 |
| 本版没有 SPTEXT | 26 命令 | 来源未说明 | 尚未独立确定 | title/build-specific observed value | 36 |
| SplitStringInnerWidth | 按三行装入独立替换页 | 来源未说明 | 尚未独立确定 | 报告给出显示/等待用途；须匹配当前处理函数 | 42 |
| GraphicsCore | 由 GraphicsCore 初始化确定为 24，包内字体为 cinecaption | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 44 |
| 3802 | 3547 MESSAGE 页行 + 3 DIALOGUE 页行 + 239 剧情选项 + 13 叙事条目 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 68 |
| 共享库的事件尾检查通过 | 默认的较新版布局保持原有返回结构，两种布局选错时均拒绝载荷 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 76 |

## 提炼的方法经验

本节提炼可迁移的方法约束，与具体字段/指令合同分开，来源行号用于追证。

- Resolve header variants and coordinate bases from the current binary before applying offsets; compressed-file positions and loaded-module positions require separate mappings. Evidence line(s): 44.

## 已记录的结构观察

资源标识：

- `LDWMM.exe` — input, structure, verification; 来源行 26, 91.
- `common.dll` — input, structure, verification; 来源行 26, 34, 92.
- `SharpKmyCore.dll` — input, structure, verification; 来源行 26, 93.

报告中记载的工具文件名：

- `sgb.py` — 来源提及，尚未分类; 来源行 80.
- `lovelydoll_memorial_extract.py` — 来源提及，尚未分类; 来源行 83.
- `check_text.py` — fonts, verification; 来源行 86.

格式与编码词元：

- `UTF-8` — structure, verification; 来源行 13, 32, 74.

自动归一的关系候选：

- 源姓名/宏标签线索: `シルフィ`；来源行 5; 须与当前源资源及处理函数核对。
- text-encoding: `UTF-8`；来源行 32, 74; 须与当前源资源及处理函数核对。

## 证据边界

各类事实行计数： coverage=7, display=3, failure=2, fonts=5, input=9, names=8, structure=9, verification=13.

历史能力标签： reading-export-reported, failure-or-partial. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

存在作用域受限的运行时声明。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 运行引擎/宿主 | SMILE GAME BUILDER | 报告声明 | `document` / 4 |
| 脚本/字库/数据格式 | YUKA / YUKAR 序列化事件 | 报告声明 | `document` / 4 |
| 脚本/字库/数据格式 | SGBDAT | 报告声明 | `document` / 4 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 补充技术关系

下面是自动提炼的紧凑关系候选，未作人工兼容认证；与主册冲突时按具体版本和消费者重核。

| 对象 | 关系 | 含义 | 来源行 |
|---|---|---|---|
| `MESSAGE` | 字段关系 | 29、DIALOGUE=43 的首个字符串 | 36 |
| `CHOICES` | 字段关系 | 30 的组计数及后续字符串 | 36 |
| `SPTEXT` | 字段关系 | 26 命令 | 36 |

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-extraction-history-6e89743269cdc8e9-2f1e39f8` | `lovelydoll_memorial_extract.py` | 参数：pack, out, --summary, --sources |
| `source-extraction-history-034f4840c1e78b2f-a550afae` | `_lib/sgb.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-extraction-history-13ea902bf74910e4-b28425b2` | `extraction/_lib/sgb.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-0e183e337ba181e5` | `_lib/sgb.py` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-1e146abe7c76785b` | `_lib/sgb.py` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

按已确认资源层选择主册：[smile-game-builder.md](../../formats/smile-game-builder.md)。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

