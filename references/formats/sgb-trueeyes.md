# SMILE GAME BUILDER · Littlebird TrueEyes PC 2.0

先核对 [SGBDAT 与 YUKAR 读取链](../../references/formats/smile-game-builder.md)。本版 SGBDAT v1 内有 59 个 v9 和 2 个 v7 SGR，旧版本仅限资源目录。事件按含 defaultDirection 的尾部解析，逐页关联脚本 GUID。用包内文件名和命令偏移联合定位，跨地图可能同偏移。避免重复解包或落地全量媒体。

用 Python 3.10+ 运行 [export_trueeyes.py](../../scripts/extraction/export_trueeyes.py) `data.sgbpack NEW_DIR`。目录须已存在，五个新文件为原名阅读 TXT、lines.jsonl、display.jsonl、members.json 和 manifest.json。只依赖标准库、技能内 _lib/safeio 和摘要锁定的材料库 SGB 读取器。外包、程序和 DLL 的身份在输入盘点时另记。无需配置。索引筛选、偏移、默认名和输出摘要只适用于锁定包。合成测试用 `python -B -m unittest test_trueeyes`。

先区分 MESSAGE 首行姓名和 SPTEXT 名札。本版 SPTEXT 是界面，姓名随正文，`\h[000]` 也出现在句中。用英雄表默认名，不跨页继承。保留斜体正文和注音基底。核对 TELOP 的事件用途，Map_032 有 6 条回忆字幕。按上下文检查是非题，探索行动与操作确认分开。不要按引号正则改写通缉令、异形引号或括号。

PushMessage 展开宏后经 wordWrap、splitByLines(3)。本版窗宽 664 像素，24 像素字体下 28 个全角字末字可超宽，游标到达串长时循环已结束。先保留空行占位，逐三行取页再合并缩进。这里仅有静态页界证据，其他版本须重新核实字号、末字判断和等待控制。
