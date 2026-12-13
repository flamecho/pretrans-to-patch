# PC GDI字体与仅去注音修订

适用于已证Windows GDI轮廓字体、旧码页或已有成品去注音，不替其它游戏选择字族/码页/hook/方言。

## 实际字体与几何

- 字体创建、face选择、栅格和测宽分别追。GDI正lfHeight请求格高；lfWidth、平均字宽和垂直指标会改比例，所以只替family也可能中文变小。先看选中的native face及实际glyph再调size/metrics。
- 原生请求weight和源视觉weight分开。已适合Medium/SemiBold又被bold请求合成加粗会过重。进程私有字体、唯一family/PostScript名、一致style与GetTextFaceW/字形选择核对用于排fallback/合成。指标改动依据测量和许可，数值不作通用归一化。
- Unicode cmap不证明CreateFontA/TextOutA选相应字，实际face和ANSI/Unicode转换一起验。私有alias表冻结跨全部face、CP932及显示hook的可逆映射，alias/原码同glyph；文件、voice、save key等不进入显示转换。
- 复现原采样和最终裁格，含已证多pass/缩采样。批准实际候选十字后，最终font在每活跃size绑同轮廓/度量/栅格摘要；标点/降部另测，共同基线，不逐字墨迹居中。
- 超格先诊消费者/metrics/裁切。限定标点或字母变换只本作，保持advance和其它字；有哈希/许可的本机字体cache可作来源，网络失败不冒称新下载/上游重验。

sprite画布含透明边，实际可见内框和draw参数决定可用宽度。自洽但估宽过大也能通过所有wrap计算；ADV/全屏/chart/输入各量并计追加全屏行。

需native helper时锁源EXE，保原导入位置和声明外字节；新入口代码在支持基址隔离测试，停在原游戏代码前。x86 CALL后API入口栈首是返回地址，别当第1参数。后续纯文字修订font/EXE/helper字节相同可复用既验依据，只查新范围，不重跑旧builder改回旧文。

## 只去注音

1. 从确切已交ZIP和当前安装摘要开始，不用旧译库匹配表。由读者确证注音与基字关系：有的包住两者，有的只给前文附读音控制。
2. 仅删已识别注音范围，基字、软行、话者、其它控制和记录/页身份保持。请求只去读音不顺带重排短句或减行距。
3. 活跃EOF追加池须证明界、对齐、完整引用及无尾数据才紧凑重建；前缀、表数、命令区保持，重算串地址。旧非活跃池不是当前显示，不全二进制正则扫删。
4. 独立解析候选，各消息raw等于基线只去批准字节范围，控制/分支/voice/page、非文本池及其它载荷hash相同。逆向/旧版备份放活跃游戏树外。
5. 新版本更新说明/manifest/checksum。用户授权更新本机副本时先核当前文件、备份改项，再对确切ZIP核安装字节。存档、原游戏和旧成品保留；目录名旧版时给清晰当前版本说明。

scripts/audit_annotation_removal.py是标准库只读二级核对，输入读者导出JSONL id/text及确切注音regex、期望数量；拒记录漂移/重复ID、跨行/空匹配、残留注音及范围外正文变化。它不解析游戏、不证二进制/渲染，合成正反例见test_annotation_removal.py。

[蒼天PC案例](formats/system-nnn/cases/souten-pc-20261206.md)保源身份、字体、native度量、选择器和无ruby修订，数值/字体/地址不作其它游戏默认。
