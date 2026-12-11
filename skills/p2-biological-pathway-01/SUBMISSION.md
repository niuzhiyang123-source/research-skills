# Submission: Biological mechanism/pathway figure Skill v2

## 好任务

把实际机制材料转换为可逐条质疑和复核的生物图稿，并在源图编辑后保留可编辑性。重点防止身份混淆、关系正负错误、区室错置、虚构数据映射和导出成功却任务未完成。

## 好作品

基于 58 分提交 #152616 改进。复用已有证据图谱、原子断言与证据审查方法，结合 NetworkX SCC/拓扑布局：逐页/行/JSON Pointer 引文和哈希；作用类型与反馈角色分离；区室/转运身份核验；实体图元与图例一致；真实表格 text/color/size/width 绑定；原 SVG 局部修改和同步导出。实际合同显式填充并校验，case_status 与解析/导出状态分开。

脚本只检查技术和证据存在，Agent 必须逐边审核生物含义、方向、物种、否定与条件，再查看图稿。缺材料或未完成字段保留 partial，不用占位图或假数据制造通过。

## 好效果与限制

两个自造示例用于真实运行、图稿检查和有针对性的反例验证；它们不是正式案例或基础 Agent 对照。验证记录不替代平台科学评测，不自报预计提升分数。原 58 分包另行保留，运行产物不放进文本 Skill 包。

## 使用与公开作品

入口 SKILL.md；依赖、调用及限制见 README.md；图式见 templates/biological_extensions.md；方法复用见 REUSE.md。公开作品链接见 GITHUB_URL.txt，核验说明见 GITHUB_VERIFICATION.md。运行源码及必要示例自包含，提交目录不含二进制图稿。
