# Dessert Love PS2：ARC 与明文 ADV DSL

资料层级：单作品已证脚本适配器；MMV是厂商关系。

## 识别：发行方、容器、DSL分开

此构建IMAGE.BIN以ARC空格魔数起，内部script/*.adv是CP932标签脚本。MMV/TiramisuVilla关系不证明其它同厂PC游戏使用相同脚本；即使标签相似，容器和分页可不同。

## ARC与文本入口

头给出成员数、名字表终点和保留字段；16字节索引项关联文件名偏移、大小与2048扇区位置。验证首文件名与名字表首、首数据扇区与表尾、后续sector步长和EOF，不把sector当字节offset。

## 窗状态继承与分支

WINDOW开启消息窗，NAME字段是名札状态，VISIBLE=FALSE不产生可见正文。但已打开窗口后的IF分支也可直接显示文本；不能只取每个WINDOW后第一段。WINDOW/SCRIPT/SELECT/IF/END需结合当前窗口和pending文字处理，演出命令不自动分页。

uranai_aisyou的大窗解释含5～7物理行，属于同一已证消息；sc1540等无引用且控制行被注释的片段须结合调用图裁定，不以文件名或引号数判废稿。选择组题干、文案和跳转分别保存。

## 容量与质量边界

普通窗观察最多4行不等于所有窗口统一4行；TYPE=1大窗另量。VOICE数量可用于核对，不可单独把两条语音当两次点击。原文缺引号留字节/行号依据，不为清警告改写。原报告的篇章范围及排除仅用于当时阅读任务，全汉化另查菜单和系统。

## 适用构建与静态证据

匹配 `IMAGE.BIN` 的 `ARC ` 魔数及 CP932 `script/*.adv` 后，才使用历史
Dessert Love -Sweet Plus- PS2 `SLPM_662.84` 合同。以下内容由提取报告人工提炼，
未建立通用 Marvelous 引擎实现或原生写回器；PC 原作的 SCR／YAM 格式属于另一适配器。

## 归档坐标与成员闭合

ISO 使用 2,048 字节用户扇区。可沿 ISO extent 读取 `IMAGE.BIN`，不必复制整张光盘；
同时记录 ISO 成员基址和归档相对成员偏移，保持两个坐标系独立。

```text
+00  "ARC "
+04  u32 count
+08  u32 nameTableEnd
+0C  u32 reserved
+10  index[count], each 16 bytes:
       u32 nameOff, u32 sector, u32 size, u32 flags
name table:
       NUL-terminated CP932 names; backslash path separators
member data:
       archive-relative offset = sector * 2048
       allocation rounds up to whole sectors
```

已审输入有 15,244 项。索引末端和首个名称位于 `0x3B8D0`；名称表结束于 `0x97FF3`；
首数据扇区为 `0x130`（`0x98000`）。依据当前计数和范围验证这些关系，
不能为其他版本硬编码。核对声明名称表末端前的全部终止符、各扇区范围、
大小与分配量、重叠、标志及末尾分配。

成员类型包括 `.adv` 脚本、`.scn` 布局、`.ini`、`.csv`、`.tm2` 图像、
`.ads` 音频及 `system/font.bin`。脚本 CP932 可读，不能成为完整汉化遗漏
其他载体可见文字的理由。

## 脚本入口、可达性与调试内容

发行入口 `script/mainscript.adv` 包含 `init.adv` 和 `scenario.adv`；
所观察源中的 `script/___mainscript.adv` 是调试入口。
按真实启动流程区分，不能只数下划线。

`scenario.adv` 主要定义选择及 `SCRIPT SRC` 路由；该输入的自由文字是调试注释，
主要叙事位于 `script/sc/sc*.adv`。沿生效包含和分支读取，保留源顺序与分支身份，
清点未访问文件。分号注释掉的引用与有效包含不同。报告记录了两个未用剧情空桩，
但从一条路线不可达，不能证明另一版本或解锁路径也永不使用该成员。

短剧由 `system/minidrama/list.csv` 登记；占卜内容沿 `uranai_main.adv` 进入
`uranai_kyou.adv` 与 `uranai_aisyou.adv`。额外场景不一定以 DLC 命名，
按请求范围收取登记驱动的路径。

## 类型化标签与显示状态

| 标签或字段 | 观察到的用途 | 提取合同 |
|---|---|---|
| `WINDOW` | 开启／配置消息窗口 | 保留属性并建立类型化显示组 |
| `WINDOW VISIBLE=FALSE` | 隐藏窗口状态 | 空的隐藏组不产生正文 |
| `WINDOW NAME` | 说话人／姓名通道属性 | 与内容分别保留 |
| `SELECT TEXT` | 可见选项字段 | 保留目标／条件身份和选择顺序 |
| `SCRIPT SRC` | 包含／控制转移 | 保留精确资源键 |
| `IF COND`, `END` | 分支边界 | 维护流程状态与源选择器 |
| `KEYWORD KEYWORD` | 动态文字槽 | 保留槽身份；只在派生视图展开默认值 |
| `SOUND`, `IMG`, `SCREEN`, `EXP`, `WAIT` | 演出／控制 | 由消费者确定行为；无损数据不统一剥标签 |
| `SAVETITLE`, `SYSTEM`, `DEMO` | 其他状态／UI／控制 | 依显示消费者及当前范围分类 |

历史读取器用 `WINDOW` 和结构分支事件对可见消息分组，另有明确大窗例外：
`uranai_aisyou.adv` 仅开启一次 `TYPE=1` 窗口，之后各 `IF` 分支提供自己的
标题／正文页，不再出现 `WINDOW`。只收 `WINDOW` 紧后文字会漏页；
应建模已打开窗口、活动分支和带文字显示组，不能只用一条标签正则。

已审输入的多数主线组为一到四个物理行，每组一个语音引用。
这些分布支持提取分组，但不证明每个 `WINDOW` 或 `WAIT` 都是运行时点击。
显式等待和源组分别保留；建立匹配组的显示合同后才合并物理软行。
不能为强制四行上限拆开大窗说明。

## 默认姓名与姓名通道

该 PS2 源的行内 `KEYWORD` 槽 `主人公の苗字`、`主人公の名前`，报告默认值为
**瀬口**、**はるか**。无损记录保留槽及参数。阅读视图可显示 **瀬口 はるか**，
但这不是对全部同文出现位置执行原生替换的规则。

`WINDOW NAME` 中的括号标签，包括主角姓名变体和心声标签，属于姓名通道。
历史叙事阅读预设可以隐藏它们，完整补丁仍须盘点说话人资源、姓名输入 UI 和动态名行为。

## 叙事预设与完整补丁范围

历史报告导出闭合为 17,529 条消息加 217 个选择，覆盖该阅读预设下的主线、
七篇短剧和占卜内容。它排除调试／测试脚本、系统 `.scn`、鉴赏／音乐列表、
姓名及纯图片制作人员名单；排除项不能沿用到完整可见文字补丁。
明确记录 `.scn` 布局串、CSV 标签、隐藏／调试状态和图片载体，不能在解析时丢失。

原生写回前证明严格 CP932 字节恢复、标记／属性往返、注释保留、包含／分支身份、
归档分配和扇区放置。译文改长需要重建归档／索引；提取成功不能证明原地写入安全。
运行与字体检查和静态闭合分别记录。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `dessert_extract.py`：在技能目录运行 `python -B scripts/materials/find.py dessert_extract.py --kind source`。

- `iso9660.py`：在技能目录运行 `python -B scripts/materials/find.py iso9660.py --kind source`。

- Dessert Love -Sweet Plus-：结构知识卡。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
