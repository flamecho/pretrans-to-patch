# 按游戏查提取经验与专用源码

仅提取过文本的游戏也属于资料库范围。先搜索标题或脚本名，再打开命中的
结构卡、引擎详册或源码说明；不需要先阅读全部报告，也不要批量执行旧脚本。

```text
python -B scripts/materials/find.py 游戏名
python -B scripts/materials/find.py extract.py --kind source --limit 30
python -B scripts/materials/find.py --format stcm2l --platform PSP
python -B scripts/materials/find.py --id 材料编号 --json
python -B scripts/materials/find.py --stats
```

搜索支持全半角、标点与空格差异，也检索资源名、字段、opcode 和默认名关键词。标题相似只用于找候选，不能证明同一平台、
同一版本或脚本方言兼容。找不到时尝试较短日文名或精确脚本名，格式未定时
回到[识别资源](../../references/extraction/identify.md)。

## 分层检索

```text
python -B scripts/materials/find.py --engine unity
python -B scripts/materials/find.py --subsystem utage
python -B scripts/materials/find.py --format stcm2l
python -B scripts/materials/find.py --container cpk
python -B scripts/materials/find.py --codec crilayla
python -B scripts/materials/classify.py 游戏名 --json
```

`--engine`只筛运行时；格式、容器和压缩分别筛选。历史关键词仍可普通搜索，
但不充当分类事实。`classify.py`展示肯定、排除、对照与推测及其报告作用域；
跨版本/平台证据保留在各自范围，不因同文档出现而绑定到当前作品。

## 命中后读什么

| 材料类型 | 用途 | 下一步 |
|---|---|---|
| `adapter` | 已参数化并有明确输入合同的专用工具 | 读工具说明，再核对测试及未覆盖范围 |
| `knowledge` | 按游戏/格式提炼的结构事实与限制 | 先核对原始输入，再选对应引擎册和源码 |
| `source` | 实际历史脚本、相邻模块和算法 | 看状态及依赖，需要修改时准备独立副本 |
| `external` | 未附带实现的外部组件或接口 | 按来源说明自行获取，不用同名自制脚本替代 |
| `report` | 本机版本可能保留的原始证据类型 | 公开包不附原报告；不能从结构卡推定已提供报告全文 |

文件归档、静态语法检查、帮助命令通过、合成样例通过、全量原资源提取通过、
游戏运行通过是不同证据。查到源码不代表它覆盖所有屏幕文字或具备原生写回。

## 准备一个独立源码副本

先用 `--id … --json` 查出 `source` 的编号、`namespace`、外部依赖和限制。
准备器默认只显示计划，不修改原资料：

```text
python -B scripts/materials/prepare.py --id 源码编号 --out 新项目源码目录
python -B scripts/materials/prepare.py --id 源码编号 --out 新项目源码目录 --write
```

它会保留项目相对目录，复制已明确关联的相邻模块和配置助手、配置键说明，检查所有源码及配套文件的哈希和目标冲突。
缺少或有歧义的内部模块会列出，不能随便拿另一游戏同名的 `_lib` 替代。
历史动态导入或旁路配置未列全时，先读该来源的说明，再用
`--namespace 来源编号` 准备这一来源的完整树。

副本仍须核对输入资源、控制码、默认名、过滤规则和输出路径。历史阅读器
可能合并软换行、展开姓名、排除回想或输出并框/逐点击两版；这些策略必须
服从本次任务的范围。阅读TXT不能直接当作可写回记录。`historical-reference` 是审阅范围标签，其中也有保留原位置参数的 CLI，
不表示所有入口都被禁用。结合 `interface_status`、`entry_guard` 和来源说明判断；
`protected-historical-source`/`source-only` 入口需要先在副本中适配。不要去掉说明后把它当作通用工具批量调用。

按需继续：[文本提取](../../references/extraction.md) ·
[格式引擎册](../../references/formats/index.md) ·
[依赖获取](../../references/dependencies.md) ·
[记录交接](../../references/extraction/handoff.md)。

## 未收录游戏的相似结构

游戏名没有命中时，先从已观察的签名、记录头、字段、指令或显示控制寻找参考：

```text
python -B scripts/materials/relate.py --signature STCM2L --container CPK --encoding UTF-8
python -B scripts/materials/relate.py --evidence 新项目结构观察.json --json
```

示例参数只用于说明检索方式。结果显示匹配点、冲突和待验证条件，不判定兼容。
接着按[结构迁移流程](../../references/extraction/structural-reuse.md)建立差异表，
复用已证原语，先做小样本只读验证。外层封包、编码和平台不能单独决定内部脚本读者。

## 进一步定位

- [公开结构知识卡](../../references/knowledge/index.md)：先查标题、资源或字段，再读命中卡及格式主册。
- [公开知识卡目录](../../references/knowledge/catalog.json)：保存安全提炼的标题、结构关键词及作用域，不包含原报告或私有事实行。
- 在技能根目录使用 `python -B scripts/materials/query_corpus.py 查询` 搜索公开知识卡；可加 `--engine` 筛明确运行时。公开包不附原报告及私有事实全文，也不提供事实行搜索。



## 工具状态与源码存储

`active` 是当前有明确接口和受限验证的实现；`reference` 表示历史参考，未据日期猜测替代；
`superseded` 只在同用途及具体修复已有证据时填写 `superseded_by`，默认搜索隐藏，
`--include-history` 或精确 `--id` 仍可查阅。替代关系不自动替换旧来源的依赖，也不证明两者输出字节等价。

```text
python -B scripts/materials/find.py asar_reader.py
python -B scripts/materials/find.py asar_reader.py --include-history --json
```

源内容按 SHA-256 单实体保存在 `objects/`；目录保留每条来源身份、`origin_path`、
`restore_relative`、`namespace`、依赖 ID 和配套文件。哈希文件名只是存储名，不能在该目录直接运行。
`prepare.py` 按原名还原来源树并核对每个源及配置的摘要，不导入历史代码。
完全相同的源码不再保存多份物理快照；不同字节、失败尝试和作品参数仍各自保留。

公开源码的原接口元数据位于统一条目的 `source_contract`，未附带源码的处置位于
`source-dispositions.json`。原组件 ID、源码原哈希、配置键、依赖说明和限制仍可查看；
分类使用分层字段，历史 `engine_tags` 不重新变成引擎归属。

## 选择执行接口

先检查精确条目的 `status`、`source_contract` 和未解析依赖。只有经过审阅的
`static-reviewed-cli` / `configuration-required-cli` 可通过统一入口复制后运行：

```text
python -B scripts/materials/run.py 统一source编号 --out 全新源码目录 --config 使用者配置.json -- 原工具参数
```

纯库可在新 Python 进程中调用 `run.load_library(统一source编号, 全新源码目录, 配置文件)`。
加载能力没有放宽原合同：受保护、原生语言、shell、仅参考源码仍须在副本适配；
未解析内部依赖须先解决，外部包按[依赖说明](../../references/dependencies.md)另行取得。
没有直接执行接口的本机历史源码继续使用 `prepare.py`，不在技能归档树中运行。

## 历史接口状态的含义

- `static-library`：静态审阅未发现顶层输入、文件或进程操作；没有据此重验解析行为。
- `parameterized-cli`：保留有主入口保护的原参数解析器，私有路径已参数化。
- `historical-reference`：可能隔离旧顶层动作，也可能保留旧式位置参数；查看 `interface_status`，不能一概称可运行或禁用。
- `external-required`：输入、算法提供方或外部实现须另取；未随附第三方实现不以同名脚本替代。
- `protected-historical-source`：在任何历史顶层动作前停止，先在副本适配。原生语言和 shell 也要另行审阅、编译。

配置只从使用者明确提供的项目读取。环境变量名、配置键和算法提供方符号见精确条目的 `source_contract`。纯库导入不主动读配置；支持的整数键、元组键或字节值使用受限 Python 字面量读取，而不是执行 Python 代码。
源码保留原生签名、格式 XOR 常量、指令、字符映射和动态姓名身份；完整对白、修正/译文表、字体、二进制负载、密钥由使用者另行准备。原接口和限制没有因去重而获得更多验证。

## 直接展开操作与工具合同

先用标题找到材料编号，再只展开需要的一节，不必读取整卡或全部报告：

```text
python -B -X utf8 scripts/materials/query_corpus.py 游戏名 --limit 3
python -B -X utf8 scripts/materials/query_corpus.py --id 来源编号 --show operations
python -B -X utf8 scripts/materials/prepare.py --id 源码编号 --out 新副本 --describe
python -B -X utf8 scripts/materials/prepare.py --id 源码编号 --out 新副本 --write
```

准备副本同时生成 `TOOL-USAGE.md`、`TOOL-CONTRACT.json` 和 `CONFIG-TEMPLATE.json`。
它们解释语法中观察到的参数、配置赋值目标、外部包、未解依赖与停止屏障。
配置模板以 null 留空；键保持原样，不能凭变量名猜测被移除的值或完整译文表。
静态观察到参数不等于接口已通过行为验证；受保护源码仍须在副本中适配。

同名脚本可能来自不同作品/版本；卡中列出的文件名命中是工具候选，优先核对明确的
当前适配器和输入守卫。不要为了运行一个历史构建器而重建旧工作区。
SCR3/KUV只需核对单个脚本结构时，可直接用
[原生结构检查](../extraction/index.md)，保留精确跨度、参数及原始控制，不先套用旧阅读过滤。

## 使用旧版项目脚本

少数脚本沿用原项目的相对目录。只在独立副本中使用。`resources/` 表示自行准备的工具、许可和字体，`project-cases/` 表示当前项目的参数或复现材料。请先检查入口的文件要求和输出路径，再按需适配。

归档文件如需密码，可在当前进程设置 `PRETRANS_ARCHIVE_PASSWORD`，结束后移除。也可以自行解包后直接提供有效文件。不要把密码写入脚本、报告或命令记录。
