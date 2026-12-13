# おもちゃ箱の国のアリス ～ Wonderful Wonder World ～（PSP）

附本作真实使用过的 PGF 位表/指标/游程位图读取器与 GIM 索引位图读写器。
PGF 样本来自输入字库本身，不拿系统字体伪装原字形；指标与位图分别导出，便于按原始字号、基线、字距对比。

```text
python tool.py original.pgf --kind pgf --chars 世界時間名前心愛未来夢 --output-dir pgf-preview
python tool.py original.gim --kind gim --output-dir gim-preview
python tool.py original.gim --kind gim --indices reviewed-indices.json --output-dir gim-copy
```

Python 3.11+；另装 Pillow，GIM 分支另装 NumPy，获取方式见 [外部依赖](../../../../../references/dependencies.md)。
PGF 仅支持已确认的 revision 2/3 子集；revision 3 的压缩字符范围尚未实现，会拒绝而不输出错误字形。
GIM 只支持项目中使用的索引格式4/5、4/8bpp、线性/分块排列；
索引矩阵必须保持尺寸和调色板范围，输出为新副本，重新读取核对后才可用于后续打包。
这里没有游戏字体、图片、固件或PSP工具，未重新做游戏运行验证。
