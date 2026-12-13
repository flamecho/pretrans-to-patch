# 编译后的原生系统文字

场景、TextAsset或序列化UI里找不到的存读档、重置、未保存、进度提示，可能在IL2CPP literal、EXE UTF-8串、原生表或消息归档。不能预设必有IL2CPP/global-metadata。

## 定位与分类

- 核EXE/metadata/表属于当前本体/更新。Switch ExeFS/RomFS分查；常见Data/Managed/Metadata路径不是统一位置。
- 按容器版本解析literal头/表；原生EXE保持offset/编码，查relocation、pointer数组和代码相对引用；源摘要及每引用范围核对。
- 存读档/覆盖/删除/坏数据/重置/取消/标题/确认词只找候选，追xref/表/调用点分类UI、文件名/log、debug或死代码。
- 覆盖真实程序段及全部声明RVA，含构造器、生成/冷方法；只扫两块方便地址会漏初始化。线性寄存器跟踪只是线索，报告范围/重定位/未解缺口并对齐剩余候选消费者，见[恶役案例](formats/unity/cases/akuyaku-ns-20261205.md)。
- 分析重定位NSO只在独立视图应用已证类别，原像不变。GOT、token槽、初始化call和托管字符串load区别，构造器赋值不证明画面后来读取。
- 代码确证组成同一可见消息才合片段，placeholder、行、控制、引号与动态顺序精确保留。
- 系统文字纳同一翻译来源账，实际UI字体有译字。
- 逐画面区分纹理标签、表help、独立按钮提示。追加池留原日文合法，看活跃行引用；中文表存在也不证当前画面选中该版本。图像范围及loader/cache/draw未解分开。

## 改写与验证

- 译文短不等于原生内联串可覆盖；证明所有权容量和suffix/内部引用。指针/literal表按版本追加/重定位，只改已证引用，无关代码数据保持。
- 重定向新literal槽先证load前初始化；静态token不是托管对象，见[原生初始化](formats/unity/details/il2cpp-native-literal-initialization.md)。
- 独立重解析表形/ID/引用不变、目标译文正确、未译串及无关section原字节相同。
- 读者支持不改ID移动池时，同索引追加可避免新初始化token；证明schema/拥有字段，断言源串并逆所选行/池头恢复。旧日文不是活跃漏翻，不统一推广metadata版本。
- 按确切Title ID LayeredFS或ExeFS交变化，IPS含Build ID并核载荷/ZIP；不附原镜像/密钥或未经另证所需程序。
- native与场景/UI数量分列；静态回读不证选表和控件适配，未运行仍false。
- 获准时在有界内存/指令、显式allocator/compare桩和源摘要下调用实际转换/getter，独立parser比较指针宽、池相对offset和UTF-8。只证该读者，不证UI、启动、GPU或截图已修，见[STCM原生表](formats/stcm2l/details/stcm2l-ns-tables.md)。
