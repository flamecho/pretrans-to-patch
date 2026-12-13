# ASAR 常规文件读取器

[asar_reader.py](asar_reader.py) 列出或提取选定的常规内嵌成员，不启动 Electron，也不求值 JavaScript。
仅依赖 Python 3.11+ 标准库。它是限定子集的容器读取器，不是游戏脚本解析器或原生写入器，
也不代表支持全部 ASAR 变体。

```text
python -B scripts/extraction/asar_reader.py application.asar --manifest listing.json
python -B scripts/extraction/asar_reader.py application.asar --prefix data/ --suffix .txt --extract new-output --manifest selected.json
```

支持的输入有两个小端 Chromium Pickle 头：尺寸 Pickle 的载荷为 4，
对齐的头部 Pickle 内含一个 UTF-8 JSON 字符串，之后以零填充到四字节边界。
JSON 根及目录对象只包含 `files`。内嵌文件条目使用非负整数 `size`、
十进制字符串 `offset`，可选布尔值 `executable`、值为 false 的 `unpacked` 及完整性信息。
不附作品数据、解包密钥、外部实现或应用代码。头部上限为 64 MiB，目录深度上限为 128。

筛选前验证全部节点，拒绝重复 JSON 键、大小写冲突名称、不安全路径分量、
Windows 保留/歧义名称、链接、外置文件、不支持字段、错误类型及越过文件末尾的成员范围。
此子集中的非空内嵌范围不能重叠；允许未使用间隙和空文件。
即使错误成员未被选中，列出成员也会失败。

完整性支持 `algorithm: SHA256`，整文件 `hash` 必须为 **64 位十六进制字符串**；
可选 `blockSize` 与 `blocks` 必须同时出现并精确覆盖成员长度。
未知算法、base64 哈希、畸形哈希或不符的块数均拒绝。
选中并提取的成员会检查整文件/分块载荷哈希。仅列出时检查完整性元数据，
不读取或验证载荷哈希，清单标为 `not_checked`；未声明完整性则标为 `not_declared`。

提取前检查全部选中内容和所有输出目标（包括清单）的错误与冲突。
文件与清单只以新建方式创建，不覆盖现有路径；提取目的地及祖先目录中的链接/重解析点会被拒绝。
工具运行期间输入归档应保持不变。提取不是文件系统事务：I/O 错误或同时发生的外部修改
可能留下刚创建的部分输出，工具不会自动删除它们。

合成验证：

```text
python -B -m unittest discover -s scripts/extraction -p test_asar_reader.py -v
```

测试夹具只含构造字节串，覆盖四种有效 Pickle 填充长度、头部截断、JSON 歧义、
全成员范围、重叠、整文件/分块 SHA256、空成员、筛选、路径越界/Windows 别名、
不支持条目、不覆盖及清单/成员冲突。
