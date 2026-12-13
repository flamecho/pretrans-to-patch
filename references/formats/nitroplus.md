# Nitroplus 作品资源：NPA/NPK3与不同脚本运行时

资料层级：厂商材料集，必须二次判型。

## 先拆开容器与脚本

Nitroplus不是一个固定字节码合同。NPA/NPK3是归档；某些作品使用NSS，slow damage则是编译Squirrel .nut。按实际魔数、成员和消费者选择，不能把厂商标签转成统一指令表。

## slow damage的Squirrel链

NPK3构建包含分成员加密/填充和可能的zstd，密钥来自用户原资源，公开资料不附。先核对目录、每个成员摘要与解压长。Squirrel指令本作8字节：arg1 i32、op u8、arg0/arg2/arg3；PREPCALLK取字面量函数名，CALL按this基址和参数数恢复实参。

正文Print是一页，可有多次点击。CommitText的wait_key=true或后续显式WaitTextType才产生输入等待；单换行可软连接，而双换行、<K>、<?>分别进入提交/等待路径。初版“一Print一点击、<K>软行”误合并，修订须以真正函数控制流复核。

## 注册与显示不是同一个事件

MakePaletteOn的tag先注册数据；紧邻两次同tag注册且中间无显示/分支时，后者可覆盖前者。不能把所有注册的key/value都输出。其它MakeRefer、正负反应按钮、教程、OP歌词和地点说明经不同调用，完整范围逐条核对。

## 验证与迁移

保留函数/闭包身份、常量索引、实参和显示/等待事件，检查注册覆盖和分支合流。正文、UI、回想、语音/图像键分别计数，旧阅读排除不适用于全汉化。Squirrel对象序列化与NPK重建需另证，只有导出器不保证可安全写回。

## NPA

NPA 头为签名、版本、键字段、压缩/加密状态、条目数与目录长度。
常见索引自偏移 41 起，条目为 `nameLen,name,type,folderId,offset,size,unpacked`，步长为 `4+nameLen+17`；数据位置为 `41+dir_size+offset`。
名称变换、键组合、内容过滤长度及置换表由具体 EncryptionScheme 选择，不能按作品名猜方案。
方案匹配通过独立成员的解压、语法和长度验证；方案值及密钥属于输入参数，不复制到格式册。

## NSS

NSS 可包含 include、scene/chapter/cut、函数、PRE 文本对象、ruby、voice、字体和点击标签。
显示文本与 SetBacklog 日志字段分别处理；不同稿的近似同文不自动合并。
选择、扉文、歌词与菜单按钮可能来自独立 CreateText / SetChoice / Palette 调用。
按标签大小写、注释、文本对象及实际打印逻辑维护段页，不能简单按物理空行或一条 Print 切分。

## NPK3 / Squirrel

NPK3 头含 minor、16 字节 IV、count 和 tableSize。表与段可使用 AES-256-CBC/PKCS7，段长度决定是否还有 zstd。
目录保存 mode、UTF-8 路径、文件长度、SHA-256 与段数组；按表校验逐成员还原。
密钥由对应实现或输入提供，不能使用其他作品的固定值。
Squirrel 的函数树、独立字面量池及寄存器传参共同确定调用，不能仅搜索字面量文本。
跟踪 LOAD/MOVE/PREPCALLK/CALL 等操作，在条件分支中保存可能的值，不静默丢弃未知参数。
TypeBegin、Print 和 CommitText 的提交与 wait_key 门控决定段与页；<K>、ruby、palette 等按相应 handler 核对。

## 工具与证据入口

用[材料检索](../../scripts/materials/index.md)按下列脚本名查实际来源、适用版本和依赖，再用准备器复制源码及配套模块到独立目录。历史入口不保证支持统一参数；先读其接口合同，不批量执行。

- `npk3.py`：在技能目录运行 `python -B scripts/materials/find.py npk3.py --kind source`。

- `build_text.py`：在技能目录运行 `python -B scripts/materials/find.py build_text.py --kind source`。

- [slow damage：材料检索](../../scripts/materials/index.md)。

- [sweetpool：材料检索](../../scripts/materials/index.md)。

- [あかやあかしやあやかしの：材料检索](../../scripts/materials/index.md)。

本页记载历史结构证据。读取、全量提取、原生无修改重建、译文写回及实际运行分别验收；本轮文档整理没有重新运行历史游戏。
