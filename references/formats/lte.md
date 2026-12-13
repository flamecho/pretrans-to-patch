# LTE：Unity 上的标签剧情与二进制UI

资料层级：剧情子系统；Unity是宿主运行时。

## 识别与资源分层

TOKYOヤマノテBOYS Vita两作使用Unity5.4.4p2 Mono与LteVitaNativePlugin。LTE剧本是UTF-16LE BOM标签文本，不是Unity序列化格式本身；同一TextAsset集合还含二进制UI布局。先看数据头和加载调用，不把全部TextAsset转UTF-8，也不因无BOM就丢掉可见界面文字。

PSV PFS/PSARC属于外层部署与容器，解完后再由Unity读取资产。主篇和FD分别核对源版本、剧本集合与字体引用，不用旧作品固定PathID。

## 词法与显示状态

逐字符识别标签、引号、注释与正文，只有标签外的//才是行注释。<pb>和<wait key="true">在已证两作产生点击边界；物理换行不天然等待。＠名札、ruby基字、tips词条、place字幕、手机正文和moshistart标题分别处理。

<select>/<case value>按组提取选择，条件和跳转标签保留控制身份。演出标签不自动清掉pending正文；clear、窗口变化与分支路径按本版消费者确认。名字默认值来自初始化或确认的用户策略，阅读展开不覆盖原模板。

## 辞典和系统漏项

主篇辞典不在TextAsset，而在Assembly-CSharp.dll的#US堆，呈读音/头词/解说三元组。必须由构造/使用调用确认，不能把#US全部日文当辞典，也不能只检查脚本就宣布不存在。二进制UI布局含长度前缀字符串和窗口资源，完整汉化另做覆盖。

## 字体、分支与验证

绑定真实Font/Texture/Material引用，分别核对正文、名字窗、设置和辞典使用的字体。修改脚本保留标签参数、入口和加载键；名字/语音/状态字段不能因可翻译字面就改作正文。记录脚本、显示段、选择、字幕、辞典及系统逐项来源，再验证无修改序列化和部署。

## 资源与 PacK

LTE 脚本可为 Unity TextAsset 中 UTF-16LE BOM 文本，也可位于 PacK 的 gzip 成员中。
PacK 与全大写 PACK 不同；匹配 PacK 数据按 400h 对齐，先验证成员头、gzip 消费和目录关系。
Unity 的资源对象定位见[Unity](unity.md)，不能固定 TextAsset 数量或对象名称偏移。

## 标签 DSL

扫描 `<tag 属性>`、引号、嵌套标签和标签外注释；属性内的 > 不能结束标签。
pb 可翻页，wait key=true 等待点击，wait time 是定时停顿；等待不天然清页。
select/case 或专用选择容器取 value 文案，分支目标不输出。
ruby 取基底，tips 取内联词，place 等上屏字幕单独分类；颜色与样式保留其正文内容。
名札、mobilephone、monologue 等图层按实现区分，不因标签名相同跨版本继承语义。

## 词条与变量

词条及初值可能位于 TextAsset、配置或 Assembly-CSharp 的 #US 堆。
#US 为压缩长度前缀、UTF-16 数据及末尾 flag；ldstr token 指向条目长度前缀。
按调用和字段关系配对 ID、标题与解释，不能用相邻三串或固定词条前缀泛取。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `yamanote_extract.py`：在技能目录运行 `python -B scripts/materials/find.py yamanote_extract.py --kind source`。

- `psarc_extract.py`：在技能目录运行 `python -B scripts/materials/find.py psarc_extract.py --kind source`。

- [TOKYOヤマノテBOYS for V MAIN DISC：材料检索](../../scripts/materials/index.md)。

- [TOKYOヤマノテBOYS for V FAN DISC：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
