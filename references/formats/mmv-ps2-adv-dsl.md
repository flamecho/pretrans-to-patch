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

## 字段与方言合同

以下契约针对 PS2《Dessert Love -Sweet Plus-》`SLPM_662.84`：先匹配 `IMAGE.BIN` 的 `ARC ` magic 和 CP932 `script/*.adv`。它是从静态提取经验提炼的单作方言，不能据此认定通用 Marvelous 引擎实现或原生写回能力；PC 原作的 SCR/YAM 另用适配器。

## 归档坐标与成员闭合

ISO 使用 2,048 字节用户扇区。可通过 ISO extent 读取 `IMAGE.BIN`，无需先展开整盘；同时记录 ISO 成员基址和归档内成员偏移，保持坐标系独立。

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

该输入有 15,244 条索引，索引结束与首名称为 `0x3B8D0`，名称表结束为 `0x97FF3`，首数据扇区 `0x130`（`0x98000`）。根据当前数量与 extent 验证关系，不对其他版硬编码。检查所有名称在声明表末前终止、每个扇区范围、大小与分配、重叠、标志及尾部分配。

成员包括 `.adv` 脚本、`.scn` 布局、`.ini`、`.csv`、`.tm2` 图像、`.ads` 音频及 `system/font.bin`。脚本可读 CP932 不能成为完整汉化遗漏其他载体可见文字的理由。

## 脚本入口、可达性与调试内容

零售入口 `script/mainscript.adv` 包含 `init.adv` 和 `scenario.adv`。该源中 `script/___mainscript.adv` 是调试入口。按真实启动流区分，不仅看下划线数。

`scenario.adv` 主要定义选项及 `SCRIPT SRC` 路由；该输入中自由文本是调试注释，主要剧情位于 `script/sc/sc*.adv`。跟随启用 include 与分支，保留源顺序/分支身份，并清点未访问文件。分号注释引用与活跃 include 不同。该版识别两个未用剧情空桩，但单路线不可达，不能证明另一版或解锁路径永不使用。

短剧通过 `system/minidrama/list.csv` 注册；占卜由 `uranai_main.adv` 进入 `uranai_kyou.adv` 与 `uranai_aisyou.adv`。附加场景不一定命名为 DLC，应按任务范围收集注册驱动路径。

## 类型化标签与显示状态

| 标签/字段 | 已观察作用 | 提取契约 |
|---|---|---|
| `WINDOW` | 打开/配置消息窗 | 保留属性，开始类型化显示组 |
| `WINDOW VISIBLE=FALSE` | 隐藏窗口状态 | 不从空隐藏组生成正文 |
| `WINDOW NAME` | 说话者/姓名通道属性 | 与正文分开 |
| `SELECT TEXT` | 可见选项字段 | 保留目标/条件身份及顺序 |
| `SCRIPT SRC` | include/控制转移 | 精确保留资源键 |
| `IF COND`、`END` | 分支边界 | 维护流程状态与源选择器 |
| `KEYWORD KEYWORD` | 动态文字槽 | 保留槽身份，仅在派生视图展开默认值 |
| `SOUND`、`IMG`、`SCREEN`、`EXP`、`WAIT` | 演出/控制 | 从使用方判断；无损数据不统一剥标签 |
| `SAVETITLE`、`SYSTEM`、`DEMO` | 其他状态/UI/控制 | 按显示使用方及当前范围分类 |

历史读取器按 `WINDOW` 加结构分支事件分组。已知大窗例外是 `uranai_aisyou.adv`：只打开一次 `TYPE=1` 窗口，之后每个 `IF` 分支独立提供标题/正文页，不再发 `WINDOW`。只采集紧接 `WINDOW` 的文字会漏页。应建模已打开窗口、活跃分支和含文字显示组，不以单个正则表达式处理全部标签。

主线组多为一至四物理行，每组一个语音引用。这些分布支持提取分组，但不能证明每个 `WINDOW` 或每个 `WAIT` 都是运行时点击。显式等待与源组分别保留；匹配组显示契约确立后才折叠物理软行。不能强迫大窗说明拆成四行上限。

## 默认姓名与姓名通道

该 PS2 源内联 `KEYWORD` 槽 `主人公の苗字` / `主人公の名前` 分别有默认姓和名。无损记录保留槽及参数；阅读视图可以展开两槽并加阅读用分隔，但不能作为全局原生替换这些姓名字符串的规则。

`WINDOW NAME` 中带括号标签，包括主角姓名变体与心声标签，属于姓名通道。历史剧情阅读预设可以隐藏这些标签，完整补丁仍须清点说话者资源、姓名输入 UI 与动态姓名行为。

## 阅读预设与完整补丁范围

历史输出为 17,529 条消息和 217 个选项，涵盖主线、七个短剧与占卜；排除调试/测试、系统 `.scn`、画廊/音乐列表、姓名和纯图像演职员表。这些排除项不继承为完整可见文字补丁范围。显式记录 `.scn` 布局串、CSV 标签、隐藏/调试状态和图像载体，不能在解析时丢弃。

原生写回前，证明严格 CP932 字节恢复、token/属性往返、注释保留、include/分支身份、归档分配与扇区放置。译文长度改变需要重建归档/索引；提取成功不能证明原位写入安全。运行和字体检查与静态闭合分开。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `dessert_extract.py`：在技能目录运行 `python -B scripts/materials/find.py dessert_extract.py --kind source`。

- `iso9660.py`：在技能目录运行 `python -B scripts/materials/find.py iso9660.py --kind source`。

- [Dessert Love -Sweet Plus-：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
