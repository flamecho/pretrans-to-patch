# TOKYO_YAMANOTE_双作归档清理

结构卡 `zip-caa66cc4fb05dc` · 来源类型`batch-or-multi-title-evidence`。

本卡对应一份来源文档。标题、平台、版本及词元用于定位；它们不等于独立游戏身份、兼容承诺、工具已附清单或本轮运行测试。

平台线索：尚未确定。
分层分类见下文；普通检索词不作为引擎归属。
版本线索（尚未区分游戏、补丁和工具）： 5.1.

## 自动重建的字段与指令关系

下列关系由结构表、带标签字段和形式语法自动重建，保留报告中的含义与限制。未解决字段仍未解决；来源声明不自动成为当前运行或写回支持。

| 字段/指令或对象 | 报告中的用途/结构 | 宽度/单位 | 偏移/值 | 守卫/限制 | 来源行 |
|---|---|---|---|---|---|
| Scenario.NameCommand.Execute，方法RID 6061 | 原始IL证据: 0091 value；009D %name%判断；00B7 ReplaceHeroineName；00C8 SetNameText | 00B | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 13 |
| Scenario.NameCommand.Execute，方法RID 6061 | 含义: 名札属性是显示源，姓名宏独立标记 | 00B | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 13 |
| Objects.TextBox.SetNameText，RID 5670 | 原始IL证据: 0002 SetHistoryName(arg1)；000A IndexOf("%")；001F Substring(0,index)；0060 AddString | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 14 |
| Objects.TextBox.SetNameText，RID 5670 | 含义: 全名原样存入historyName；屏幕显示时去掉第一个%及后缀 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 14 |
| Objects.TextBox.GetHistoryLogName，RID 5671 | 原始IL证据: 女主路径0041 %name%；其他路径004D GetHistoryName | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| Objects.TextBox.GetHistoryLogName，RID 5671 | 含义: 普通角色中文名直接进入回看。独白/手机采用monologue | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 15 |
| Objects.TextBox.RecordLog，RID 5673 | 原始IL证据: 0055 GetHistoryLogName；0067 HistoryManager.Add | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 16 |
| Objects.TextBox.RecordLog，RID 5673 | 含义: 回看记录保存上述名字 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 16 |
| Scenario.HistoryManager.Add，RID 6206 | 原始IL证据: 0003 %name%；0012 heroine | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 17 |
| Scenario.HistoryManager.Add，RID 6206 | 含义: 女主的动态标记转为保留键，不可写死默认名 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 17 |
| Scenes.HistoryScene.SetHistoryParts，RID 6631 | 含义: 比较history表中日文键与回看记录完整姓名 | 003B | 尚未独立确定 | 历史静态声明；当前输入未复验 | 18 |
| 同方法 | 原始IL证据: 0093 ldarg.3；0094 HistoryDataParts.SetName | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 19 |
| 同方法 | 含义: 将中文原名保留给显示；此处不应替换为日文 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 19 |
| Scenes.HistoryDataParts.SetCharacterParts，RID 6559 | 原始IL证据: 0154开始OtherUV退路；00C8 GetShowName；0263 AddString | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 20 |
| Scenes.HistoryDataParts.SetCharacterParts，RID 6559 | 含义: 找不到UV时显示其他头像；文本仍按中文原名显示 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 20 |
| 同方法 | 原始IL证据: 01C2 heroine；01D7 PlayData.GetFirstName | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 21 |
| 同方法 | 含义: 回看女主名动态取得，保持不变 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 21 |
| Scenes.HistoryScene.QueryOtherUV，RID 6599 | 含义: 只查默认头像，不负责普通人物姓名匹配；その他是内部键 | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 22 |
| %name | 是隐藏身份后缀，与%name%动态姓名宏不同 | 来源未说明 | 尚未独立确定 | retain macro arguments; default expansion is a derived view | 26 |
| 其效果是 | tableName.Equals(ToHistoryLookup(logName)) | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 32 |
| BookTextBox | 用于TextBox/BookTextBox/MobilePhoneTextBox/AnotherFairytaleSIStoryTextBox初始化及Clear | 来源未说明 | 尚未独立确定 | 历史静态声明；当前输入未复验 | 44 |
| portrait | 必须保持脚本voice、portrait、layer等属性，不能因为翻译人物显示名而连带替换同名资源键 | 来源未说明 | 尚未独立确定 | ordering/interpretation constraint reported | 46 |

## 已记录的结构观察

资源标识：

- `Assembly-CSharp.dll` — 来源提及，尚未分类; 来源行 7.
- `body_history_alias_readback.json` — coverage, failure, structure, verification; 来源行 38.
- `body_history_alias_test.dll` — coverage, failure, fonts, verification; 来源行 40.

报告中记载的工具文件名：

- `managed_patch_helpers.ps1` — failure, names; 来源行 30.
- `body_verify_alias_helper.ps1` — coverage, failure, structure, verification; 来源行 38.

格式与编码词元：

- `UTF-8` — failure, input, structure, verification; 来源行 34.

## 证据边界

各类事实行计数： coverage=2, display=1, failure=7, fonts=1, input=2, names=10, structure=6, verification=5.

历史能力标签： static-or-synthetic-only. 这些标签只描述报告中的声明，不证明已安装可用读取器或写入器、原生往返或运行兼容性。

阅读视图中省略姓名、菜单、界面、资源表或演职员表，不会将这些载体排除在用户要求的完整可见文字汉化范围外。无损提取记录应保留字节身份、偏移、宏参数与显示/等待事件。

## 分层分类依据

当前无足够肯定声明，保持未判定。

每条只在指定报告作用域成立，不把对照/排除项或多个表行拼成同一运行链。

| 层级 | 对象 | 结论状态 | 作用域 / 源行 |
|---|---|---|---|
| 未判定 | 当前报告没有足够肯定分类依据 | 不推断 | 文档 |

## 操作路径与使用条件

此节独立提供下一步和边界；无需先读取原报告。历史数字与地址只定位对应来源。

### 工具候选及接口

按来源记载的文件名定位候选；下列接口不证明本次资源与该来源兼容。

| 材料编号 | 还原入口 | 使用条件 |
|---|---|---|
| `source-project-tools-025019bd348e1f86` | `sources/fan/managed_patch_helpers.ps1` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-bd5181b4d26abb0c` | `sources/main/managed_patch_helpers.ps1` | 未识别到参数；按库接口或来源合同适配 |
| `source-project-tools-cdc8b5564743bddb` | `sources/main/body_verify_alias_helper.ps1` | 未识别到参数；按库接口或来源合同适配 |

用精确编号调用源码准备器的 `--describe` 可查看参数、配置用途和未解依赖；`--write` 会生成副本及 TOOL-USAGE.md。

执行顺序：核对版本与有效资源 → 依关系表确认边界/编码 → 在新副本检查最小样本 → 分类显示字段与控制 → 全量消费及范围对账。
未从本来源确定的字段、点击/清页或写回规则继续标为未解；有知识卡不等于存在可直接运行的读取器。

