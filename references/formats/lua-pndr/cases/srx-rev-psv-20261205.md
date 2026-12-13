# スカーレッドライダーゼクス Rev：PSV / Vita3K 验收案例

本例针对 PSV/Vita3K 的《スカーレッドライダーゼクス Rev》。Lua 文字与 PVF、SELF 容器及模拟器崩溃证据分别处理；静态往返不能证明目标认证、GPU 或真实设备兼容。

用户在2026-12-05的v0.1.2启动修复后验收。代理未启动游戏或模拟器，不作全路线或硬件运行通过声明。

## 字体和排版：本作参数

沿scePvfOpen index1追本机模块，实际为jpn1.pvf / SCE Matisse JPN，纠正初期Rodin判断。原生weight500不足以据此选中文500字重。

用户批准思源宋体简体中文Regular400、原15/16/18pt、128dpi、原生1.8px字距，不合成加粗/描边。十字“世界生命心音未来少年”由实际原PVF和候选轮廓渲染，是CPU预览，不是GPU截图或运行证明。

保留轮廓/hinting的子集更名SRXRev Chinese Serif，5509360字节、cmap9220，最终必需2864字符缺字0。保留GB2312改名域及原kana/Latin/symbol，不保证任意Unicode输入。最终16/18pt样本像素及全部必需字在15/16/18pt的度量与批准源一致。原生font pool为10MiB；文件小于pool不等于峰值内存通过。

源字体SHA-256为`78aa7a328fd974df2d688c8a9fd74a33d8334dfa84ab24d9d11efb2ffc464117`，最终字体为`91d0c32d0eeb1d8ef09abeeca910089ee10ba4ad7074a549818c6d2657c15262`；源和许可留共享字体库。

默认名为麻黄/晶。先映射静态角色标签，再替换自定义名；bonus语音键保留，只改显示标签。easing.lua为CP932，其余UTF-8/BOM。原luac因缺MSVCR120D.dll不能启动，只报告词法/控制检查通过，不冒称编译语法测试成功。软行冻结正文、页与控制；Nightfly O'Note等多词名字不可拆，各界面宽高是本作参数。

## 启动失败与受限修复

v0.1.1的明文/压缩C0 SELF可解出预期ELF，导入与字体调用参数静态通过，但用户Vita3K立即崩溃。重复日志为读`0x51147CFB7`的EXCEPTION_ACCESS_VIOLATION；Windows记录`VCRUNTIME140.dll+0x12251`，指令`vmovdqu ymm5,[rdx+r8-0x20]`。

所装Vita3K.exe。其ELF导出还从SELF.header_length处读镜像头/表。旧EBOOT在0x1000..0x10DF保留零售密文，首p_filesz被误读为9047CFD7，正常值为1003C4。受限模型独立显示copy越界；由崩溃推定的映射基址给出`0x400000000+0x81000000+0x9047CFD7-0x20 = 0x51147CFB7`，不冒称进程寄存器实测。

v0.1.2在该空隙补匹配224字节ELF前缀，文件大小、压缩块及解码ELF保持。两个PT_LOAD导出copy均落合法源/目标范围。偏移和镜像位置仅适用于该loader及构建，通用经验是检查所有启用读取路径。


scePvfOpenUserFile修改、排序导入槽、静态标题和API参数留源码快照；不是可移植EBOOT补丁。


源构建标识：`PCSG00745`。这些标识用于匹配本案例输入，不证明运行兼容。
