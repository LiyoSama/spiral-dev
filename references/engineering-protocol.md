# 工程协议：从变更到可验证交付

## 需求与变更
- `REQ-...` 是可测试承诺，不是愿望或实现细节。“用户能…；当…时系统…；性能…；非法时…并保持…”。每条含 title, statement, priority(P0必做/P1应做/P2可延后), type(FR功能/NFR质量/CONSTRAINT外部约束/DATA数据完整性), source(explicit/inferred/derived/changed), status(active/superseded), verification_ids, changed_in。
- 每轮新消息先在 `changes[]` 建 `CHG-n`：request原文/忠实摘要，impact requirements/entities/interfaces/invariants/migrations，decision/status。影响可写“经检查无其他影响”，但不能不查。新增、改变、作废、延期都要有记录；旧要求可被 superseded，必须写 `superseded_by` 或 `change_reason`；不要把旧断言删掉来制造绿色回归。
- 新增需求要判断是 explicit（用户说了）还是 inferred（领域完整必须有）或 derived（由别的约束推出）。推断和用户确认分开；不懂就问自己哪里能靠调研/实验弄明白，别把整张追问表甩给用户。若与旧需求/现实矛盾，明确取舍与用户影响。
- 优先级要有理由：P0/P1/P2 是风险/价值判断，不是随意；final 时所有 active REQ 都要 pass evidence；如果 P2 不做，标 planned/deferred 或在假设里说明，不要留 active 没验证。

## 质量属性场景
`quality_scenarios[]` 写 `id, requirement_id(可省), stimulus, response, measure`。触发条件具体：并发多少、资源只剩多少、在哪一步崩溃、哪种坏输入/旧数据规模；measure 要可检（状态码/记录数/库存/耗时/重启后存在）。它把“可靠”“安全”“高性能”等空词变成验收锚点。

## 状态机与不变量
- 对每个有生命周期的实体写 `states, transitions[{from,to,trigger,guard}]`。合法转移必须原子更新状态/时间/关联记录；非法转移返回4xx且无副作用。注意时间边界“含/不含”、生效日、幂等重试。
- 不变量写成可证伪断言：数量守恒/非负且不超总；唯一占用；一致关系；同一请求仅一次效果；失败回滚；旧数据升级不重算。每个 INV 至少有 verification_ids；high 级最好既被数据库/事务/运行时守卫实现，又被独立黑盒/性质/并发测试。只测试正常顺序不能证明不变量。
- 对并发：先决定线性化点（唯一约束/事务/锁/原子UPDATE/串行队列），再写真实并发测试（barrier同时发出、统计恰好1成功、其余4xx、最终DB/API状态无重复不超卖）。不要让多个写者各自先读再改造成丢失更新。
- 对持久化/变更：每轮新代码应与旧 data-dir 兼容；schema migration幂等、支持重跑、不破坏旧行。导出→新环境导入→功能可用；失败 import 不改现网。

## ADR 与风险
ADR context 写真实约束/权衡，options≥2 各有 pros/cons，decision可检验，consequences包括代价/后续约束；重大变更后 supersede 旧ADR而非篡改历史。风险 level high/medium 不能 open 结束；mitigated/closed应给检查ID或事实依据；accepted写清楚为什么接受及用户影响。循环 options≥2恰选1条；每轮选择1–2高价值风险，不把全量重写叫重构。

## 完成定义（最终闸门）
1. charter 清晰，assumptions/unknowns 诚实；domain_research能力地图有must→REQ→真实验证链，未做must有诚实理由/不称完工。
2. glossary/quality_scenarios/architecture(modules,最低2个真实方案ADR,数据模型/键/关系)/state_machines/invariants非空且与改动相关。
3. changes都有影响分析与实现状态；所有活跃REQ有至少一条通过检查，并被至少一个已完成圈的验收引用；所有INV有通过检查；验收/检查ID可解析。
4. 每项 `checks[]` 来自 `run-check`：退出码0、证据日志存在且sha256匹配；不能有fail/not_run；`verification.status=pass`，limitations列明实际未验边界；handoff.run真实可启动，known_limitations诚实。
5. 每圈completed，最后review verdict=stop，高风险无open；Git提交/标签/报告/工作区干净。若未全满足，诚实写partial/blocked与缺口，不要改status骗过工具。
