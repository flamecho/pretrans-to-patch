# AlmightJS · 裸執事～過去編～

NW.js 的宿主不能确定脚本引擎。沿 package.json → lib/index.html → dest/almight.js → first.ks → macro.ks 查实际加载链。内嵌 ZIP 的 game/6a2a431fe8b621037ea949531c28551d 是 Base64 JSON 索引，值拼 game/ 得到成员。提取时保存完整 ZIP 目录和逻辑键清单，分开统计条目、资源键和实际读取的脚本。检索限于对应格式册、入口和已定位成员，避免扫描整个历史库。

本版宏 221–232 的 c 调 p 后 er，238–241 的 m 调 l 后 r。核对 JS 的 l/p 点击等待和 r 追加换行。先排除整行 // 注释，再逐标签处理同行前后文字，尤其 003.ks 第157行。检查 @ 命令中是否新增等待。本版 1988 + 20 + 1 个等待，页内共 21 次，294 个源 r 另计。空等待从 script_summaries 各项汇总。独立复核要重开成员并换用独立解析路径。

宏 110–124 用 message0 显示 mp.text，再切回 message1。空串无前缀，保留匿名符号和无语音的五十幡。地图图形导航沿目标查分支。002.ks 的 *002b 是文件内跳转，独立 002b.ks 同文 14 行按不同来源保留，未证实独立入口。

[读取器](../../scripts/extraction/almight_past.py)仅适用这版九个剧情成员。Python 3.13 标准库，外包可用 7-Zip 选解内层 EXE。参数模板如下，工作目录须全新。

```text
python -B scripts/extraction/almight_past.py --outer-exe OUTER.exe --inner-exe INNER.exe --work-dir NEW_DIR
python -B scripts/extraction/almight_past.py --help
python -B scripts/extraction/test_almight_past.py
```

生成候选稿、映射与统计。原版已做全量静态提取，维护版仅测[合成样例](../../scripts/extraction/test_almight_past.py)。新增宏、动态姓名、@ 等待或不同版本须重查，未验证写回与实机。
