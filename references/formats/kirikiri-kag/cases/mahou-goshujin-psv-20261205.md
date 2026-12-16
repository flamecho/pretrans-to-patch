# 新装版魔法使いとご主人様PSV：QPI/QPK、GOF与真实窗口容量

PCSG00580的静态补丁记录为2026-12-05，最终ZIP哈希052dd21191b7d306a7647eb019438820039975b50624bd8490b2fd0e2fb93535。交付是7文件manual hardware rePatch overlay；交付JSON明确`runtime_tested:false`、`bootability_verified:false`、`user_runtime_acceptance:false`，保留该状态，不从用户其他项目“已验收”推断本作。

## 已证范围与资源

KS.QPI/QPK有效169脚本、排除4开发脚本；53501正文/311文字选项共53812。147纯图片选择不转写。CSV.QPI/QPK中165条日本战国词典是与另一作相同的遗留表，已读KS无引用，不按“有日文”直接翻译。完整补丁另处理256 UI cells、14113名札出现、18字体variant，required3575；签名OS奖杯保留，附中文reference，不假称改写签名。

动态姓/名仍PRINT宏，default艾莉西亚/希尔德加德。原生输入每field最多7字，测默认与7全角压力名；已有save姓名不强行覆写。

## 正文真实消费者（只属该build）

普通box654×125、origin213/406、28px字、tracking0。allocated4行并非可显示4行：普通3行高106，4行145超125；一行42px强调使3行120，两行42px使3行134超框。height按每行最大actual nominal line-height加11间距，不按正文统一28计算。

原生溢出把该row字节清空、x/y置-1、flag置1后继续消耗输入，**不保留下一页**。因此“parser都回读了”不证明文本显示完整。正文标签F size>=150选择42px字体，>=200选择请求62、line-height63，closing恢复28；不得按文件名推定font56用途。

启用indent的window0/1/3/4若首可见字为开括号/引号，续行自动补U+3000，大小继承第一个segment；译文不手工再加，测量需计入28或42。hang allowance58但只对native确切54字表开放，中文分号/冒号/省略号/破折号不在表，不能Unicode一类都hang。

## 软行与选项

KS正文内部LF为软行，CR/TAB被scanner忽略，首段padding和尾CR/LF/TAB被trim。正式BODY分派处理F/PRINT，没有BR路径，不能输出KAG习惯`[br]`。每原MESSAGE保留一page/click，不新增MESSAGE凑行。

文本choice独立960px居中、28px加1px tracking，无auto-wrap；按全部四face最坏advance保持单行。不把654×125对白换行策略套到choice。bar art内边界未证明，不能虚造一个safe inset。

## 字体与container

批准A思源黑体Medium500、B思源宋体Bold700、C资源圆体Medium500（28px nominal实际raster29），D文楷Medium500、SYS思源黑体24；普通baseline23/system20仅批准参数。GOF loader count保持u32且本次路径无8192/13bit clamp，但不等于所有GPU/cache alloc无上限。

QPI/QPK和AKB按原native consumer重建、独立回读。原生EBOOT字符串以owned capacities/完整references校验，clear/FSELF部署契约独立验证。控制字段、label/branch、voice/resource key及非显示表不改。

## 保留资料

[真实窗口/标签/输入/挂标点详细证据](INPUT_PATH

[正式交付状态与范围](INPUT_PATH

[标题QPK/AKB/字体/资源核验源码（9份）](INPUT_PATH

这些源码已纳入全局专用工具归档检索，运行前仍需审查本作路径、imports和依赖；它们不是PSP FNT或任意KS游戏的通用writer。
