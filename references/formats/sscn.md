# Unity 中的 SScn 剧情子系统

SScn在《7'scarlet for Nintendo Switch》是Unity/Addressables之内的自制剧情系统。Unity是运行时，Addressables是资源层，SScn是剧情数据及命令；Otomate是发行归属，不用于给所有作品命名同一引擎。

## 从加载链确认载荷

找到真实场景TextAsset和加载函数，跟踪 `TextAsset.get_bytes → Coder.Decode → 解压`。该来源的字节变换为 `p[i]=(~c[i]+i)&FF`，随后gunzip得到JSON。最前相同十字节只是变换后的GZIP头，不是独立加密头或每文件密钥。

高熵与不同前缀都不能替代这条证据。NSO压缩段若用于原生分析，先按头解压并核对每段摘要，不能把压缩字节当IL2CPP机器码。

## JSON 和命令边界

`Buff`保存base64命令流，`Positions`给每条指令的字节位置，`TextData`是混合字符串池。先验证Positions单调、范围和终点，再按具体结构体读取参数；相邻差是长度约束，不是任意数据的通用定长证明。

`Labels`、`Tags`、场景登记与实际跳转目标分别处理。TextData同时有正文、数值串、条件比较和标签，禁止全池导出。

## 7'scarlet 已证显示字段

| 命令 | 当前结构角色 |
|---|---|
| `ComMessage(18)` | 角色、声道/编号与消息索引 |
| `ComMonologue(19)` | 旁白或独白 |
| `ComText(33)` | 直接上屏章节/特写文字 |
| `ComMsgOut(21)` | 消息收束/状态判断所需事件 |
| `ComSelect(27)` | 选择入口 |
| `ArgBranch(49)` | 目标标签与显示文案索引 |
| `ArgMatch(65)` | 条件字段，不是选项终点 |

选择组中可以夹ArgMatch；旧读取遇它就结束，漏了后续七项。修复应消费整个已证Arg序列，并验证每个ArgBranch归属于一组，不按连续同类命令数量猜选择结束。

## 显示、重绘与宏

名札与正文有独立状态字段。`%player/%first/%last`在该源映射可能与英文命名直觉相反，应从Data_Context初始化读取；不凭宏名字推姓/名。

重复ComMessage只有在同一显示状态、同一源文字、无ComMsgOut且中间仅演出参数更新时，才可能是重绘。同文后有ComWait或实际新显示事件则保留；不能做全局相邻去重。

ruby、颜色与排版以实际文本处理器恢复。消息最多三排只作容量交叉检查，不单独证明点击。Data_Tips、章节选择、Data_Dialog等属于其他可见表面，完整汉化按字段分别覆盖。

## 工具与能力范围

通过[材料检索](../../scripts/materials/index.md)找 `sc7_extract.py`、`SScn`、材料 `07b1ec9ce33b44`。历史读取器部分假设已解JSON位于工作目录，需先参数化资源入口，保留对应schema和解码来源。

验证资源登记、变换/解压、JSON消费、所有命令大小、池索引、分支目标、选择中间参数和显示状态；不得把一份JSON成功套给其他SScn版本。制作补丁还需建立再编码、Unity资源引用、Addressables部署与运行证据。
