# Unity姐妹标题、CFF字体与Eden部署

相关标题批次、已验收字体独立修订或模拟器开着时的暂存使用。[Makai三作](../cases/makai-three-ns-20261207.md)保具体数量/face/几何/格式/源码，不作默认。对象身份见[内嵌字体](unity-embedded-font-readback.md)，精确文本见[软换行](../../../soft-wrap-and-versioned-release.md)。

## 相关标题各自独立

- 各自确认有效内容/显示版本/Title ID/Build ID，[v0]文件名只是包版本习惯，不证control.nacp显示版本，读真实Control及完整容器/完整性链。
- 每标题重盘Font对象/消费者，同名可一作空系统fallback另一作真内嵌。追PPtr/原生回退，不沿首作对象数。
- 错加密区/键区可解出似真字节，用头/分区/范围/独立hash诊断，不取首非零键区仅因另一作可用。记录不含密钥，本地修法不升通用。
- 译库通知先读，rengong仍可未校对机译，来源、上下文归一匹配及直接补译分开。

## 字体独立修订先锁基线

1. 用户验收版绑定ZIP hash/安装集，推进活动状态前存不可变基线，避免构建器把新包读成自身源。
2. 盘运行集、Font序列化文件/pathID、批准hash及精确允许改动，未请求的脚本/软行/元数据/程序补丁逐字节冻结。
3. 原组件几何/点数/材质/边/style/引用/行距保持，仅改FontData；重开比非目标及非data字段。
4. 同冻结语料/名字展开比old overflow/new overflow/newly introduced分别统计。更长压力可暴露继承限制，不授权字体任务重排/改措辞，记录限制/批准依据，不称所有原生长度都容纳；修排版另修订。
5. 选择查真实内框扣inset后宽，log与正文分别约束，同场景也可不同字体/size/fallback。

## CFF/TrueType批准与全字符

- CFF OTF无glyf，用fontTools getGlyphSet及BoundsPen/DecomposingRecordingPen看轮廓/界/分解签名，advance/bearing另比。
- 改名CFF需相应name记录及CFF fontNames/FamilyName/FullName，记许可/保留名称条件，源与来源锁定。
- 子集可改全局bounds/autohint参考而样轮廓/advance不变，尽量完整批准字体字节相同。样子集区分轮廓/度量与显式栅格身份，无hint只隔离轮廓不证游戏hint，不为Pillow默认相同而改全局metric。
- 十字只证样本，全需cmap、非空轮廓及栅格墨迹，再从最终运行bundle字体重复。空格/格式控制另记，补字而不改冻结措辞迁就旧子集。
- 固定文字、实用自定义名字符集、原生输入及最大名排布分开。大cmap不承诺任意Unicode或所有长度。
- 原读取舍入需要时测原生取整与矢量advance，保保守上界。邻接名宏及原顺序保持，含先名后姓，宏拼法不等宽。

## 只读辅助

scripts/audit_outline_font.py需fontTools/freetype-py，拒绝空必需集/现有报告，必需/样本输入是纯UTF-8文本，不是源码/JSON。

```powershell
python <SKILL_DIR>/scripts/audit_outline_font.py runtime.otf required.txt --size 30 --size 32 --output new-font-audit.json
python <SKILL_DIR>/scripts/audit_outline_font.py full.otf required.txt --compare approved-sample.otf --sample ten-characters.txt --output new-sample-audit.json
```

比较分解轮廓、hmtx、UPEM及明确无hint栅格，不解析Unity/选择消费者/GPU/行布局/运行。verify_unity_embedded_fonts.py另给包内对象证据。

## Eden暂存、提交和启用是三状态

- 读实际配置/loader。Qt百分比section如Data%20Storage用ConfigParser(interpolation=None)。DisabledAddOns按标题数组及其嵌套禁用数组两层size，越界旧行忽略，核真实mod名。
- 查标题覆盖INI，全部继承全局不是拒安装理由，存在文件也不证明没loader覆盖。
- Eden开着保持实时mod，获准安装则load外唯一暂存、全树验证、写pending，不自动结束/启动Eden。
- 退出后再查进程/配置、ZIP身份、暂存hash和当前mod；旧pending不授权覆盖已变文件。旧mod核备份到load外，再将已证暂存改名目标。
- 回读完整安装集/hash/当前启用，pending转completed，不把暂存称安装。备份、存档、配置保持；验收绑定精确发布，构建者未运行仍false。

## 批次结项

各标题源/证据/清理允许集独立，历史构建器及硬编码/依赖标识非通用工具。完整语义留私有持久报告，技能留紧凑证明/可复用代码/恢复索引，不附游戏/数据库/密钥/解密资源。回收前核归档hash，正式及验收历史版/安装/回退/源包/共享字体保留。

Windows用既有仅回收回调工具，先核实际卷配额/占用，不足就停止，不清旧回收内容/永删。存精确目录/文件清单，核源路径消失及$I/$R匹配，再核保护成品/安装hash。

PowerShell5.1含中文路径脚本用UTF-8 BOM或明确兼容编码。无BOM可能按旧码页，即使内部Get-Content指定UTF-8；语法解析不能查路径乱码。编码失败先查凭证/源状态再重试，wrapper失败不证Shell操作未执行。
