# Spiral Dev v2.2 state 字段速查

`python <skill>/scripts/spiral.py init --root . --name "..." --goal "..."` 会建合法空骨架。全部相对路径以项目根为基准。用 `run-check` 后不要手改 checks/evidence。最终 `validate --final` 检查以下内容。

## 顶层
- `schema_version:"2.0"`、`project{name,goal,version}`、`status:in_progress|delivered|partial|blocked`
- `domain_research{domain,business_goal,stakeholders[],core_workflows[],reference_systems[{name,source,takeaway}],capability_map[{id,area,capability,why,priority:must|should|could,status:implemented|planned|deferred,requirement_ids[],reason}],domain_failure_modes[],unknowns[]}` — **final要求**：领域/目标非空，利益相关者/工作流/失效模式/参考系统/能力地图非空，能力至少覆盖2个area，每个must=implemented，未实现能力写reason，implemented引用的需求存在。
- `charter{users[],outcomes[],non_goals[],constraints[],definition_of_done[],assumptions[{id,statement,rationale,risk_if_wrong,status:assumed|verified}]}`
- `glossary[{term,definition}]`
- `requirements[{id:"REQ-001",title,statement,priority:P0|P1|P2,type:FR|NFR|CONSTRAINT|DATA,source:explicit|inferred|derived|changed,status:active|superseded,verification_ids:["CK-..."],changed_in:"CHG-1",superseded_by?,change_reason?}]` — final活跃需求每个有≥1存在且pass的检查；被至少一个已完成圈的通过验收引用。
- `quality_scenarios[{id,requirement_id?,stimulus,response,measure}]` — final非空。
- `architecture{style,modules[{name,responsibility}],decisions[{id,title,context,options[{name,pros,cons}],decision,consequences,status:proposed|accepted|superseded|rejected}],data_model{entities[{name,key,fields[],invariants[]}],relationships[]}}` — final有模块/至少一条≥2 options的ADR/至少一个实体。
- `state_machines[{entity,states[],transitions[{from,to,trigger,guard}]}]` — final非空、至少一sut with≥2 states/≥1 transition。
- `invariants[{id:"INV-001",statement,scope,severity:high|medium|low,verification_ids:["CK-..."]}]` — final每条有≥1 pass检查。
- `risks[{id,statement,level:high|medium|low,status:open|mitigated|accepted|closed,mitigation,cycles[]}]` — final无open high/medium。
- `changes[{id:"CHG-1",request,impact{requirements[],entities[],interfaces[],invariants[],migrations[]},decision,status:implemented|planned|deferred}]` — 每个cycle引用至少一个change；final全部implemented。
- `cycles[{id:"C1",title,change_ids[],objective,delivered,risks[],options[{name,tradeoff,chosen:bool}],acceptance[{id,criterion,requirement_ids[],check_ids[]}],review{verdict:continue|fix|stop|blocked,notes,residual_risks[]},next_step,commit:"spiral-c1",completed:true}]` — 至少两个options恰一chosen；final全部completed，最后一圈verdict=stop。
- `checks[]` — **只由 `run-check` 写入**：{id,name,kind,covers[],command,status:pass|fail,returncode,ran_at,duration_s,log:".spiral/evidence/CK-001.log",sha256,size}；final所有被引用检查必须pass，日志SHA256一致。
- `verification{status:pass|partial|fail|not_run,summary,limitations[]}`；`handoff{run[],known_limitations[],next_options[]}`。

## 最小填写顺序
1. 先想领域：`domain_research` + `charter` + `glossary`；2. 写 `changes CHG-1`（需求 intake/impact）→ `requirements`、`quality_scenarios`；3. `architecture` ADR/模块/实体；`state_machines`；`invariants`；`risks`；4. 计划 `cycles C1` 的 options/acceptance（先引用准备创建的检查ID）；5. 实现并写测试；用 `run-check --id CK-001 --covers REQ-001,INV-001 --cmd "..."` 真跑（可多次不同检查ID）；6. 用实际结果补 `verification`/`handoff`、更新 risks、`changes.status=implemented`；7. `report`→检查报告→Git提交/打spiral-c1标签；8. `validate --final` 有错就按提示补**真实**缺失，不要只改字面；最后`report`并提交清洁工作区。

## 样例片段（仅示意，不要照抄事实）
```
"domain_research":{"domain":"校园图书馆预约与借阅","business_goal":"让学生实时看到可用座位并公平借阅，馆员可追溯",
 "stakeholders":["学生","馆员","管理员"],"core_workflows":["查空位→预约→签到","借书→归还→候补取书"],
 "reference_systems":[{"name":"成熟图书馆预约惯例","source":"实际查阅的官方帮助/标准URL或本地资料","takeaway":"多用户并发需服务端持久化、状态机与公平队列"}],
 "capability_map":[{"id":"CAP-01","area":"并发一致性","capability":"同座同时间高并发只成功一次","why":"超卖会让制度失信","priority":"must","status":"implemented","requirement_ids":["REQ-001"],"reason":""}]},
"requirements":[{"id":"REQ-001","title":"并发唯一预约","statement":"同座同日期同重叠时段并发预约，恰一个成功其余409","priority":"P0","type":"DATA","source":"derived","status":"active","verification_ids":["CK-001"],"changed_in":"CHG-1"}],
"checks":[{"id":"CK-001","name":"20线程同座竞争","kind":"concurrency_test","covers":["REQ-001","INV-001"],"command":"python -m unittest ...", ...}]
```
提示：不要把所有REQ都P0或所有判断都copy套话；高质量靠精准可验证。工具会抓“缺覆盖/缺证据/有未完成must/无领域地图”等结构问题，但抓不到你的验证是否真有说服力，那由你的专业判断与隐藏验收负责。
