# Evidence before release · 发布前证据

Before delegating, merging a feature or promoting a result, read [SPEC.md](SPEC.md).
Keep the task on one branch with named inputs, excluded paths, a test command and a falsifiable acceptance criterion. Review the resulting diff locally. Never publish private fixtures, keys or personal evaluations.

派发、合并大功能和推广前先读 [SPEC.md](SPEC.md)。每项任务限定分支、输入、禁区、测试命令及可证伪的验收标准。合并前本地复核。禁止发布私有样本、密钥和个人评价。

1. **Prior work / 查重** — Link the nearest primary source, date the comparison, state overlap and the specific difference. Stop or redirect duplicate work. 链接最接近的原始资料，注明日期、重合点和具体差异。重复方案改道。
2. **Measurement / 量化** — Use the same input and units for both methods. Include failures, counterexamples, uncertainty where relevant and SHA-256 of inputs. 统一样本和单位，报告失败、反例、适用的不确定性与输入摘要。
3. **Replay / 复算** — A clean checkout must reproduce the scoped advantage in 180 seconds with `python reproduce.py`. Explain any prerequisites. 陌生人须能在干净副本用一条命令于三分钟内复算，明确前置条件。

Change SPEC.md first for interface, format or measurement changes. Commit it alongside code, tests and the measured comparison. CI checks the tree against the base commit. Keep maintenance separate from feature work. Record inconclusive experiments without advertising them.

先改规格，再将代码、回归测试和实测记录同批提交。CI 对照基线检查变更。维护与新功能分开，阴性实验照实保留。

Before each public announcement run `python reproduce.py --promote` on the exact clean revision or run the Evidence workflow manually. Quote only the measured scope, source revision and limitations. A failed or stale check blocks promotion. A reviewer must verify source relevance and fairness. CI cannot judge novelty or control posts on external sites.

每次对外推广须在对应干净提交执行推广检查或手动触发 Evidence 工作流。只能引用通过的场景、版本及局限，未通过或过期就暂停宣传。来源相关性和对照公平性由人工复核，CI 无法判断全球首创或控制站外发帖。

### CI policy · 自动检查范围

For each implementation commit include SPEC.md, proof_case.py, evidence/claim.json and a regression test. The comparison uses integer counts or bytes where lower is better. SHA-256 uses LF-normalized text. A 30-day source review window applies to promotion. Update the source review date only after rechecking the sources.

每个功能实现提交同时更新规格、复算程序、证据记录和测试。比较指标为越小越好的整数次数或字节数。文本以 LF 规范化后计算 SHA-256。推广前原始来源复核须在 30 天内，实际核查后再更新日期。

Use `fix:`, `style:` or `refactor:` solely for maintenance of existing files with regression tests and no changes to interfaces, data formats or metrics. Such changes may replay the existing claim. Keep new features and findings in their own commits. Documentation-only changes still replay the existing comparison.

仅修复、样式或重构已有文件且不改接口、格式与指标时，可按上述前缀提交并附测试，沿用原对照。新功能和新发现独立提交。文档改动也要复算。
