# 君が変わるためのススメ · PC 日版

`scripts/extraction/kimikawa.py` 仅适配本作验收版本。Python 3.10+ 标准库，完整读取另需 Node.js、7-Zip 和同目录 `parse_tyrano.js`。`--describe` 给出参数模板，`--self-test` 使用内存样例。获准重提时用 `python -B kimikawa.py INPUT.rar NEW_DIR --seven PATH_TO_7Z`。输出只放全新工作目录，含分词所需脚本、映射及候选稿。用 `check_text.py` 复核阅读稿，报告版式字段独立成行。

- RAR 中 app.asar 数据基址 383424，按物理偏移验证 7498 项连续覆盖。单次读取后只展开所需项。188 个 KS 中插件 13、立绘宏 89、场景根 86。以随包解析器处理场景，排查 6 个重复标签，保留不同来源的同文。zisyo.ks 提供自动注音。
- 先对照调用入口与 text 序列，再排除三份复制本。taku5.ks 第 44 行跳回共通脚本，前六条仍有效。后段草稿含重复选项，勿按整文件排除。其他版本须重查跳转。
- macro.ks 和 after_macro.ks 的 pcm 依次执行 p、cm、空名札。单独 p、l 结束当前新增文字，r 为软换行。ten8.ks 第 470 行 l 后的文字另起一行。表情宏不改名札。ten、syokuin 随局部 chara_new 更新，避免跨文件覆盖。主角名札小野寺，姓名插值默认柚巴。保留成对心理括号及『』。
- sel 和 sel2 按 text、tar 的编号配对，核验目标时允许缺少星号。五个姓名 ptext 组为三条提示。标点修订限 maeed:97、ten8:1298、ten5:140、taketaku6:1583 四处，映射留原始 token。验收基线 14092 行，含 33 个选项。未实机确认重复标签的实际走向。
