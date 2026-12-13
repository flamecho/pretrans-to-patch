# ガーネット・クレイドル ポータブル（PSP）

保留本作经过原生读取器核对的 UF 映射、尺寸表、4 位索引、调色板组合和超采样栅格化算法。
该 UF 使用 CP932，且调色板来自可执行文件的构造过程，不能套后来 UTF-8 UF 的“文件内调色板”规则。

```text
python tool.py original.uf --chars 世界時間名前心愛未来夢 --output-dir uf-metrics
python tool.py original.uf --chars 世界時間名前心愛未来夢 --palette-pair 由用户核实的8字节十六进制 --output-dir uf-preview
python tool.py original.uf --chars 世界 --palette-pair 由用户核实的8字节十六进制 --replacement-font chosen.ttf --size 16 --baseline 22 --outline 1.25 --output-dir uf-copy
```

Python 3.11+；指标检查只用标准库，预览或替换需另装 Pillow，见 [外部依赖](../../../../../references/dependencies.md)。
示例字号/基线/描边是原项目的参数起点，须用实际原字形、原生调色板重新比较并检查裁切。
`--chars` 的每字必须已有 CP932 单元；替换工具不会私自扩码，也不保证中文覆盖。
同尺寸新副本保留范围和表结构；输入、字体、原生调色板均由用户提供。公开副本未重新运行游戏。
