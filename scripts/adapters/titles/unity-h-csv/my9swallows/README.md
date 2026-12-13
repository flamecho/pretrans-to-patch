# My9Swallows TOPSTARS LEAGUE

NS / unity-h-csv。保留本作的显示命令、默认名和格式假设；同引擎的其他游戏需要单独验证。

```text
python extract.py source output.txt --audit audit
```

从本目录运行，或向 Python 传入此脚本的完整路径。`source` 是已经合法解包后的资源；
输出和审阅目录须为新路径，并放在输入目录之外。不会解密平台包，也不会启动游戏。
`--audit` 为可选参数；指定时写出本次读取的统计摘要。 请使用未启用 `-O` 的 Python，保留历史格式断言。

## 输入和限制

- 输入为已解包并汇集*.h、STORYFLOW.csv、CHOICE.csv、可选DICT.csv/DICT_BASEBALL.csv的目录。仅附解析代码，不附游戏.h文件。
- 以STORYFLOW列出的脚本排序，SET_TALK第五参数为正文；CHOICE_JUMP对应CHOICE第四列。只处理本作已见单行调用形状，不是完整C预处理器或DSL执行器。
- 历史阅读策略让同一choice group只在首次引用处输出，摘要列出未引用选项、未列flow脚本及缺失flow脚本；此策略不适用于逐来源补丁记录，也不能证明全界面覆盖。
- 正文中的\与后续全角缩进按本作软换行合并；默认主人公符号原样保留，后续翻译需另证其宏含义。

阅读 TXT 是派生视图，可能展开默认名或合并框内软换行，不能直接作为补丁写回数据。
JSON 记录/审阅文件若含用户自己的原文，应保留在用户项目中，勿提交到本公开库。

仅使用 Python 3.11+ 标准库。
