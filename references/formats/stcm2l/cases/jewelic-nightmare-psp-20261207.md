# Jewelic Nightmare PSP：2026年12月7日验收

用户验收最终软换行并授权归档后回收。user_accepted:true，构建者runtime_tested:false/game_runtime_tested:false；实际Windows GUI及ISO合成已测，未启游戏/模拟器/硬件。图片仍日文，译库通知未校对机译；验收不改写历史或把GUI/静态提升为游戏测试。

## 保留成品与源身份

- PSP ULJM06326，原ISO现在用户管理INPUT_PATH]Jewelic Nightmare.iso，SHA256 `2b054d315ede52fb1ae58f571fdabe751ab1283adc90ad4a1b31c25fd3e9fcdf`，不重建旧还没做。
- 补丁内容v1.0.1、内部工具v1.4.0，交付根`INPUT_PATH`；同名ZIP28647829B，SHA256 `2804240396b0aab55b65cbbb0c73027f44c1a61f3d798300ae56a9cc83700954`。
- Jewelic_Nightmare_SC_Patcher.exe，131086845B，SHA256 `e4386e8b5f69e5460e5e48a4760287907b61655018a5e3af2b8e8173f4bf2058`。
- 旧v1.3.0工具ZIP Jewelic_Nightmare_PSP_简体中文补丁_20261206.zip，SHA256 `749517f9eb163d5a6eb4be3c606957a379986133b2474e8fc59eaa7106d923fc`。所有历史交付保留，结项不重建/回滚。
- 译库`INPUT_PATH]Jewelic Nightmare[20261018].zip`，SHA256 `d82012f2f8036fd1ec817e3a0c665d7b336a17931d14c97b8ebd1255858ed3d9`，rengong不证人工，本次无外翻译API。

## 标题资源与读取合同

INSTALL.DNS是认证PGD，内含正文/字库CPK；USRDIR/UMD.CPK另存声音/影片，不能推其有正文。CPK1765成员，有类型STCM2L及system/380的UF type5半字节RLE。早阅读提取折叠姓名版、漏名札/调试，不是完整补丁清单。

纯换行基线从真实旧交付EXE的内嵌差分恢复并绑定认证明文，再迁移选择器。44868可见组：24366正文、602正文变体、19256名札、582选择、两默认名、60章节。开发/标尺样本保留并独立分类。

仅本构建：框480、左右内缩32，全/窄advance18/9，可用416但编码字节护栏使有效正文414，编码BODY最多46B，可达页最多三BODY行。默认名及姓/名各五全角字压力已查。地址/指令只在本证据，不外推。

## 字体选择与重栅格化

SourceHanSerifSC Medium2.003R，SIL OFL1.1，源SHA256 `1d4dc4b757c07034e2412d6edf48f54f94ec7172d4deb3b90a3e4fc9dcb94f5d`，源OTF/许可/下载来源留`INPUT_PATH`。提供实际原十字，用户批准风格并要求重新栅格以清笔画/平边。

最终size16、baseline14.75、x=-0.25、16倍采样、embolden0.125、coverage gamma0.94、bounded unsharp0.18、shadow(1,1)、shadow gamma1.12。原格18×18/9×18，窄字/空白保留，必要原符号例外明确。原调色板alpha非单调，透明index7，不推广索引。预乘RGBA拟合、填边量化后界限及独立解码已查。

原6934记录，最终7949，必需2880，可逆单射别名1015，无缺字；日文输入映射保留，原生查询/首字节/解码覆盖必需字，十字全量相同。最终字体hash `3fdc06b14a3899d376eb24090da3fed02a5edc8dd92d17d055d4e4515bac8a6e`，本轮纯换行逐字节不改。

## 软换行验收

审24968正文/变体，10494超15字阈值，改109成员649组；69个精确选择器人工决策加两同文继承。能容单行和不等长标点分句保留，名字/词条/变体形成176保护词，新内部拆词零。截图句在省略号后分行，完整保留原正文。

仅新增五原生软BODY命令、复用31空软字段，类型重定位/插入逆恢复/未改区间/平铺正文/控制位置通过，分支页仍三行。硬翻页/语音ID/其他显示字段/字体/字号/行距不变。109成员回读，其余1656原压缩字节完全保持含字库声音，GTOC/ETOC不变。PGD头/表/全部块认证与独立明文回读通过，EBOOT及两编码表等于旧中文目标。

最终CPK `085881e935ba0074c4a9af840c86418430c47917afe2435af9b665118abf77cf`；INSTALL.DNS `9b69df684be22c88d1c09853e2097f51f577b1ed8b997339f3b2d28284b79bfc`。

## GUI兼容与证据限制

旧v1.1整ISO门槛已改为26内部路径/长度/hash及当前extent映射。JNFILES2承载四文件相对变更。本INSTALL增长已证，更新全部支持命名空间记录及双端序元数据，未归属字节保持。该实现拒绝primary/Joliet分离物理副本和额外内部文件，不能说已支持。

真实GUI正例原版、填充/时间戳/整长变化、完整重排/Joliet。独立输出保持26目标/未改身份及精确归属区外字节。拒绝/交互覆盖浏览/自定义输出、缺源、现有输出、覆盖原ISO、取消、已打补丁；旧损坏/格式测试仍标其原版本。

第三截图在完整输出验证后因DIB分配失败，两截图及三输出仍在。恢复后核对同EXE/output hash，保留原抓图错误完成余测，不用截图推ISO成功。最终ZIP26精确成员及CRC/清单/摘要，其EXE再合成重排图hash `aae525b528b1e9e6490afeed829ec016270b34e0435bb4261cd8a361929bded3`。在新中文路径PowerShell5.1/GCC16.2.0重建源码与验收EXE一致。

标题GUI是历史快照，未来PSP用[固定模板](../../../psp-iso-patcher-template.md)，不以本实现覆盖较新模板；增长/命名空间还需新标题验证。

重新生成ISO仍旧文时，仅处理本作已证缓存ms0:/PSP/SAVEDATA/ULJM06326DAT/INSTALL.DNS，备份重建/禁用，不能删所有存档或剧情进度。

## 归档与结项

- 技能快照先读SOURCE-NOTES；附源码/证明/CPU预览/许可，不附整游戏、原资源、全译文、游戏字库、原生辅助EXE、密钥库。
- 持久`INPUT_PATH]Jewelic Nightmare_软换行修订_20261207\验收归档与清理_20261207`保存压缩冻结文字/复核，旧报告原处保留。
- 候选仅temporary_workspace及temporary_workspace，实际由原路径$I/对应$R凭证决定，候选不等于已回收。
- 用户澄清后已结项：第一目录确实回收，原生回调0x280，观察到$IT3CJ1J/$RT3CJ1J；之后用户确认“我清理了”，消失属于用户处置。不恢复重建、不把不完整后验改PASS。移前1209文件/61094517855逻辑B。澄清后只回收剩软行目录，702文件/9718978701逻辑B及目录清单/原路径/载荷逐项后验通过。两工作区现缺失，65保护成品/原/译库/字体hash保持；未永删/清空/改配额。权威cleanup_completed_after_user_confirmation.json及验收归档与清理完成报告，中断记录仅历史。
- 原ISO/译库/保护提取/共享字体SDK工具/当前及历史成品不清理；结项不授权回滚、启游戏或永久删除。

通用经验见[认证缓存与软行复核](../../../psp-authenticated-cache-and-wrap-review.md)，源/副本hash、清单和回收实际结果在结项证据。
