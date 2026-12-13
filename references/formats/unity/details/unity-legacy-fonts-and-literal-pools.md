# Unity旧位图字体、物理剧情行与既有字面量ID

真实Font.m_CharacterRects、逐行剧情读取或现有IL2CPP池才用；补[Switch流程](unity-switch-localization.md)，不迁TMP度量、某作行限或纹理方向。[Kannagi](../cases/kannagi-ns-20261206.md)保存实际对象/方法/字体与版本。

## 可信字段前先验证读取器

已见UnityPy1.25.3/生成tree组合的加速读取忽略UInt8 m_Enabled后对齐，尾m_Text看似正常不证前m_Script/m_GameObject PPtr正确。仅关闭加速并标已证对齐修该标题。

怀疑时比精确字节/独立字段offset、全长消费、PPtr文件索引/对象、owner及script类型。同schema用纯Python作诊断，只对字节证明处加alignment，不全byte对齐也不对所有标题关加速。提取/预览/写入/最终包共用修正读取器，旧构建导入不能带回坏版本。analyze_resources.py是该组合诊断，不是全局UnityPy绕法。

## 外观、存储、排布分开

- 原图按有符号UV/旋转flag，用非对称字/符号证crop/rotate/flip顺序，保平台/format/stream并解写回结果。
- em、导入size、有符号quad、基线/bearing、advance、位图填边及scale分别存；半宽advance不让数字em减半。
- face共同基线，若批准设计如此则把自然advance放原生pen step中央，不拉每字墨迹到原框，不垂直居中标点。
- 重栅格/抗锯齿/同色加粗/外彩边后审alpha质量和轮廓，笔画厚不暗改advance，超采样和stroke校准不固定，最终stroke后查降部/保护像素。
- cmap可无轮廓，映射存在或.notdef方框不够；真实非空白字要查原生查询及解码非空墨迹，未用符号例外与必需字分开。
- 实需、完整映射和许可名范围分开，广源扫可含日文键，不能改冻结措辞适应缺字体；fallback按批准设计解决。
- 最终包比样字像素、有符号quad和advance；十汉字外补数字、比例拉丁、标点/降部。

[legacy_bitmap_metrics.py](../../../../scripts/_lib/legacy_bitmap_metrics.py)测适配器给的advance/signed vert，适配器证明y向上基线及缩放，宏只测量展开并传原行距。报告pen宽、左右墨迹悬伸和多行总墨迹高；实际对齐/padding另查，不是解码器/断行器/运行渲染器。

## 物理行与语义软换行

追解析行到显示，证明join使用换行、空串还是控制。每点击固定读N行时，同时审存储行与视觉折行，不沿旧构建的一段自动折行假设。用真实宽高、advance/右悬伸、行距及最长合法名，日文行长只诊断不几何。

标点优先也可能把所以，孤立，或分词放过黑|雨、纸杯|蛋糕。择优前过滤不合适短分句并保护上下文人名/词/补语，逐审宽迫短语和停顿，不加用户不愿的均衡目标。人工后以稳定脚本/记录、精确冻结文重测，措辞决议另记。

全省略号没有词界，超宽时记录标题特定成对分组，保每符及闭引号、满足已证页限；不授权机械切普通省略号。

独立比较前盘实际命令拼法，后接标点的命令可能主解析识别而只按空白检查器漏。对齐选择器/正文范围及完整区外字节，不降为总数/控制数相同；BOM/CRLF/EOF按实际不假设统一。

## 可见标签也可能是跨表键

按消费者分显示、演员/语音、旗标、资源。译名可同时构字典，别表仍原日文查询；追ContainsKey/get_Item两侧及共身份，必要只同步已证成对字段并断言原值。数字设置、旗标、路径和无关cast键保持；全翻或拒绝修键都可能破坏，明确记功能修复，与纯换行分开。

## 在既有字面量索引补充译文

已初始化索引确定为可见消费者时，改该元数据行可保原生初始化。仅已证metadata29-pairs-256，[il2cpp_pair_pool_append.py](../../../../scripts/_lib/il2cpp_pair_pool_append.py)接受`rewrite(raw, {index: (exact_source, target)}, schema="metadata29-pairs-256")`。复制旧池、追加译文、整体池移到对齐EOF，仅改选定(length,relative_offset)行及池offset/size头；其他段/间隙/尾留原offset，查完整范围/不交叉、ID/数不变及精确逆恢复，无改动返回原字节。

先证完整头和运行时offset消费，版本整数不足。工具不支持任意metadata29子型或il2cpp_literals.py的31/39，不发现可见串、不证可加载、不产IPS、不授权原生hook，相关缺陷见[初始化](il2cpp-native-literal-initialization.md)。

`python -B -X utf8 scripts/test_legacy_font_and_pair_pool.py`测畸形头/源/索引、UTF-8/非BMP、无改/逆恢复及有符号度量，不建游戏资源不写文件。最终资源解析和安装独立。

## 安装与结项

用实际Eden配置/安装，不由快捷方式或他人log猜profile。Qt INI section按原文如Data%20Storage且关插值；序列数组按size，越size旧禁用项不证明mod禁用。活动load外暂存，核实际四/全部载荷hash、冲突及安装hash。标题目录空就记无旧mod备份，不虚构。这些不授权启游戏/改设置。

明确验收后记原语及发布/安装hash，不改旧静态为构建者运行。先归档方法和标题源码/证据，完整冻结文字留持久报告，案例不附key/ticket/原bundle/整程序/整图。更新持久链接后才回收隔离工作树，系统回收后再核最终ZIP/活动安装。
