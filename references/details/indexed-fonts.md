# 索引点阵字体与基线几何

先证明端序、字符键编码、范围/索引规则、palette通道和alpha语义、半字节顺序、行对齐、纹理方向/交错及glyph extent。同UF/FFU/IMG名称不能选择兼容写者。

独立解原空白和实笔画。透明索引可能非0，alpha可能非单调，黑边/白芯有不同项；按真实颜色/alpha量化，不假定线性Alpha4。满coverage笔画保持不透明，空像素解码透明。

放大加padding画布，以同face共同基线和自然bearing栅格。填充字重、描边厚度、轴向扩张、柔和度、相位分开设并在原尺寸批准。缩小/量化后检查完整加边轮廓裁切，不先裁；不能逐字缩放掩盖字格格式错误。

分别查draw size/advance、窄宽采样和每style行距。Han cmap全仍会出现小数字、悬浮标点或Latin重叠。标点位移在最终坐标只应用一次，不以墨迹中心聚类推定原基线或分行。

不规定统一透明索引、字高比、字号、描边或行上限。例外需字符/源/消费者依据，区别缺.notdef和有意空映射。

[调色板量化](../../scripts/_lib/palette_coverage.py)、[UF编解码](../../scripts/_lib/uf_font.py)、[解码度量](../../scripts/audit_indexed_uf_metrics.py)、[栅格助手](../../scripts/_lib/indexed_uf_raster.py)各限明确子集。适配前做源无修改往返和真实读者lookup。

当前生成入口为 `indexed_uf_raster.py:bake_glyph_round`，按批准的填充、圆形描边和共同基线参数使用。`indexed_uf.py` 保留独立回读；早期方形最大值膨胀生成函数已退出活动接口，历史同字节实现仍可从资料目录按来源还原。两种栅格结果并不字节等价，不能在已批准项目中静默更换。
