# Voltage Naninovel：Ukkarikon / 特別捜査 / 最後の恋 / Romance MD

NS / unity-naninovel。保留本作的显示命令、默认名和格式假设；同引擎的其他游戏需要单独验证。

```text
python extract.py tokuso romfs reading.txt --hero 主人公 --audit audit
```

从本目录运行，或向 Python 传入此脚本的完整路径。`source` 是已经合法解包后的资源；
输出和审阅目录须为新路径，并放在输入目录之外。不会解密平台包，也不会启动游戏。
`--audit` 为可选参数；指定时写出本次读取的统计摘要。 请使用未启用 `-O` 的 Python，保留历史格式断言。

## 输入和限制

- 显式选择 ukkari / tokuso / saigonokoi / stc 模式；保留各自已实现的目录、显示配置与选择目标守卫。tokuso/saigonokoi/stc另有角色/元数据身份校验；ukkari主要验证本作已见资源与显示模式，不能据此排除同布局其他游戏。
- 输入为已解包RomFS（或含romfs的游戏目录），需有 Data/StreamingAssets/aa/catalog.json、Switch 资源包（bundle）和 IL2CPP 元数据（metadata）等原资源。
- 读取类型化 Script 托管引用（managed references）与索引，补取章节梗概（ChapterSummary）；不执行 IL2CPP，不调用翻译 API。
- 覆盖已证明的日语剧情、选项、梗概；不是全部系统界面的提取器。动态姓名在阅读视图中用 --hero 展开，rows.jsonl 保留 source_text/source_author 字段。
- stc 是 Romance MD 已解析的 1.0.2 分支，其他游戏按自身角色/资源合同验证。所有版本仍需重核对解析统计。

阅读 TXT 是派生视图，可能展开默认名或合并框内软换行，不能直接作为补丁写回数据。
JSON 记录/审阅文件若含用户自己的原文，应保留在用户项目中，勿提交到本公开库。

依赖：UnityPy。获取方式见[依赖说明](../../../../../references/dependencies.md)。
