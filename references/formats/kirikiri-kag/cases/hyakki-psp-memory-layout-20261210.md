# 百鬼夜行PSP：连续FNT分配覆盖与KS/AKB同步

本作ULJM06184、APP_VER01.00/DISC_VERSION1.02，用户反馈先否定v0.1.2显示正常的结论，随后v0.1.3针对已复现原因修订。这里保留已证CPU事实与待用户runtime复测边界，不把字体批准等同游戏运行验收。

## 资源和语法契约

DATA0.cpk v7有TOC/ITOC/GTOC、5077成员；DATA1主要HCA音频。DATA0.DNS为认证PGD安装镜像，需与修改后DATA0明文一致。126个KS成员/125不同名，其中两个endroll.ks同文独立ID；提取必须ID分目录，防止同名覆盖。AKB有126脚本项/1283标签，名称多集等于CPK。

KS原生MESSAGE/SELECT/PRINT/F树解析才是内容依据。移植Manege AKB第8字段为message count曾为误判；应使用当前native parser的五类counter、每member label_count及header maxima。v0.1.3只调LF，native string-pool count随LF变化，AKB各记录和maxima同步，其他tree结构不变。

## 字体格式和预览

18份FNT，u8 depth/nominal_size、u16 glyph_count、16个u16 bucket count。Unicode低四位选桶，桶内升序二分查找；10字节record为u16 codepoint、五个s8度量字段及u24 bitmap offset；4bpp高nibble先行，跨行连续，大小ceil(width*height/2)。原生可运行时做八向1px描边，preview不能未经证据再烘一层。

v0.1.2改寒蝉全圆体3.200，a/d Bold、b/c Regular；14份小字库各8224glyph，4份28px各20glyph。缺少♡/ヴ/㏍及空白按批准保留上一版像素/度量，required非空白3104均覆盖。字号、源字重、基线与原advance分别批准，不能推广给另作。

## 关键故障：单字体文件检查漏了什么

旧14pxallocation819200，新font14a836208，食的bitmap offset832345。仅独立解码/lookup/raster都能通过；连续加载下一份21px后，14px尾部16756字节被覆盖。v0.1.3先以原manager构造复现负控，然后只改容量表五值，共增330528字节；在0x100000/0x108000基址运行真实构造及四style连续加载，18字体及全部索引相同。批准像素未重新栅格化，ELF代码/headers/relocs保持，签回EBOOT独立解密一致。

本例说明应从“文件完整”延伸到“所有资源按真实顺序常驻”验证；不能只见内存嫌疑就增大所有buffer。具体allocation表地址与sizes仅本作。

## 几何与交付

旁白togaki实际window enum2，328宽/28hang，旧356假设撤销。626页只调软行，8250页native网格检查；冻结正文、宏、branch/click不变。102个CPK成员改变，4975未改（含18字体和图片）packed bytes与offset保持；DATA0.DNS全块认证与独立C解密等于CPK。

正式EXE按五种ISO布局和八类拒绝条件验证，封包EXE再生成隔离ISO并回读49文件及授权范围外原字节。`runtime_tested:false`，没有游戏/模拟器/实机启动，不做全剧情校对声明。

