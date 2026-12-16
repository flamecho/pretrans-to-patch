# 百鬼夜行PSP：连续FNT分配覆盖与KS/AKB同步

本作ULJM06184、APP_VER01.00/DISC_VERSION1.02，用户反馈先否定v0.1.2显示正常的结论，随后v0.1.3针对已复现原因修订。这里保留已证CPU事实与待用户runtime复测边界，不把字体批准等同游戏运行验收。

## 资源和语法契约

DATA0.cpk v7有TOC/ITOC/GTOC、5077成员；DATA1主要HCA音频。DATA0.DNS为认证PGD安装镜像，需与修改后DATA0明文一致。126个KS成员/125不同名，其中两个endroll.ks同文独立ID；提取必须ID分目录，防止同名覆盖。AKB有126脚本项/1283标签，名称多集等于CPK。

KS原生MESSAGE/SELECT/PRINT/F树解析才是内容依据。移植Manege AKB第8字段为message count曾为误判；应使用当前native parser的五类counter、每member label_count及header maxima。v0.1.3只调LF，native string-pool count随LF变化，AKB各记录和maxima同步，其他tree结构不变。

## 只读原文阅读稿复用（2026-12-16）

本次输入与已存来源的ISO大小（1,067,122,688字节）及SHA-256
（`E6D0808D44309935998016386F4DFB63C64497226606CB7059A226715C933AE3`）一致后，
才复用同源结构化记录；若身份不匹配，不得沿用该清单或解析结果。`text_inventory_candidates.jsonl`
中的`raw_text`是日文原文来源，`donor_candidates`是译文候选，不可混入只提取原文的输出。
映射继续保留成员ID、源文件、脚本行、字节偏移和标签；相同文本/重名脚本不可去重或覆盖。

本次阅读投影为每条纳入的MESSAGE和文字SELECT各一行，合并记录内的`[br]`软换行，剥除已确认的
字号样式标签，保留`[print value="firstname"]`宏和原有标点。只对有非空名札的`window=kyara`
消息在实际发言起点输出紧接正文的名札，不加括号、冒号或分隔空格；事件粒度不证明句子起点，
续句不能在中段重复插入姓名。计数为28,349条剧情消息和192条文字选项；排除开发测试项、173条
图像/动态选项引用（未OCR）、15条纯空白backlog，不包含菜单/系统UI。未做游戏运行验证，点击/
页界仍应标作未复测，不能从阅读行数推断运行时等待次数。

当次`build_reading.py`绑定了单作路径、源哈希和标签约定，没有稳定CLI、`--help`或`--describe`；
它是任务专用导出器，不应作为通用脚本归档。脚本使用Python标准库；环境中可用的`pycdlib`
不是该导出器的运行依赖。若未来需要复用，应先提炼显式输入/输出及格式配置，并用合成JSONL验证。

## 字体格式和预览

18份FNT，u8 depth/nominal_size、u16 glyph_count、16个u16 bucket count。Unicode低四位选桶，桶内升序二分查找；10字节record为u16 codepoint、五个s8度量字段及u24 bitmap offset；4bpp高nibble先行，跨行连续，大小ceil(width*height/2)。原生可运行时做八向1px描边，preview不能未经证据再烘一层。

v0.1.2改寒蝉全圆体3.200，a/d Bold、b/c Regular；14份小字库各8224glyph，4份28px各20glyph。缺少♡/ヴ/㏍及空白按批准保留上一版像素/度量，required非空白3104均覆盖。字号、源字重、基线与原advance分别批准，不能推广给另作。

## 关键故障：单字体文件检查漏了什么

旧14pxallocation819200，新font14a836208，食的bitmap offset832345。仅独立解码/lookup/raster都能通过；连续加载下一份21px后，14px尾部16756字节被覆盖。v0.1.3先以原manager构造复现负控，然后只改容量表五值，共增330528字节；在0x100000/0x108000基址运行真实构造及四style连续加载，18字体及全部索引相同。批准像素未重新栅格化，ELF代码/headers/relocs保持，签回EBOOT独立解密一致。

本例说明应从“文件完整”延伸到“所有资源按真实顺序常驻”验证；不能只见内存嫌疑就增大所有buffer。具体allocation表地址与sizes仅本作。

## 几何与交付

旁白togaki实际window enum2，328宽/28hang，旧356假设撤销。626页只调软行，8250页native网格检查；冻结正文、宏、branch/click不变。102个CPK成员改变，4975未改（含18字体和图片）packed bytes与offset保持；DATA0.DNS全块认证与独立C解密等于CPK。

正式EXE按五种ISO布局和八类拒绝条件验证，封包EXE再生成隔离ISO并回读49文件及授权范围外原字节。`runtime_tested:false`，没有游戏/模拟器/实机启动，不做全剧情校对声明。

## 源码和证据

- [原生连续容量负控/重定位正控](../../../../scripts/materials/objects/b6/b6c0f3f41055dd278e7d2949bc3f94f907ab9ef30fec709f6ba3aafd66e7d7e4.py)
- [KS树与AKB同步写回](../../../../scripts/materials/objects/c3/c3ceb6d8ae34dc4a3e1e9c3879e6aa8f059beccc6a35299208fa70173ba26211.py)
- [全字形CPU绘制检查](../../../../scripts/materials/objects/66/66694794a5d8138cf338bf320d09cd157c39be2228489e34959481da6fcf76ac.py)
- [PGD镜像构建](../../../../scripts/materials/objects/65/65db7a30e912548d97d2c4b31defe2695c23338a23c654f9eb986db909b878df.py)

v0.1.3实际交付与故障证明

初期资源/FNT格式与错误分析路径

初期平铺提取EBOOT被固件UPDATE同名成员覆盖，不能作分析基线；后用ISO完整路径重新提取主游戏EBOOT。保持这个source身份纠错，避免把旧错误文件当正式验证输入。
