# Unity后期补译、字体闭合与发布冻结

剧情已覆盖但辅助TextAsset、滚动文字、演职员或默认字体组件仍可能漏译时用。[Kamigami Unite](../cases/kamigami-unite-ns-20261206.md)保实际格式/地址/尺寸/字体/成品，数字都非引擎默认。

## 读取失败也入清单

- 严格JSON失败不证明内部或未用；出货TextAsset可能在字符串内有未转义CR/LF。确认消费者后可明确选择json.loads(...,strict=False)，只放宽字符串内控制字符，不修截断/尾逗号/任意语法。
- 记录原成员、序列化文件/pathID、严格错误及读取模式；发现/写入/字符集/最终回读一致，不静默continue。改JSON正确转义，未改对象字节保持。
- scripts/_lib/json_text_intake.py严格优先、显式可选及字符串值选择，拒绝重复键与非JSON常量；test_json_text_intake.py查CRLF/段落/token及阴性，不发现消费者或判断可见。
- 生成MonoBehaviour可读前缀但尾失败，保错误/类名，查对齐长度串及原生引用，再判剩余是显示、动画或sprite键；扫描不是完整反序列化。

## 各种可见文字都检查

- 假名数量只排队，纯汉字日文、英文标签、占位及原生动态文字另查。中日同形、官方署名、题库拼法或输入键可刻意保留，以选择器和原因记，不全Unicode类别翻译。
- 职务/角色/曲名与官方人名/公司名分开，查译库实际通知/许可；rengong不证校对。
- 文字修改与字体引用同一最终字段台账，PPtr依owner external先m_FileID后目标m_PathID，必要追加已证描述符，不重排旧external，最终ZIP逐目标字库回读。

## 滚动与软行分别证明

- 同字体的辞典/独白不套普通对话限；查活动widget、wrap/overflow、content fitter/layout group及preferredHeight/sizeDelta原生写入。列表标题、滚动正文和大标题分别量。
- 先冻结措辞和硬段/页，再排软行。平铺及每硬段分别比，宏序与段落归属保持，不全归一空白或并段蒙混。
- 长省略号/破折号后的句末标点群复核，如……！！不能末！独占续行。保原标点，将终结群按语义允许停顿组移动，例外精确文本/稳定页ID绑定，再算宽/行并独立禁首检查。

## 最后文字确定后关闭字库

- 最后纯汉字、英文标题、署名或原生串补完再重算必需集，冻结文字/字段账hash及实际字库/hash/字符集。早全量烘焙可能缺最后三标签新增字。
- 动态TTF cmap与每静态表独查，保纹理格式/方向/stream extent/距离场边/size/material/原advance。装不下先改善排布，改排字前证明带边格不重叠。
- 字形cache需font hash及size/padding/hint/超采样/裁切身份，只码位缓存仅冻结单字体构建内部安全，不升全局。
- 批准样在原栅格网及精确度量比；CPU预览独立舍入缩放quad会在小数scale不同，即使烘焙像素同。用精确像素/advance诊断，不称GPU验收。
- UInt8[]为list时只确认二进制字段转bytes，其他Font严格相等，不抑制整tree差；见[内嵌字体](unity-embedded-font-readback.md)覆盖全部副本。

## 交付唯一明确身份

重开最终ZIP，核载荷/清单大小hash、原资源身份、对象/字段允许清单、脚本/宏/页、字体/引用/stream及范围例外，附实际执行验证器和来源通知。仅文档再改也出新版本，证明运行载荷不变，再回读新最终归档；故障/过期身份保历史。

Eden安装独立行动：用配置load_directory及TitleID/Mod/romfs，扫描树外暂存、解冲突、核安装hash，清理保已验收安装。user_accepted与agent_runtime_tested分开，“已验收”不描述设备或测试屏幕。
