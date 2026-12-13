# Garnet Cradle Portable PSP：技术案例

案例源为 PSP《Garnet Cradle Portable》。原生字体、认证资源与可增长成员的 ISO 包装分层验证；译库字段名不能证明人工校对，图中文字未自动纳入范围。

用户验收最终双按钮工具；回收。`user_accepted:true`，`runtime_tested:false`不变，构建者未启动游戏/模拟器/硬件。数量、地址、字体、容器及差分格式不作其他游戏默认值。

## 标题资源与文字合同

521剧本在Mode0/ITOC CPK，内嵌CP932 UF字体是不同方言，没有后期UF的文件内调色板。最终回读55151组/67077译文显示对象及117原生UI字面串，121521分支、8515动态名控制、57注音保持；删软行恢复冻结正文。416单位/三行、八字名压力和消息缓冲均只属本作。

分析ELF重建回原生加密EBOOT后完整解码相等。DATA0.DNS认证解密证明镜像DATA0.CPK，再重建认证；块尺寸/元数据不变，不对其他DNS/CPK凭文件名推关系。

- `/PSP_GAME/SYSDIR/EBOOT.BIN`
- `/PSP_GAME/USRDIR/CPK/DATA0.CPK`
- `/PSP_GAME/INSDIR/DATA0.DNS`

## 字体及被否决路线

N2-v7采用GenRyuMin2 JP Medium，源字体版本、作者通知与 OFL 许可需由使用者在合法来源核对。全量3281原生键，所有查询/缓存/排布和16调色板变体已查。源face的cmap预检覆盖译库/原文/原生字符集，最终查询/像素另验。

批准栅格size16、baseline22、outline1.5、scale64、core saturation0.55、gamma0.85、x偏移0。白字黑边变体五级描边alpha为[0,63,127,192,255]，其他配色保留原RGB/填充/透明。64B原生调色板构造器修改先经隔离MIPS检查再重封，不复制地址/代码到其他标题。

B系列先后暴露填充白度、描边粗糙/厚、黑点突出和半透明边缘，单提亮或加粗不能全解。最终重新矢量栅格、填边BOX面积缩采样、预乘调色板拟合，量化后检查溢出。被否决的清alpha/裁边候选不作默认，批准字形在全量及最终资源重读保持。

## 补丁程序演进与验证边界

v1.0锁整ISO hash/长度，仅保留历史；v1.1改19内部源文件摘要和GRCFIL01/GZIP文件相对XOR差分。members.gz保留于交付/私有构建，不附技能。

增大的CPK/DNS追加到当前输入实际尾，更新双端序元数据和全部支持的primary/Joliet别名。独立EBOOT副本明确测试。五正例：原版、元数据/填充变化、尾部裁剪、重排/Joliet加额外文件、primary/Joliet EBOOT不同物理位置。十三拒绝例覆盖内容、缺失/歧义路径、格式/路径/输出、载荷损坏。pycdlib独立提取和无归属原字节比较通过；不要把共享模板另做的多extent/描述符版本测试算给本作。

最终GUI沿Solomon Wind：770×410，仅“浏览…”和“生成汉化 ISO”两按钮，邻接只读_简体中文.iso输出、进度/状态/结果；无可见版本、输出选择、额外面板或日志开关，日志写.log.txt。展开/折叠日志版被否决，证据只留历史。

可用GUI测试为GuiHarness.cs，不推荐旧PowerShell模态/异步框架。隔离构建曾缺Get-FileHash，build.ps1改.NET SHA256并拒绝现有EXE。实际重建最终ZIP源码并应用；EXE摘要不同但差分/输出相同，原布局汉化ISO。

后续PSP交付用[固定模板](../../../psp-iso-patcher-template.md)，增长/别名/构建检查见[成员增长与发布验证](../../../psp-growing-members-and-release-validation.md)，按新标题扩展测试，不整套照搬Garnet。

源构建标识：`ULJM05858`。这些标识用于匹配本案例输入，不证明运行兼容。
