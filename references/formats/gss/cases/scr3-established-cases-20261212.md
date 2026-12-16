# 已有报告建立的GSS/SCR路由：SWEET CLOWN与死神と少女

旧private case只保存字体/换行revision，因此被放到unclassified，不能反推原作品脚本未识别。现按原始报告把已知部分路由回来；不重写已批准case的参数或验收状态。

## SWEET CLOWN

原始报告已证明SCRDATA.BIN/ARC为LSDARC V.100，386项全部未压缩；SCR3.00为16byte头、u16 opcode/u16 full-size/u16 id、typed operands，全386按size严格铺满。正文0x5A/0xFC、章节0xF0、选项0x5C与后缀FLAG，姓名format slots与@GameLast分别识别。该版\n为soft、\c清框wait；0x5A/0xFC互斥固定/自定义名对可只在reading投影折叠，两次0x5A独立重复点击保留。

官方BKTR更新文本有修订，最终目标取更新叠加；紧密打包XCI被旧工具报告corrupt需按实际HFS0表切，但不据此忽略NCA/CNMT/IVFC验证。原报告含已过时密钥示例，**本页与公开版不复制该内容**；只保存source hash及格式结论。

字库是FONTMARU的60×60 cells，具体codec和字体版本看[批准字体/软行案例](../../unclassified/cases/sweet-clown-ns-font-and-wrap-20261204.md)。报告中的原生3行/24unit等只是相应消费者测量，不从SCR3一般化。新标点率更高却新增大量短孤行的候选被拒，完整case记录真实限制：最终仍一段超3行、两条显式行宽超24，不称零overflow。

## 死神と少女

构建检查点给出461脚本/225567指令、SCRDATA和FONTDATA成对资源以及A32 native Unicode→SJIS路径，205词典显示字段与谜题/解锁key分离；原提取漏掉最后物語，被完整display table边界核验补回。

这足够路由到GSS成对资源和encoding/辞典检查，但本页**不虚构SCR3opcode schema**：该作exact version/op types仍读原source/reader，不按同厂推断结构。后续[font/wrap case](../../unclassified/cases/shinigami-girl-ns-wrap-20261204.md)证明ordinary/fullscreen/central不同宽度、required script/choice/ruby coverage，不等于任意自定义输入保证。

## 使用边界

在相应新游戏上先确认header/schema，full parse和native consumer一致后再选writer。宏/控制/硬page保留；旧阅读成品删掉颜色、展开默认名或排除system/debug的规则不能充当全补丁输入。

## 原始依据

SWEET CLOWN完整原始解析报告

[死神原生词典与字体构建检查点（已被后续反馈限界）](INPUT_PATH

[死神v1.0.4软行最终验收](INPUT_PATH
