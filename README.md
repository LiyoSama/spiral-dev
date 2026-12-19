# Spiral Dev

> 让编码智能体把“写代码”变成可持续的软件工程：先弄清领域和需求，再逐圈设计、实现、验证并交付可维护的软件。

Spiral Dev 是一个面向编码智能体的工程技能包（Skill）。它把风险驱动的螺旋开发过程转成可执行的协议和本地工具，适用于网页、API 服务、CLI、本地工具，以及需要多轮增量、持久化、多用户、并发、旧数据升级的项目。

当前版本：**v2.2.1**

## 它解决什么问题

编码智能体常从最显眼的页面或函数直接开始写。真正决定软件能否长期使用的部分——不全的需求、领域规则、数据边界、并发、安全、迁移、可维护性、验证证据——容易在快速生成中丢失。

Spiral Dev 的做法不是“多加提示词”，而是让智能体每一圈都交出可追踪、可复跑的工程结果：

1. **先研究领域**：识别用户、角色、核心工作流、外部依赖、安全与失败模式，形成超出字面请求的工业能力地图。
2. **管理需求与变化**：每条承诺有稳定编号、优先级、来源和验证；新需求先分析对旧需求、实体、接口、不变量和迁移的影响。
3. **先建模再实现**：把关键实体、状态机、不变量写清楚，用自然语言之外的约束和测试保证它们。
4. **风险驱动架构**：对重要设计写出备选方案、代价、结论与后果（ADR）；优先解决并发、一致性、恢复、迁移等高风险问题。
5. **小步实现**：先打通可运行的端到端纵切，再逐圈扩大；旧功能必须持续通过回归。
6. **真实执行证据**：`run-check` 实际运行测试，保存日志、退出码、耗时、日志哈希和源码指纹；`validate --final` 复核覆盖、证据过期和最终闸门。
7. **对抗式复核**：主动尝试空输入、越权、重复提交、并发竞争、崩溃重启、旧库升级、导出导入，诚实记录未验证边界。
8. **交付与交接**：生成普通人可读的报告，保留 Git 圈次、风险、限制与运行方式。

## 文件结构

```text
SKILL.md                         技能入口：第0步领域研究 + 八步工程闭环 + 红线
references/
  domain-discovery.md            模糊委托的领域发现、自主学习、能力地图
  engineering-protocol.md        需求、变更影响、ADR、状态机、不变量、完成闸门
  architecture-and-quality.md    持久化、HTTP、并发、安全、迁移、性能与实践清单
  verification-playbook.md       契约、边界、性质、并发、重启、迁移、幂等测试
  state-schema.md                .spiral/state.json 字段与最小填写顺序
scripts/
  spiral.py                      init / run-check / validate / report / trace
  launch_smoke.py                按用户入口在默认环境启动并做 HTTP 健康检查
```

## 安装

把本目录复制到编码智能体的项目技能目录。对 DeepSeek Harness 项目，通常放在：

```text
<你的项目>/.dsh/skills/spiral-dev/
```

或对应的用户技能目录。新会话通常会自动发现 `SKILL.md`；也可以在任务开始时显式要求智能体先读它。

需要 Python **3.7+**，仅标准库，无第三方依赖。

## 快速开始

在项目根目录运行（把 `<skill>` 换成技能目录的路径）：

```powershell
# 创建 .spiral/state.json
python <skill>/scripts/spiral.py init --root . --name "我的项目" --goal "要交付什么"

# 写领域研究、需求、架构、不变量、变更与每圈计划（见 references/）
python <skill>/scripts/spiral.py run-check --root . --id CK-001 --name "核心契约检查" --kind contract_test --covers REQ-001,INV-001 --cmd "python -m unittest"

python <skill>/scripts/spiral.py report --root .
python <skill>/scripts/spiral.py validate --root . --final
python <skill>/scripts/spiral.py trace --root .
```

`run-check` 会自动在 `.spiral/evidence/<id>.log` 保存实际执行的输出，并把退出码、时间、耗时、日志 SHA256 和源码指纹写回状态。`validate --final` 会重算并检查证据是否过期、需求/不变量与检查是否双向覆盖。`report` 从同一事实源生成 `SPIRAL_REPORT.html` 与 `.spiral/STATUS.md`。

### 检查用户真实入口

```powershell
python <skill>/scripts/launch_smoke.py --root . --cmd "start.bat" --url http://127.0.0.1:8765/api/health --url http://127.0.0.1:8765/ --wait 20
```

它按用户会执行的启动器/README 命令、在默认环境里真正启动候选程序，等待页面返回 HTTP 200 后清理进程树；可以抓到启动报错、Windows 批处理换行/编码问题、错误端口与“测试全过但用户打不开”的问题。

## 什么时候用

- 从零构建或长期演化一个可运行软件；
- 需求模糊、会连续变化，且涉及持久化/多用户/并发/复杂业务规则/旧数据升级；
- 担心智能体只做局部原型、漏需求、越改越乱或交付无法复现。

纯概念问答、单行代码解释、只读审查等微任务，不需要整套流程。

## 设计来源

Spiral Dev 独立实现，参考并讨论了软件工程的螺旋模型、软件演化与模块化思想，也参考了公开的 Agent Skills 工程实践和相关开源螺旋技能项目（`janek-moon/murex`、`scipioni/spirale`、`anj-s/spiral`）。本项目不主张概念首创；实现与文档由作者维护。

## 边界

- 这是辅助工程判断的技能，不是正确性保证，也不替代使用者对真实系统、风险与合规的判断。
- `validate --final` 核对的是结构、追踪、日志与证据完整性；它**不能**证明测试设计足够好，也不能代替真正的用户验收。
- 日志、证据与状态不得手工伪造。无法在真实环境验证的部分（真实浏览器、真实第三方 API、生产负载等）应在 `verification.limitations` 中明确写出。

当前版本 v2.2.1；欢迎通过 Issues 提供失败案例、兼容性问题与改进建议。
