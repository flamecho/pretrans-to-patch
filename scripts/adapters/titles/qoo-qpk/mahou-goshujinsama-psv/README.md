# 新装版 魔法使いとご主人様（PS Vita / PCSG00580）

包含真实 QPI/QPK 编解码器和 AKB 容量修复器。保留压缩标志、2048对齐、空条目语义、未改成员的存储块，
并重新解析验证输出。QPK 无改动往返必须逐字节相等。

```text
python tool.py qpk-list KS.QPI KS.QPK --output-dir ks-index
python tool.py qpk-extract KS.QPI KS.QPK --output-dir ks-members
python tool.py qpk-repack KS.QPI KS.QPK --replacements reviewed-members --output-dir ks-copy
python tool.py akb-rebuild original.akb --original-script-dir ks-members --patched-script-dir reviewed-members --named-index named-resource-index.json --output-dir akb-copy
```

Python 3.11+，标准库。替换文件以QPI成员号命名，例如 `0002.bin`，输出目录必须不存在。
AKB 专用原版哈希与固定组/文件/标签计数保留在代码中，版本不符就停止。
`named-resource-index.json` 必须由用户独立解读本作名称资源生成，每行至少含 `pack_id`、`filename`、`full`、`member_index`；
`pack_id=0` 的全部173个KS文件，去扩展名后须与 AKB 文件名完整对应。

AKB记录是分配容量及标签命令序号，不是译后文本的字节偏移。修复只增加文本原子/字符串池容量，
验证所有原始KS的标签、命令顺序、内联标签和控制属性，保留动态姓名/分支，不接受结构改动。
改动KS后只重打QPK却不更新AKB，可能运行到后续页面才异常。
本工具不翻译文本，不改可执行文件，不自动安装补丁；公开整理仅合成CPU测试，未重新运行游戏。
