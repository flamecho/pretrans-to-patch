# スカーレッドライダーゼクス Rev：PSV / Vita3K 验收案例

用户在2026-12-05的v0.1.2启动修复后验收。代理未启动游戏或模拟器，不作全路线或硬件运行通过声明。

## 范围与成品身份

- Title ID为PCSG00745，用户提供本体APP_VER01.00 / VERSION01.01。
- LukPlus ADV/Pndr Lua；CPK共2880成员、434个Lua，406脚本修改，2474个打包成员原字节保留。
- 汉化25199记录，含23620对白页、1386选择，以及系统、设置、标签、默认名、章节摘要、解锁/存档标题和38条英语存档副题。图片文字排除；36个独立签名系统奖杯保留原样，另给中文参考表。
- SQLite优先machineTrans.rengong，但供稿声明是DeepSeek-V4.1-Flash未校对机翻、CC BY-NC-ND4.0。字段名不是人工校对证据，未调用外部翻译API。
- 原PKG SHA-256：`19c218cecf057916864ae82ac467c97a6ef33a7a92288aacd7c79133316dda11`。
- 原CPK：`599b2dadf48c714818b9a54015ed0dc5b5e53da390b11dc8b510459897fde47c`。
- 原EBOOT：`853df7212792b7c4d8a62d77c34503ee4a4c6eb89dce06c8176f96264c1a0651`。

成品留用户指定PSV交付目录，以下历史身份保持不改：

| 成品 | SHA-256 |
|---|---|
| v0.1.2 Vita3K手动覆盖、待复测、20261205 ZIP | `7e8819c019756a88b2de916dde9674c4a2c274f5a77f61c8e8722cd004ed9594` |
| v0.1.2启动修正小包、待复测、20261205 ZIP | `4efbfda0907559ae173964602f5df03843aa8606685801714083a7287c46ef71` |
| v0.1.1硬件rePatch、静态验证、20261204 ZIP | `38e806643dbce13ecf4547d4d06b8c4acadcb6f6574a9e5b0817659f11103d62` |

文件名中的待复测为保留的历史标签，最终验收记录另行覆盖其状态；本次只验收Vita3K v0.1.2，旧硬件包保留但没有硬件运行验收。

## 字体和排版：本作参数

沿scePvfOpen index1追本机模块，实际为jpn1.pvf / SCE Matisse JPN，纠正初期Rodin判断。原生weight500不足以据此选中文500字重。

用户批准思源宋体简体中文Regular400、原15/16/18pt、128dpi、原生1.8px字距，不合成加粗/描边。十字“世界生命心音未来少年”由实际原PVF和候选轮廓渲染，是CPU预览，不是GPU截图或运行证明。

保留轮廓/hinting的子集更名SRXRev Chinese Serif，5509360字节、cmap9220，最终必需2864字符缺字0。保留GB2312改名域及原kana/Latin/symbol，不保证任意Unicode输入。最终16/18pt样本像素及全部必需字在15/16/18pt的度量与批准源一致。原生font pool为10MiB；文件小于pool不等于峰值内存通过。

源字体SHA-256为`78aa7a328fd974df2d688c8a9fd74a33d8334dfa84ab24d9d11efb2ffc464117`，最终字体为`91d0c32d0eeb1d8ef09abeeca910089ee10ba4ad7074a549818c6d2657c15262`；源和许可留共享字体库。

默认名为麻黄/晶。先映射静态角色标签，再替换自定义名；bonus语音键保留，只改显示标签。easing.lua为CP932，其余UTF-8/BOM。原luac因缺MSVCR120D.dll不能启动，只报告词法/控制检查通过，不冒称编译语法测试成功。软行冻结正文、页与控制；Nightfly O'Note等多词名字不可拆，各界面宽高是本作参数。

## 启动失败与受限修复

v0.1.1的明文/压缩C0 SELF可解出预期ELF，导入与字体调用参数静态通过，但用户Vita3K立即崩溃。重复日志为读`0x51147CFB7`的EXCEPTION_ACCESS_VIOLATION；Windows记录`VCRUNTIME140.dll+0x12251`，指令`vmovdqu ymm5,[rdx+r8-0x20]`。

所装Vita3K.exe SHA-256为`3dc37dc8813c0cc5a359d9536ffd7e14de4e8c18b884bdfca4874b161c37ec56`。其ELF导出还从SELF.header_length处读镜像头/表。旧EBOOT在0x1000..0x10DF保留零售密文，首p_filesz被误读为9047CFD7，正常值为1003C4。受限模型独立显示copy越界；由崩溃推定的映射基址给出`0x400000000+0x81000000+0x9047CFD7-0x20 = 0x51147CFB7`，不冒称进程寄存器实测。

v0.1.2在该空隙补匹配224字节ELF前缀，文件大小、压缩块及解码ELF保持。两个PT_LOAD导出copy均落合法源/目标范围。偏移和镜像位置仅适用于该loader及构建，通用经验是检查所有启用读取路径。

- 新EBOOT：`b0667ad595e78d6494cb8ff031f88964fcd07deb4ba20afcfd8387efcb9eac8d`。
- 保持的汉化CPK：`1cd8ac263c6c6632383b3c84c63b06b7871619de79a420a9025d3cb89cc26ac2`。
- 解码后汉化ELF：`efe1453977eb2f8e28c4473a0641bb63fbb4a1824e236da90cf5fcdd043337f0`。

scePvfOpenUserFile修改、排序导入槽、静态标题和API参数留源码快照；不是可移植EBOOT补丁。

## 归档与复现限制

源码/证据归档中的sources是历史专用构建器和诊断程序，有固定输入，不是自包含通用命令。先查archive-manifest.json，再从用户原资源恢复解包、依赖与模块分析，不原样执行旧builder。

私有持久报告保留验收ZIP身份、冻结文本/脚本、字体比较、崩溃和回收凭证。技能不附完整PKG/CPK/EBOOT/ELF、固件模块/字体、密钥、译库或成品ZIP。原输入、共享字体及最终输出保留，任务目录只有核验归档后才按closeout凭证回收。
