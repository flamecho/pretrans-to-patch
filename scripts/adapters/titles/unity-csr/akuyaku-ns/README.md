# 悪役令嬢は隣国の王太子に溺愛される（NS）

本作使用 Unity 外层资源和 `CSR1.00` 场景。这里保留已经解析过的本作指令宽度表，
并调用随技能提供的严格CSR读写器；不需要重新填写空白指令配置（profile）。

输入是已经解包的 `Data/StreamingAssets/csr/*.CSR` 中一个原生成员。
脚本不解密NSP、不加载Unity，也不包含原游戏字节、姓名表或译文。

```text
python tool.py inspect original.CSR --out records.json
python tool.py rewrite original.CSR --edits edits.json --out translated.CSR
```

从本目录运行，或传入脚本完整路径；Python 3.11+，仅标准库。保留完整技能目录，
工具使用[CSR读写器](../../../csr_grouped.py)。输出必须是新的文件。

`inspect` 输出所有命令、字符串、标签及源/配置SHA256，同时检查完全消费、
标签指向和无改动重建。未知指令、截断、未定义目标及未证明控制字符会拒绝。
兼容条件是本目录指令配置（profile）对应的双字节指令布局和UTF-8字符串；不能用扩展名
或同厂商判定其他构建兼容。源摘要锁定后续编辑，不能代替首次版本识别。

`rewrite` 接受[CSR编辑格式](../../../index.md#csr检查与受限写回)：
`source_sha256`、`profile_sha256` 来自本次检查；`replacements` 按原生命令索引
提供 `index`、`before`、`after`。工具重定位标签偏移，回读核对非文字字段，
并把改后文本换回原文以验证完整逆向恢复。

`0600` 的姓名编号、`0601/0603` 的文本窗、`0410` 提问和 `0411` 选项必须保留
各自身份。JSON中的字符串不自动等于阅读页：系统自动加引号、默认名、本地化表（localize）
和其他UI字段应分别核对。此工具不翻译、不替换字体、不构建整个NS补丁，也未
重新进行本作运行验证。

合成测试覆盖本作指令配置（profile）的无改动、变长重定位、未知指令和错误源摘要拒绝。
只有原生字段编辑已核对后才应继续[Unity流程](../../../../../references/formats/unity.md)。
