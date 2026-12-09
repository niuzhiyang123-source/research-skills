# 提交说明

- 赛题：`challenge-98e5a474`，科研示意图生成与编辑。
- 公开作品：`GITHUB_URL.txt` 第一行指向本目录固定提交版本。
- 入口：`SKILL.md`；运行脚本 `scripts/`；源图式规范 `templates/`。
- 所有示例为自造材料，不包含平台正式案例或预制答案。
- 依赖：matplotlib、numpy；pypdf、Pillow、openpyxl 作为文档读取与导出检查的可选依赖。运行缺依赖按 SKILL.md 记录降级，不自动安装。
- 本包只含 UTF-8 文本；生成图稿不进入提交包，运行时单独保留 SVG/PDF/PNG。
