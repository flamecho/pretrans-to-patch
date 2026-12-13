# Unity PSV：Mono AOT配对字符串、原生逐行读取与位图颜色

先证托管assembly和Mono AOT原生映像配对才用。这不是IL2CPP，也非通用DLL重写方案，不因有方法就越用户禁止程序修改范围。[Yamanote MAIN/FAN](../cases/yamanote-psv-main-fan-20261205.md)保源hash、表、数量及旧构建器。

## 修改前恢复精确配对

盘原DLL和AOT，记MVID、元数据流/表几何、原IL选择器及原生消费者。一模块可含多个AOT image，按assembly名及GUID选，不取首符号表或相关标题offset。版本、虚拟/文件换算和压缩表分别证。

scripts/_lib/mono_aot_v67.py只读已见v67的1/2/4字节和FF有符号形式、分组offset表，要求外包范围、上限数量、拒绝未知前缀/交叉。不发现image、不解释全部patch类型、不选安全空间、不支持任意v67子型。

## 消费者和初始化

1. 由方法token+IL offset选显示字段，共享#US还可能查资源/地图/姓名，全替换会破坏。
2. 定长#US仅全部原消费者都同范围/同译时用，保特殊字节/压缩长度，避免后缀/重叠token。
3. 更长/冲突字段需证分配及保元数据/IL布局，同时重定向托管token和精确原生GOT字面量/记录。DLL添helper不代表执行，AOT内联/表仍有效。
4. 查每原生方法初始化列表，语法正确引用仍可能读未初始化GOT。若在原范围复排重复初始化项，保全部原目标/边界/计数编码并独立重读。
5. 受重定位字面量还要改addend，核段索引、源位置、原addend和目标，多基址重建；加载段外仅允许精确已证重定位记录。
6. 默认名可加载String.Empty字段而非普通字面量，名/姓/修改赋值和原生加载分别追。字段改字符串指令仅标题方案，保动态名和存档。

回收废表空间是最后且明确记录的标题技术，要证独占、无活动外引和堆不交，说明旧方法不再支持。看似未用类或偏移装得下不授权，后分配移动前串后重核目标到索引映射。

## 保原生字节读取，不拿归一导出替代

比真实TextAsset的注释结束、行长和seek。文本模式可归一CRLF，提取器可引入CRCRLF，都不证游戏格式。逐行加四字节/搜字面CRLF的UTF-16读取器会在LF输出失效，即使文字和块名一样。

scripts/verify_utf16_line_endings.py script.bin --expect CRLF查已证UTF-16LE+BOM、裸CR/LF及末断行。只改EOL时--compare-normalized-with previous.bin还要求归一正文/EOF精确同，不用此比较批准中文对日文。保独立原生阴/阳读取对照。

依赖字节offset表按原单位重算，flag保持，分原有不可达锚与新坏引用，不能为零异常把旧不可达变新剧情跳转。控制及实际点击/页对应。

## 位图、材质全链

追活动font PPtr、metric、纹理存储、shader/material。连续边需要完整alpha形态及采样边，非只加深drop shadow。实际存储像素按bearing/基线画，批准样与全部最终字检查。

CPU解码不证RGBA4444/16bit通道。灰字用户显彩时保截图/安装hash，查格式/材质/backend，用有界通道模拟作证据，不定具体组件。已证RGBA32可避packed色问题但像素存储倍于RGBA4444，atlas字节与未测GPU峰值分记，不推广尺寸/face/灰阶。

姐妹标题复用已批准字库要比字符矩形/像素/UV/advance/原size/行距/全部输入映射，shader独立查；删生成ID后名字/源相同不证raw原生程序blob可换。兄弟现有路径可用则保其shader。

## 布局、交付与边界

实际widget含运行名字/配置变化，累计文本框审计，WAIT不一定清屏，单条能放合起来仍溢出。标点优先不为均衡短语切，人工例外/译文修正分账，再冻结后继续软行；恢复路径hash门控，托管修正不用重建未改脚本。

精确配套资源/DLL/AOT一并交付，说明Vita3K app覆盖还是另证实机/rePatch。C0明文压缩SELF非零售认证/硬件兼容。逐SELF段及已证镜像头loader核，见[SELF读取检查](../../lua-pndr/details/vita-pvf-lua-and-self-debugging.md)。

重开最终ZIP核允许集/CRC/全清单、原生消费者、实际字形、完整冻结文、offset索引和无关字节；隔离模拟手动覆盖及整配对/组还原。验收与构建者执行和未测路线/平台分开。用户撤回兼容报告不是已证模拟器缺陷，不据撤回报告改验收成品。
