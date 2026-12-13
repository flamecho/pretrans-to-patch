# 大写 PACK 容器与 YOX 脚本

这里按实际大写 `PACK` 魔数和 YOX 脚本格式归类，不以 D3P、Red Entertainment 或游戏系列命名引擎。混合大小写 `PacK`/gzip/标签脚本属于另一处理链；《Scared Rider Xechs Rev》PSV 的 Lua/Pndr/PVF 也与 PSP STARDUST LOVERS 的 YOX/LFD 不同。


## PACK / YOX

全大写 PACK 的匹配目录自 0Ch 起，每项 90h 字节：两个 hash、offset、size、CP932 name。
核对成员范围与条目数，YOX 脚本与图像、音频分开。
小写混合 PacK/gzip/标签脚本使用[LTE](lte.md)，不能因发行商相同将两种格式混读。

## YOX

YOX NUL 后有版本或标志、代码及 CP932 NUL 池，文本指令可通过 u32 池内相对偏移取串。
池起点应由头与引用验证，最长可解码后缀只能初筛，不能证明代码与池边界。
@L 可为排版换行，@Vs 可引用姓名，@S/@Y 等控制按完整语法读取。
选择和页面按显示调用确认，不因一串含换行就分作多个选项，不默认池序等于运行时序。


## 写回、字体与实际故障

先确认PACK目录与YOX instruction/branch/string reference布局，再分别处理LZSS/LFD/GIM。资源后缀不足以选择decoder。SRXFD PSP与SRX Rev PSV并非共用Lua/PVF路线。

## 文本和native strings

完整读取普通script和特殊表，标出message、name descriptor、voice/resource/branch keys。动态默认名恢复到原descriptor消费者，而非固定译名；CP932 scenario和UTF-8 EBOOT显示字符串各有decode/encode。

每次改长须重定位真实branch targets、string reference和目录offset，保留非显示命令与共享literal。按合法所有权分配executable literal空间，不把看似空白区域当任意donor；BOOT.BIN全零placeholder不是解密ELF输出目的地。

## 字体与标点双移位反例

先记录nominal raster、基线、bitmap bounds、sample descriptor、advance和原native quad。SRXFD标点曾在raster和descriptor都移位；修复只在一个最终坐标系应用。拉丁字形若继续用日文advance会重叠，修复natural advance后需要重审软行，而不是只比TTF外观。

方向性加粗需说明轴：想加粗横画是在纵向扩mask。SRXFD批准值0.50px、8倍采样、BOX/gamma/x-phase属该字体外观，不能变成所有PSP预设；最后101样本像素/维度/advance从封包EXE恢复出的字体再比较。

## ISO wrapper和native payload分工

YOX/原生 codec留本作，ISO reader/writer用当前模板。v0.1.2按15个内部文件hash与file-relative XOR段证明等内容布局兼容；多extent测试切在最大change段内部，输出write spans增加才说明真的跨extent。

补充volume descriptor observed version2会被“必须1”的旧reader误拒。接受新descriptor时仍严格验证双端序size、所有content/range，而不放松真实来源身份检查。UI外观修订若要求不露版本，证明核心AST、reader bytes和嵌入payload不变。

## 专用脚本

- `yox_codec.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `verify_native_pack.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `native_font.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `verify_native_layout.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `verify_final_iso.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）
- `verify_compatibility.py`（在[材料检索](../../scripts/materials/index.md)查找同源工具）

范围、版本、原生 hash与静态/用户接受区分见[SRXFD案例](yox-pack/cases/srxfd-psp-20261207.md)。

## 新输入的验收边界

先按本册结构建立小样本，分别验证目录/区间、解码、指令消费、显示与控制关系，再全量提取。独立准备同源工具及配套模块，检查其输入配置和原有阅读策略；不从历史工具的存在推定写回、安装或游戏运行通过。原报告中的作品常量、阅读去重和界面排除只属于对应来源。
