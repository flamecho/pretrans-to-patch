# 光盘镜像与 CHD：平台包装，不是游戏引擎

本页处理原始扇区、ISO9660/UDF与CHD导出。完成镜像读取后，内部容器、脚本和字体仍各自判型。`.bin/.img/.mdf`后缀不决定扇区模式，不能用高熵或偶然魔数认加密/平台。

## DiscJuggler CDI v3 的受限 ISO 视图

只有在 CDI 尾部版本/描述符偏移可解析、会话与轨道数明确、轨道模式及扇区大小受支持，且 `pregap + track length = total length` 并闭合到描述符起点后，才可使用 [cdi_iso9660.py](../../scripts/extraction/cdi_iso9660.py)。当前实现只接受单会话、单条 2048 字节 MODE1 数据轨，并要求在轨道 LBA 16 找到 ISO9660 PVD、卷描述符终止符及自洽的 2048 字节逻辑块；目录和成员 extent 必须落在声明卷空间内。

工具把源 CDI 保持为只读随机访问视图，不生成整盘 ISO 副本；`list` 输出逻辑成员名、ISO 内偏移及大小，`extract` 只写出一个精确成员，遇到重名时要求用 `--iso-offset` 消歧，并拒绝覆盖已有文件或源文件。默认以严格 CP932 解码 PVD 主目录名；仅适用于经证的旧日文盘扩展，不代替 Joliet/Unicode 目录支持。多轨、混合/音轨、MODE2、2352 原始轨、Joliet、Rock Ridge、UDF、多段或交错成员均明确拒绝或不支持；遇到这些格式应改用能逐轨列出布局的专用工具，不能按 `.cdi` 后缀跳过轨道核验。

验证使用 `test_extraction_contracts.py` 的合成 CDI/PVD/extent 样例；通过仅证明受限描述符与目录读取合同，不证明任意 DiscJuggler 变体或具体游戏运行兼容。

## 先从描述文件和真实扇区确认

《S-Tripper》的CloneCD是MODE1/2352，用户数据从每扇区+16读取；《Love Mission 特別編》的BIN则由CUE明确为MODE1/2048，直接就是逻辑ISO，不必再去16字节。RefineBP的BIN/CUE只证明拿到特典盘，容器成功不说明本篇正文存在。

先解析CUE/CCD、会话/轨道、同步头和MODE字节，再用PVD及多个文件extent交叉。镜像目录里的子通道SUB与ISO用户数据分开；不为只提取少数资源额外落一份整盘副本。

优先使用 `chdman`；自有解码器仅用于已支持的压缩器和映射类型。
以下字段用于实现或排错，已有可靠导出结果时不重复解码。

## 判据与前置

- 签名为 `MComprHD`，本册布局适用于 `version=5`；多字节字段采用大端序。
- `compressors[0..3]` 为四字节压缩器标识，按标识选择支持的实现。
- 自有实现仅在明确支持的压缩器和映射类型内复用；优先通过官方chdman取得逻辑数据。

## CHD v5 头部（文件偏移，大端）

| off | 宽 | 字段 |
|---|---|---|
| 0x00 | 8 | `"MComprHD"` |
| 0x08 | 4 | header length（=124） |
| 0x0C | 4 | version（=5） |
| 0x10 | 16 | compressors[4] |
| 0x20 | 8 | logicalbytes |
| 0x28 | 8 | mapoffset |
| 0x30 | 8 | metaoffset |
| 0x38 | 4 | hunkbytes |
| 0x3C | 4 | unitbytes |
| 0x40/0x54/0x68 | 20×3 | rawsha1 / sha1 / parentsha1 |

`hunkcount = ceil(logicalbytes / hunkbytes)`；`rawsha1` 对应 CHD 逻辑数据。

## map 头（`mapoffset` 起 16 B，大端）

| off | 宽 | 字段 |
|---|---|---|
| 0 | 4 | mapbytes（后续压缩 map 流的字节数） |
| 4 | 6 | firstoffs（首个 hunk 数据偏移） |
| 10 | 2 | mapcrc（CRC16 over 解出的 12 B×hunkcount） |
| 12 | 1 | lengthbits |
| 13 | 1 | selfbits |
| 14 | 1 | parentbits |
| 15 | 1 | — |

map 流在 `mapoffset+16`，长 `mapbytes`，由 Huffman 类型流和位流参数构成。

## map 解码（两遍）

第一遍解码类型，`create_huffman_decoder(16, 8)` 的参数为 numcodes=16、maxbits=8，码长占 4 bit。

- 导树：`v=read(4)`；v≠1 时码长为 v。v=1 时再读值，值为 1 则码长为 1，否则重复该值 `read(4)+3` 次。
- 生成 canonical 码及 `1<<8` 查表；解码时 `peek(8)` 查表，再消费实际码长。
- 解出 hunkcount 个类型：`7=RLE_SMALL` 重复前类型 `2+n` 次；`8=RLE_LARGE` 重复 `2+16+(hi<<4)+lo` 次。
- `9/10=SELF_0/1`、`11=PARENT_SELF`、`12/13=PARENT_0/1` 在第二遍归一化。

第二遍读取 length/offset/crc，位流为 MSB-first：

| 类型 | 读法 |
|---|---|
| `0..3`（压缩器 n） | `len=read(lengthbits)`；`curoffset+=len`；`crc=read(16)` |
| `4`（NONE） | `len=hunkbytes`；`curoffset+=len`；`crc=read(16)` |
| `5`（SELF） | `offset=read(selfbits)`（SELF 引用 hunk 编号） |
| `6`（PARENT） | `offset=read(parentbits)` |
| `9/10` | `offset=last_self`(+1)，归化为 5、不读位 |
| `11/12/13` | `last_parent` 递推，归化为 6、不读位 |

`curoffset` 初值为 `firstoffs`，跨 hunk 累积。

## hunk 还原

- `0..3`：按 map 的 `[offset, offset+len)` 及 `compressors[n]` 解压，结果长度为 hunkbytes。
- `4`：读取原始 len 字节。
- `5`：引用逻辑偏移 `offset*hunkbytes` 的数据；顺序写出实现须支持该引用方向。
- `6`：需要父镜像及相应引用实现，不按普通 hunk 处理。

压缩长度由 map 提供，不另扫描 zstd 帧猜长度。输出逻辑长度须等于 logicalbytes。

## 完整性校验

自有解码器在还原过程中检查 map CRC16、数据 hunk CRC16 及逻辑长度。
SELF/PARENT 引用项不携带独立数据 CRC，不将其零值作为校验失败。
有完整逻辑数据时可核对 `rawsha1`；已改变扇区布局的 ISO 不直接与该摘要比较。
可靠工具已有通过记录时复用，不为文本提取追加整盘哈希。

## 字段注意事项

- hunkbytes 从头字段读取，不套用 DVD 默认值。
- compressors 按四字节大端转 ASCII，不按整数值选择压缩器。
- metaoffset 指向元数据，首个数据 hunk 由 firstoffs 定位。

## 数据扇区位移

extent 读取结果不符预期时，先核对扇区模式和用户区起点；高熵不证明整盘加密。
确有插入扇区时，用多个独立文件的已知明文计算 `实际扇区 − 表内 extent`，
一致差值结合文件结构确认位移，单个短魔数不足以定值。

位移仅应用于受影响区域；目录位于插入点之前时保持原地址。修正后核对相关文件结构。
工具 `ccdimg.py extract --shift <已确认扇区数>`；不按文件偏移是否为 2048 倍数判断位移。

### CloneCD 用户区

| 写法 | 用户区起点 | 判据 |
|---|---|---|
| `TRACK 1 MODE1/2352` | 扇区 +16 | `.cue` 或 `.ccd` 里的 `[TRACK] MODEDATA` |
| `TRACK 1 MODE2/2352` | 扇区 +24（Form1，含 8 B 子头） | 同上，并核对扇区子头 |

MODE2 Form1 按 +16 读取会偏差 8 字节；先核对模式再判断位移。

## 历史工具与交付边界

从[材料检索](../../scripts/materials/index.md)寻找 `ccdimg.py`、`chd_to_iso`及匹配压缩器说明。优先使用[依赖说明](../dependencies.md)中的官方chdman；自制读取器只覆盖其明确支持的map/codec，不附第三方实现。

镜像导出检查与剧情提取分开。先证明镜像逻辑扇区/成员身份，再进实际脚本；未知codec、缺父镜像或损坏数据应停在对应层并报告，不能把未解文件当无文字。
