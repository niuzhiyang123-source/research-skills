# 提交说明

- 赛题：`challenge-1bd90d8a`，科研数据图表生成与编辑。
- 公开作品：[科研数据图表生成与编辑 Skill](https://github.com/niuzhiyang123-source/research-skills/tree/main/skills/p2-scientific-data-figure-01)。`GITHUB_URL.txt` 第一行使用相同链接；匿名访问与文件对应关系见 [GitHub 核验说明](GITHUB_VERIFICATION.md)。
- 入口：`SKILL.md`；主要脚本 `scripts/run.py`；样式资源 `templates/`。
- 三个示例均为自造数据，不包含平台固定案例或预先生成的正式答案。
- 依赖：matplotlib、numpy；openpyxl、Pillow、pypdf 按输入类型与校验需要使用。环境缺失时按 SKILL.md 降级，不自动联网安装。
- 包内只有 UTF-8 文本与示例表格；图形的 SVG/PDF/PNG 由实际运行生成，不把二进制文件放入提交包。
