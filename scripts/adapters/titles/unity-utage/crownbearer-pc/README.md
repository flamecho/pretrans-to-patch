# 冠を持つ神の手 Unity版（PC）

保留本作逐表确认的显示列清单，包括称呼、姓名、帮助、结局条件、选项记录、地点和系统信息等。
不把表格第一列的资源键当作译文，也不把动态默认名直接展开固定回写。

```text
python display_fields.py chapter-object.json --output setting-display-fields.json
```

Python 3.11+ 标准库即可。输入是从本作 Utage `AdvChapterData` 导出的完整 JSON 类型树，根含 `settingList`；
可使用另行安装的 UnityPy 读取已有 typetree，或根据当前 Unity/托管程序集版本生成正确树。
UnityPy 获取方式见技能 [外部依赖](../../../../../references/dependencies.md)。
原项目的 Unity 6000.5.1f1 布局不能直接套给其他构建，字符串/布尔对齐错误必须先解决。

输出保留完整 `source_grid`、`grid_ordinal`、行号与行序号、列、资源键和原文，不写回资源。
同后缀和重复同名表仍可按原始表序区分，不能只用后缀表名或资源键匹配回写。
未收录的表与特殊标记分别报告，
不能把这一份清单当作全游戏提取完成：正文、托管字符串、UI组件和默认名显示路径仍须独立核对。
