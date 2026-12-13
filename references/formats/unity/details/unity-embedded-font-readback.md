# Unity内嵌字体：从批准样本到封包身份

活动消费者从bundle的动态Font.m_FontData读字时使用，尤其修已有补丁；与TMP SDF/位图替换分开，流式图见[Switch流程](unity-switch-localization.md)。[Vinculum案例](../cases/vinculum-ns-font-wrap-20261204.md)保留故障及本作参数。

空系统fallback对象在姐妹build变内嵌字体、CFF名称/轮廓、名字压力继承溢出和Eden暂存见[姐妹字体/CFF/安装](unity-sibling-font-revisions-and-eden.md)。audit_outline_font.py用非空轮廓/墨迹/可选批准比较补cmap检查。

## 追真实载体

- ZIP的fonts/*.ttf可能只是参考/恢复附件，匹配预览不证widget加载。沿组件PPtr及运行切换到实际Font对象。
- 副本按bundle成员及序列化文件/pathID盘；不同包同ID/m_Name可重复，只换一份不等全换。正文、log、菜单、弹窗及可选样式独立追，歧义键拒绝。
- 原font引用、字号/style、行距、bounds、overflow、outline/shadow、material及布局覆盖保持。限定字形修订只改已证FontData，重命名family是需理由的额外改动。

## 校准并冻结字体

1. 各原face在实际字号比候选，一个family可需不同字重独立校准，合成填充与游戏外描边分开。
2. 汉字外加基线敏感标点和连续句。逐字墨迹居中会让逗号句号漂，按原版/用户要求判断中日惯例；省略号/破折号正常位置不同，不与逗号一律下移。
3. 移矢量标点先解Unicode到glyph别名，多码位共轮廓时只移一次，正确处理简单/复合；无明确意图则cmap、顺序、advance/bearing不变。重查界、降部、hint及实际字号栅格。
4. 批准后冻结整TTF hash；子集小样还比坐标/度量与最终栅格。全局bounds不同可影响autohint即使局部轮廓同，用有记录一致栅格/hint模式区分，不把差异叫改glyph；渲染方式仍标题证据。
5. 必需字与整cmap分查，固定语料不保证任意自定义名；保完整合法字体可扩大覆盖，但不证原生输入、名宽或该字体以外字符。

批准完整OTF/TTF后构建保持真实字节，改变需再审；规范化hhea/全局bounds也算改变，即使十字轮廓未变。组件导入字号字段与内嵌全局度量分开；静态共同基线和组件不变不证GPU行距。许可保实际下载文件名并断言在最终包，不能因LICENSE/License.txt名称不同忽略缺失。

## 写入及独立回读

- 改每份Font.m_FontData、保存真实bundle、重开实际字节，save_typetree调用或文件名不够。UnityPy保存/压缩取决版本和格式，项目记录。
- 比非Font对象原raw、完整对象身份集及Font其他tree字段，全部预期字体存在且嵌入批准TTF精确字节。
- UInt8[]可返回list而预期bytes，仅确认的二进制字段转bytes并核全身份/hash，其他Font字段严格相等，不把整tree差都归读库习惯；见[后期字体闭合](unity-late-text-and-release-freeze.md)。
- 对最终ZIP重复，不只暂存。声称附件与运行字体相同则外TTF也比。从提取运行字体画最终诊断并标静态栅格，不叫游戏截图。
- 从包内重开字体重算覆盖/advance。数量摘要不是字符清单，验证器空默认可使逐字检查空过；包括读取器舍入和原生外引号，选择内框宽与父按钮分别验。
- ZIP CRC/路径/hash与内嵌检查用途不同，单独均不证控制流、覆盖、消费者选择、纹理解码或运行。

## 只读验证工具

scripts/verify_unity_embedded_fonts.py需选定环境的UnityPy，schema逐声明bundle列每个Font：

```json
{
  "schema_version": 1,
  "bundles": [
    {
      "member": "data/example.bundle",
      "baseline_sha256": "<64 lowercase hexadecimal characters>",
      "fonts": [
        {
          "serialized_file": "example.assets",
          "path_id": 11,
          "name": "Example-M",
          "font_sha256": "<approved embedded TTF SHA-256>"
        }
      ]
    }
  ]
}
```

candidate_sha256可再锁候选bundle，示意hash换真实值。用新报告路径，拒绝覆盖。

```powershell
python <SKILL_DIR>/scripts/verify_unity_embedded_fonts.py --baseline-zip <prior.zip> --candidate-zip <candidate.zip> --manifest <inventory.json> --output <new-report.json>
python <SKILL_DIR>/scripts/test_verify_unity_embedded_fonts.py
```

拒绝缺失/未列字体、身份歧义、无关对象变化、非data Font字段变化和错误批准hash。只查显式列的包，实际消费者全覆盖由适配器证明，工具PASS不证明全游戏；不替字体、不写游戏目录。
