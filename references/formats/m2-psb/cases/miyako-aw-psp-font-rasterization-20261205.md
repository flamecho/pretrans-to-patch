# 雅恋～MIYAKO～ あわゆきのうたげ PSP：字库重栅格与交付验收

本页记录本作的 PSP 字库更新。可复用方法见[固定格调色板字库栅格检查](../../../palette-fixed-cell-font-rasterization.md)、[字库替换流程](../../../font-replacement-workflow.md)和[PSP 资源/补丁器流程](../../../psp-disc-and-patcher-workflow.md)。以下字号调用、PSB/CI4 结构、资源数、像素计数和哈希只属于本作。

## 交付与验收身份

- 游戏：`ULJM06070`，《雅恋 ～MIYAKO～ あわゆきのうたげ》，PSP 日版。
- 用户验收日期：2026-12-05。用户确认表示接受成品；本轮未由代理启动游戏/模拟器，也未人工操作补丁器 GUI。`runtime_tested: false`。
- 交付文件夹：`INPUT_PATH`。文件包括 EXE、使用说明、发布清单和 `SHA256SUMS.txt`。
- EXE：70,647,464 字节，SHA-256 `e32f89b9348880ccf1880f30b597a41fc64fa12491ac6f53c202169f0f24c909`。
- 外层交付 ZIP：`INPUT_PATH`，70,650,932 字节，SHA-256 `c71c0a28bf9f7a5857899c826a10ad83c91310833a0b1de0f6f7eb2eb78e900d`。收尾复核时先前记录的 ZIP 文件未在交付目录及已查找位置找到；基于用户此前已授权的打包要求，从 PSP 交付目录内原样四个文件另建 `_r2` ZIP，未改动 EXE 或其余交付文件。独立校验确认成员集合、CRC、大小和每个 SHA-256 均与源文件一致。先前记录的 ZIP SHA-256 为 `5653a9ead091d5eff6bcc7038f657dc79238d6e658e42e27bb94d043bd6fc066`，其文件当前未定位。
- EXE 内差分 `miyako.delta`：58,931,965 字节，SHA-256 `9816f9153e4f550f8694ef7b7a7bf58966a7f4a592b30c41d9697cfc1c2f7706`。差分重建 ISO 与候选 ISO 相同：SHA-256 `0d35d2b1c2514b9f3be2bb0ab76bfce425d3714191fdcdc102cd9fa55cb8b249`。完整 ISO 未交付。
- 本轮的 EXE 静态资源检查通过；隐藏 Tk 负载烟测通过。可见 GUI 和通过 GUI 实际生成 ISO 均未测试。此前用户对补丁逻辑的测试不扩写为本轮代理运行测试。

## 本作字库与调用证据

- 本作有 6 个字体槽，含 8、16、24px 字库及变体0/1，共36份资源；本次补丁沿用槽位分配，只更新 `font_body.bin` 与 `font_info.psb.m`，其余6个替换成员维持既有哈希。
- 普通对白仍请求16px；辞典大标题能调用24px，辞典正文仍是16px。两套字库共存不代表普通对白自动切到24px。本轮不改字号调用或正文，只更新各尺寸字库。
- 16px/24px正文对比按480×272画布、实际 glyph 记录、advance 和400px正文宽度离线合成：同一段长句在16px排两行、24px排三行。它是CPU预览，不是PSP GPU滤镜或游戏实机截图。图见`assets/cases/miyako-aw-psp-20261205/previews/`。

## 栅格与独立读回结果

- 用户确认的十字符样张为“一彩雪晴明泉，。！？”；覆盖36份资源，共360组样字。方案按24倍采样后BOX面积下采样，并使用每份读回字库自己的CI4调色板。345/360条样字像素记录变化；advance、格宽、名义字高变化0；格外像素丢弃0。
- 全量构建`production_fonts_rasterized_20261205_r3`共36份，每份覆盖3,242个必需字符，总计116,712项映射/字形查找。独立编译读回确认空可见字0、atlas越界0、必需advance漂移0；597张旧atlas页保持像素一致。完整简报和压缩归档报告在`assets/cases/miyako-aw-psp-20261205/evidence/`。
- 失败教训：r2有4份24px变体1的CJK字在实际调色板量化后比原advance格多出1px，批次因此失败。r3没有裁掉外沿，也没有扩大字距；只对超出格宽的字形作小幅局部拟合、保留原advance，再重新量化、读回并核对已批准样字。此处理是本作版式允许下的修复案例，不是其他字库的默认压缩规则。
- 预览记录也区分了描边/字芯、字形墨迹高度与名义字号。图像“看起来更大/更顺”不能单独证明字库选择、字距或运行时 GPU 滤镜正确。

## 可复用工具与非通用资料

- 通用的[verify_release_bundle_zip.py](../../../../scripts/verify_release_bundle_zip.py)可比对一个扁平 ZIP 与交付目录内文件的成员集合、CRC、大小和 SHA-256；配套无资源测试为[test_verify_release_bundle_zip.py](../../../../scripts/test_verify_release_bundle_zip.py)。它不能替代 PyInstaller 内部载荷检查、游戏格式解析或运行时测试。
- 本作生产器和资源读取器已作为标题专用源码保留，可在[材料检索](../../../../scripts/materials/index.md)按本作及脚本名选择来源并准备副本保留，依赖本作 PSB/MPSB 结构、字体源配置、36份基线、文本字形集合与外部 `PsBuild`/`PsbDecompile`，没有当作通用字库重建器。未来项目应先适配自己的格式，再复用栅格检查和 ZIP 工具。
- 精简证据及6张小预览存放在`assets/cases/miyako-aw-psp-20261205/`；不含原始游戏、ISO、完整字库、翻译库或发布 EXE。`archive-index.json`锁定归档内容的 SHA-256。

## 验收后清理

- 仅处理本作工作目录内冻结清理计划所列路径：旧候选、scratch试验、临时ISO/差分构建与读回目录、过时预览及指定缓存/调试产物。最终字库、基线、源码、译库、持久审计和已验收交付文件保留。
- 164个精确目标中，162项具有可核对的回收站收据和负载，合计31,249个文件、28,552,968,635字节（约26.592GiB）。未执行永久删除或清空回收站。
- `preview/font_rasterization_20261205_r2`和`preview/font_rasterization_20261205_r3`两个目录原路径已消失，但无法建立可靠的回收站收据与负载对应关系，未计为成功回收。清理结案和逐项记录保存在案例`evidence/`中。

## Later compatibility wrapper acceptance

用户于2026-12-07验收仅修改包装兼容性的修订。当前实际保留位置、全部原生文件冻结证据和回收凭证见[双标题兼容案例](../../mes-res/cases/psp-aaa-compatibility-20261207.md)。此前字体/原生参数仍是本作历史证据，后续包装修订没有引入新栅格参数。
