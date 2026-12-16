# Garnet Cradle Portable PSP：2026年12月7日验收

用户验收最终双按钮工具并授权归档后系统回收。`user_accepted:true`，`runtime_tested:false`不变，构建者未启动游戏/模拟器/硬件。数量、地址、字体、容器及差分格式不作其他游戏默认值。

## 验收成品及保留输入

- 游戏：ガーネット・クレイドル ポータブル ～鍵の姫巫女～，PSP ULJM05858，APP_VER01.00。
- ZIP：`INPUT_PATH`，26,690,136B，SHA256 `8c9ee60d426423be55081cada6c341a0c38c3531dfe04ba2e7d7c9985ae583e5`。
- 独立`GarnetCradle_PSP_CHS_Patcher.exe` SHA256 `9347ffc437e07278ad818a7bc8011908829a559c32dd86824f1e2b7f1f81ec57`。两成品、v1.0/v1.1历史、暂存发布、用户解压目录及预览在outputs/交付目录保留，结项不重建覆盖。
- 原ISO结项时在用户做完了目录找到，SHA256 `def395e59bb6794ffa923033b65870d322ad4483fd1471b26313c5a5351f38c2`吻合，不恢复旧还没做路径。
- 译库ZIP保留`INPUT_PATH`，实际通知为未校对机器译文；rengong不证明人工校对，图片文字排除。
- 私有归档：`INPUT_PATH`，含源码/资源/依赖、冻结译文排版、原生分析、最终改动资源和历史验证。archive_manifest逐项记hash及排除临时件；实际清理由回收凭证决定。
- 技能快照先读SOURCE-NOTES.md；不含差分载荷、整ISO、游戏字库、解密程序、数据库、全译文、字体二进制或密钥。

## 标题资源与文字合同

521剧本在Mode0/ITOC CPK，内嵌CP932 UF字体是不同方言，没有后期UF的文件内调色板。最终回读55151组/67077译文显示对象及117原生UI字面串，121521分支、8515动态名控制、57注音保持；删软行恢复冻结正文。416单位/三行、八字名压力和消息缓冲均只属本作。

分析ELF重建回原生加密EBOOT后完整解码相等。DATA0.DNS认证解密证明镜像DATA0.CPK，再重建认证；块尺寸/元数据不变，不对其他DNS/CPK凭文件名推关系。

| 成员 | 最终SHA256 |
|---|---|
| `/PSP_GAME/SYSDIR/EBOOT.BIN` | `4746d38029cbfa93ac891e1ac3a82f5a13fecd7a156f12a3be56704ef999091a` |
| `/PSP_GAME/USRDIR/CPK/DATA0.CPK` | `f62cde61b821cf0b706c1b75110be9d6a23f4a35568e61f1e35d4003afb24e7d` |
| `/PSP_GAME/INSDIR/DATA0.DNS` | `a1179da3de07dcdcc8a6c92010779f31c9f7a4fe5aaba7c437ad2bacb784ba1f` |

## 字体及被否决路线

N2-v7采用GenRyuMin2 JP Medium，源SHA256 `068ef590265f6e11b67e69b2ea1acdffed7cf9983b1efca17a7a6efed1e26a9c`。源、作者通知、OFL在`INPUT_PATH`。全量3281原生键，所有查询/缓存/排布和16调色板变体已查。源face的cmap预检覆盖译库/原文/原生字符集，最终查询/像素另验。

批准栅格size16、baseline22、outline1.5、scale64、core saturation0.55、gamma0.85、x偏移0。白字黑边变体五级描边alpha为[0,63,127,192,255]，其他配色保留原RGB/填充/透明。64B原生调色板构造器修改先经隔离MIPS检查再重封，不复制地址/代码到其他标题。

B系列先后暴露填充白度、描边粗糙/厚、黑点突出和半透明边缘，单提亮或加粗不能全解。最终重新矢量栅格、填边BOX面积缩采样、预乘调色板拟合，量化后检查溢出。被否决的清alpha/裁边候选不作默认，批准字形在全量及最终资源重读保持。

## 补丁程序演进与验证边界

v1.0锁整ISO hash/长度，仅保留历史；v1.1改19内部源文件摘要和GRCFIL01/GZIP文件相对XOR差分。members.gz SHA256 `a79dc9bc844cfd929ca6bf770a4325f0b9952aff9f73158b2de00c18e57ea933`保留于交付/私有构建，不附技能。

增大的CPK/DNS追加到当前输入实际尾，更新双端序元数据和全部支持的primary/Joliet别名。独立EBOOT副本明确测试。五正例：原版、元数据/填充变化、尾部裁剪、重排/Joliet加额外文件、primary/Joliet EBOOT不同物理位置。十三拒绝例覆盖内容、缺失/歧义路径、格式/路径/输出、载荷损坏。pycdlib独立提取和无归属原字节比较通过；不要把共享模板另做的多extent/描述符版本测试算给本作。

最终GUI沿Solomon Wind：770×410，仅“浏览…”和“生成汉化 ISO”两按钮，邻接只读_简体中文.iso输出、进度/状态/结果；无可见版本、输出选择、额外面板或日志开关，日志写.log.txt。展开/折叠日志版被否决，证据只留历史。

可用GUI测试为GuiHarness.cs，不推荐旧PowerShell模态/异步框架。隔离构建曾缺Get-FileHash，build.ps1改.NET SHA256并拒绝现有EXE。实际重建最终ZIP源码并应用；EXE摘要不同但差分/输出相同，原布局汉化ISO SHA256 `27860f3ae058fc6f6ff226ed7a5f45bdf1b9f02e0e13829fcb16cfe6fdc19306`。

后续PSP交付用[固定模板](../../../psp-iso-patcher-template.md)，增长/别名/构建检查见[成员增长与发布验证](../../../psp-growing-members-and-release-validation.md)，按新标题扩展测试，不整套照搬Garnet。
