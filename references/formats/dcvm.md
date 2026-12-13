# DCVM 虚拟机与 ROFS 分页容器

资料层级：虚拟机、段格式与外层容器。

## 分层识别与读取顺序

ROFS负责分页装入/解压；DCVM使用STR、STBL、FTBL、CODE等区段和虚拟机调用。文本、函数名、资源与对象注册可同处一包，必须从显示调用取实参，不按串池顺序导出。

先验证ROFS页头0x19A6、类型及原始/存储长；单zlib与ZPZP多流按各自偏移表消费。DCVM的size含8字节段头，逐段核对范围、个数和EOF。

《プリPia》报告纠正STR池基址为STR块+16、CODE数据为CODE块+20。旧CODE+8产生假指令。该作操作数02为1字节，12/2B为0字节；修订后1049模块完整消费。以上值属于本作，不能只因DCVM魔数相同就照搬。

## 字符串与函数引用

| 编码 | 本作含义 | 禁止的替代 |
|---|---|---|
| push STBL索引 → 37 | STR[STBL[i]] | 把索引直接作为池偏移 |
| push argc → push FTBL项序 → 0B | 模块内函数调用 | 将47 PCALL或0A SYSCALL混为本地调用 |
| pripia_text_out(text,name) | 正文与独立名札 | 按字符串邻近关系猜参数 |
| pripia_append_select(i,k,text,v) | 第3实参为选项 | 按可读性从所有参数挑字 |

通过栈/常量传播保留调用点、参数类型、源串身份与等待事件。本作显示/既读/等待计数互相约束，不是“所有DCVM一串一点击”的证明。

## 范围、重复与验证

整模块正文、名札、选项都等价时可标重复来源，阅读去重不删除底层记录。同串而名札或调用点不同仍是独立显示。fwMsgDialog等系统通道另盘点；全汉化不继承旧叙事排除。

核对段闭合、STBL串首、FTBL索引、实参数量和未知指令清单。保留宏及名字模板；默认值展开是阅读视图。写回需证明段长、引用和归档重建。

## ROFS 与压缩块

ROFS 数据可按 1024 字节分页，页头 `u16 0x19A6 + u16 type + u32 comp + u32 raw`。
type=1 为单 zlib 流；type=2 可为 ZPZP 多流包装，其头提供流数、头长与偏移表。
按表逐流还原并拼接，原始块与压缩块分别识别；未知页头不直接当作文本。

## DCVM 区段

DCVM 区段常为 `[tag][u32 size][data]`，size 含八字节段头。

| 区段 | 用途 |
|---|---|
| STR | 按类型分组的字符串池，池序不等于显示序 |
| FTBL | 名称、地址、flags 等符号信息，funcid 在各块内解释 |
| CODE | 导出桩、函数体和调用；部分代码只注册对象 |
| STBL | `size,count,offsets[count]`，偏移基准由 STR 布局确认 |

STBL 可提供编译发射序，使用前核对引用与实际调用；不能由可读串邻近地址猜偏移基准。
VM 的立即数宽度、栈式跳转和局部符号地址依据读取原语确定，不继承特定主程序的指令表地址。

## 文本与状态

正文、心声、选择、资源、标签及姓名可能同池存储，通过引用用途分类。
消息末控制、选择组、样式和变量按显示调用解释，不按行首字符、串长或池序排除。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `vm2.py`：在技能目录运行 `python -B scripts/materials/find.py vm2.py --kind source`。

- `dis.py`：在技能目录运行 `python -B scripts/materials/find.py dis.py --kind source`。

- `build_pia.py`：在技能目录运行 `python -B scripts/materials/find.py build_pia.py --kind source`。

- [プリPia：材料检索](../../scripts/materials/index.md)。

- [オルフレール ～幸福の花束～：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
