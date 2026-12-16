# 有明确边界的格式适配器

以下Python 3.11+工具仅依赖标准库。配置必须由当前资源读取器和显示消费者证明，
配置本身不是格式探测结果。工具不执行输入代码，输出必须是新文件。
不附游戏原脚本、译文、作品固定参数、第三方实现或运行依赖。测试中若需要文件，
用 `VN_TEST_TMPDIR` 指定已登记的全新合成测试目录，按该任务的授权另行收尾。

| 工具 | 输入与输出 | 已支持范围 | 拒绝和未覆盖 |
|---|---|---|---|
| [csr_grouped.py](csr_grouped.py) | CSR 字节与显式指令码配置→绑定源身份的JSON；精确文字替换→重建CSR。 | `CSR1.00\0`、小端u32代码偏移、有序标签ID/相对偏移表、双字节指令码、定长载荷及带固定前后段的NUL结尾UTF-8串。标签定义与目标ID由配置声明。 | 未知指令码、截断、未证C0、无效UTF-8、重复/未定义标签、标签偏移错位、源/配置哈希过时及原文不符均拒绝。不支持直接字节地址跳转重定位、外层压缩、混合编码、任意尾部；不声称游戏加载通过。 |
| [taskforce_tokens.py](taskforce_tokens.py) | 已解包CP932成员与配置→逐行分类和消息标记；可选策略另派生阅读行。 | LF/CRLF、空行结束消息、可选单字符名札标记与 `speaker,voice` 头、显式命令/注释/宏注册表。保留范围、原字节和哈希。 | 未知ASCII语句、消息内混入语句、裸CR、错CP932、NUL/未证控制、空/重复名头或歧义前缀拒绝。不解DXArchive、不执行、不抄图片选项、不推调用顺序、不通吃ASCII台词或括号姓名方言，也不提供原生写回。 |
| [qoo_psp_ks.py](qoo_psp_ks.py) | CP932 KS 与显式规则→命令/标签源范围、异常、宏/内联账及受限投影。 | MESSAGE/BACKLOG 块、CRCRLF、引号内分号/右括号、显式允许的开标签尾随异常。 | 未证内联、未填 PRINT、未知语句、重复属性、未闭合块、错编码、已有输出拒绝；不是原生 parser、点击判定器、成品生成器或写回器。 |

## CSR检查与受限写回

```text
python -B scripts/adapters/csr_grouped.py inspect source.csr --profile profile.json --out records.json
python -B scripts/adapters/csr_grouped.py rewrite source.csr --profile profile.json --edits edits.json --out revised.csr
```

配置 schema 1必须含`commands`。`op`是四位十六进制；`kind: fixed`声明`bytes`，
可在载荷中指定`label_id_offset`或`target_id_offset`，恰有一种指令码定义标签。
`kind: text`声明`prefix_bytes`、`suffix_bytes`；可选`target_id_offset`相对 NUL 后的 suffix。
这些ID为小端u32。`allowed_text_controls`逐项列允许的C0码点1..31，其余拒绝。
没有预选指令码表；配置须覆盖当前完整流，不猜宽度吞未知字节。

下面是合成配置示例，不对应任何用户游戏：

```json
{
  "schema": 1,
  "allowed_text_controls": [1],
  "commands": [
    {"op": "0602", "kind": "fixed", "bytes": 4, "label_id_offset": 0},
    {"op": "0100", "kind": "fixed", "bytes": 4, "target_id_offset": 0},
    {"op": "0601", "kind": "text", "prefix_bytes": 0, "suffix_bytes": 0},
    {"op": "0411", "kind": "text", "prefix_bytes": 1, "suffix_bytes": 4, "target_id_offset": 0}
  ]
}
```

修改文件使用`schema: csr-text-edits/1`，包含本次检查的`source_sha256`、
`profile_sha256`和`replacements`内的`index/before/after`。index 是包含非文本命令的
原生记录索引，每项 before 必须精确相同，不能从阅读TXT行号或同文去重表构建。

写回只修改选定字符串和标签表相对偏移，重新解析核对指令码顺序、目标/旗标/不透明字节、
标签ID及顺序，再逆向恢复完整原字节。inspect 也进行逐字节原样重建。
这只证明配置限定子集，不证明另一个方言或实际引擎接受。

## CP932消息与阅读投影

```text
python -B scripts/adapters/taskforce_tokens.py source.txt --profile profile.json --out tokens.json
python -B scripts/adapters/taskforce_tokens.py source.txt --profile profile.json --reading-policy policy.json --out with-reading.json
```

配置须显式包含下列每个字段，注册表可为空。`allow_assignments`只接受工具限定的
标识符/可选括号索引与等号形式，不验证表达式；语句分类仍需调用方证明方言。

```json
{
  "schema": 1,
  "name_mark": "○",
  "commands": ["WAIT"],
  "comment_prefixes": ["//", "#"],
  "macro_prefixes": ["@"],
  "allow_assignments": true,
  "strip_body_indent": false
}
```

逐行账目保留精确字节、偏移、长度、哈希、解码及角色。消息范围包含物理行尾，
空分隔行也保留。没有名头的消息不继承上个姓名，原姓名/声音键不改写。
`strip_body_indent`仅在原生行为已证时去正文前ASCII空格/tab；全角空格及尾空白保留。
名头本身可以另有缩进，原始来源仍保留。

可选阅读策略为`{"schema":1,"remove_sequences":[],"aliases":{}}`。
删除序列和显示别名需有独立显示证据，工具不发现这些规则。派生阅读行连接同一标记的
物理软行并按策略冠名，保留可见空白、标点及尾tab；源标记不变。
同一删除序列多次出现不产生额外消息/点击。阅读投影不是写回输入或原生页数证明。

## Qoo KS源扫描

```text
python -B scripts/adapters/qoo_psp_ks.py input.ks --profile rules.json --out new-records.json
python -B scripts/adapters/qoo_psp_ks.py --help
```

从 [`qoo_psp_ks.profile.json`](qoo_psp_ks.profile.json) 准备规则：
`blocks` 固定为已审的 MESSAGE/BACKLOG；`ignored_opening_tails` 按块名列原生已证
的完整尾字符，缺省拒绝；`ignored_inline` 逐项列允许忽略的标签，如已证 BR/F/BE，
不能包含 PRINT；`name_values` 按小写变量名显式填默认值，不自带任何游戏姓名。
半角首尾空白、引号外分号注释和行尾 CR 的处理仅适用该已审词法路线，
不等于所有 KS 或 KAG 方言。源摘要、范围、标签和控制独立保留，投影不补名札或引号。
输出明确将原生与点击验证记为 false。

`test_qoo_psp_ks.py` 使用合成文本检查宏/软行、标签范围、异常许可、重复身份、
拒绝输入、独占输出，以及从另一工作目录启动 CLI。设置 `VN_TEST_TMPDIR` 为尚不存在的
已登记测试路径；测试保留其三个合成文件供所属任务按授权处理，不自行永久删除。

## 验证

```text
python -B -m unittest discover -s scripts/adapters -p "test_*.py" -v
```

测试只使用内存/临时目录中的合成资源，检查全消费、精确范围、变长重定位、逆向恢复、
目标/旗标/不透明字节、畸形输入拒绝、过时身份、CLI导出及不覆盖。
这些检查不代替新输入的指令码／显示证据、全量范围或游戏运行。
