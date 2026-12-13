# VFS3与Rhapsody三作：共享zstd和不同消息格式

资料层级：容器/编解码与作品脚本分层。

## 先读容器，之后分别判脚本

VFS3的名字表、目录、存储/原始长和压缩块表是外层合同；PAK或talk.dat/message.bin才是内层。三作共用容器工具不证明消息语法可互换，图形PAK中假名样字节也不是正文。

已证头含目录表，28 字节目录项后为文件数和 40 字节文件项；随后指针定位块长表与 UTF-16LE 名称表。成员偏移可相对紧随指针区的数据基址，须按当前归档范围与签名证明，不能省略坐标基准核验。

## zstd共享状态与块长表

无帧头块按同一文件组成连续zstd帧，块间共享熵表，不能逐块独立zstd解码。还原帧头和每块类型/尺寸前，先确认块长正负/原始语义和最后块，输出总长必须等声明。

首作按文件分记录块长；二/三作是扁平数组，额外元数据u32不进帧。把元数据当块长会Data corruption。块长之和、存储长、原始长与表末都要闭合，不能通过换起点试到能读几句就接受。

## 三种消息消费者

首作TOWN2J.PAK、二作message.bin、三作talk.dat+script.dat分别建立配置。二作记录前缀有两型，同一长度不变量必须与结尾opcode、极大候选一起判定，单看前一字节01会被ID高位诱骗。

三作talk.dat索引入口可共享前一框收尾；script.dat另有32+u8长度的文本槽。相邻槽无指令只提供追加线索，有指令不必然都是输入等待；最终点击/替换以匹配消费者核对。详细旧表的0x08/0x10偏移矛盾尚未独立消解，保留冲突，不静默取一个。

## 旧稿、字形和范围

二作field.pak有旧稿，与message.bin修订方向一致，需保留比较依据；不可把旧稿独有字符串盲补进新版。字库表证明的＠/￥可能是字面符号，不按外观当控制删除。日记、notebook、系统/战斗表分别盘点，全汉化不继承原阅读排除。

每作分别对目录、解压、消息记录、所有显示通道与字符来源闭合；旧阅读器对选项未证的范围仍标未证。原生压缩/索引重建和运行需另验。

需要核对 40 字节成员记录、两种块表闭合数、三作完整脚本布局、历史例外及 talk 索引冲突时，读[三作方言与压缩块合同](vfs3-pak/details/title-dialects.md)。详页保留全部算法、数值、表格和未解决假设。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `rhapsody_vfs.py`：在技能目录运行 `python -B scripts/materials/find.py rhapsody_vfs.py --kind source`。

- `mk_extract.py`：在技能目录运行 `python -B scripts/materials/find.py mk_extract.py --kind source`。

- `mk2_extract.py`：在技能目录运行 `python -B scripts/materials/find.py mk2_extract.py --kind source`。

- `mk3_extract.py`：在技能目录运行 `python -B scripts/materials/find.py mk3_extract.py --kind source`。

- [マール王国の人形姫：材料检索](../../scripts/materials/index.md)。

- [リトルプリンセス マール王国の人形姫２：材料检索](../../scripts/materials/index.md)。

- [天使のプレゼント マール王国物語：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
