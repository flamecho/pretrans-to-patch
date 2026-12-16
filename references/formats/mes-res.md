# MES / RES：独立方言、字节消费者与资源镜像

资料层级：扩展名材料组；PC与PSP不视为同引擎。

## 两条已证路线分别处理

Chronostasia PSP、MIYAKO PC和其它MES作品不共享通用指令表。先识别版本、记录目录和原生显示消费者，RES/preload是资源载体，不是字体或剧情语法的证据。Silver Chaos等旧tag命中不能当同族。

## Chronostasia：目录与消息

MES.DAT有u32数量、172个(offset,size)和0x40文件名槽；已证剧情块为v3，命令区起点按8+6×n-2求。字符串字节加20后CP932，4E姓名牌、4F正文/心声、50选择。目录项数和字节变换只适用于确证本版。

原阅读只收137剧情块，35系统块另有菜单/存档/鉴赏。完整汉化不能复制原过滤宣布全可见完成。$f、$n、$a分别是默认名、昵称和修理熊名，保持模板身份；BOOT全零占位，解密EBOOT仅分析用途。

扩脚本需重建地址标志、长度、跳转与各数据区。请求名→目录→资源→缓存链必须画清，程序内嵌目录、RES/preload可能同时活跃，不能只改抽出的一个MES。

## MIYAKO：字库全覆盖也可能乱码

v1.5原生x86证据表明低层能把ASCII引号当半角glyph，上层却固定推进2字节，后续汉字或换行错位。cmap完整和CP932严格解码均抓不到此约束。取故障原记录逐步记录cursor、解码字节、返回advance和上层推进，再查末尾NUL/换行。

历史修复52条，涉及81个ASCII引号及少量冒号/S，改用现有双字节字形；这是明确授权的文字/字符修订，不属于只改软行。不能给所有MES或引擎统一全角化。修复应以原包为基线，逆向恢复所有非显示字段和跳转索引。

## 字体、ISO与开场媒体

每套IMG位图和GDI UI字体分别测映射、基线、bearing、advance、palette和描边。字体描述与像素不能重复平移；十字批准不代表全部required glyph/未知slot通过。

实际窄／全宽采样也须沿运行时确认；固定网格不意味着 ASCII 必须半字号，故意留白的格位应单独分类，不能用非空字形数代替覆盖。系统／原生字符串可能分别走 CP932 和 UTF-8，默认输入动作、静态角色表与已保存个人资料值各有来源。

开场不播或标题进不去要检查正式补丁器产出的ISO：目录长度、物理extent、文件尾、嵌套路径与预载镜像。资源文件变更却保留旧目录长度可截断读取，无依据重排整盘也会引入新问题。封装兼容修订冻结已验收native文件哈希，只改变确证ISO映射。

物理写入范围从用户当前镜像重新计算。重排、填充／元数据变化和文件多区段是不同输入；多区段测试至少在某个实际修改段内部切分 extent，确认写入跨度随之增加，才证明真正跨区段。抽取文件哈希相同不能证明未改的 ISO 元数据、文件尾或顺序读取路径均正确；兼容修订保持译文、字库和 EBOOT 基线。

## 读取、原生验证和运行

正文、名札、选项、UI、字库、代码与缓存分别对账。最终包重新提取并比较，CPU字节消费者、包回读与用户实测分开记录。专题入口：[Chronostasia](mes-res/cases/chronostasia-psp.md)、[PC基线](mes-res/cases/miyako-pc-baseline-20261204.md)、[引号消费者修订](mes-res/cases/miyako-pc-quote-consumer-20261209.md)、[PSP封装兼容](mes-res/cases/psp-aaa-compatibility-20261207.md)。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `chronostasia_psp_extract.py`：在技能目录运行 `python -B scripts/materials/find.py chronostasia_psp_extract.py --kind source`。

- `mes_format.py`：在技能目录运行 `python -B scripts/materials/find.py mes_format.py --kind source`。

- `native_consumer.py`：在技能目录运行 `python -B scripts/materials/find.py native_consumer.py --kind source`。

- `build_eboot_patch.py`：在技能目录运行 `python -B scripts/materials/find.py build_eboot_patch.py --kind source`。

- [Chronostasia ISO 目录长度回归](../../scripts/materials/objects/40/401349e53f01cc946f9f8a6b1508a4a85a466a07fe69e89032cae9effbc364cd.py)与[字体统一性检查](../../scripts/materials/objects/92/928748b73dadc0765f46a9c0a65486cefee7702d2e30303a6fc20333210993db.py)：分别覆盖目录记录和本作字库。
- [MIYAKO 最终引号包验证](../../scripts/materials/objects/1b/1bfa7381dff1b71ceaff1b2a35d5932113510a7dabdd455a91220b7508228448.py)：与同修订的 `native_consumer.py`、`mes_format.py` 配套，核对已授权字符变化及其余结构。

- クロノスタシア：结构知识卡。

- MIYAKO：结构知识卡。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
