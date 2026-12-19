#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spiral Dev v2: engineering ledger, executable evidence gate, trace audit and human report.
Python 3.7+, standard library only. Commands: init / run-check / validate / trace / report.
"""
from __future__ import print_function
import argparse, datetime, hashlib, html, json, os, re, subprocess, sys, time
from pathlib import Path

SCHEMA = "2.0"
STATUSES = ("in_progress", "delivered", "partial", "blocked")
PRIORITIES = ("P0", "P1", "P2")
REQ_TYPES = ("FR", "NFR", "CONSTRAINT", "DATA")
REQ_STATUS = ("active", "superseded")
RISK_LEVELS = ("high", "medium", "low")
RISK_STATUS = ("open", "mitigated", "accepted", "closed")
VERDICTS = ("continue", "fix", "stop", "blocked")
CHANGE_STATUS = ("implemented", "planned", "deferred")
VERIFY_STATUS = ("pass", "partial", "fail", "not_run")
CHECK_KINDS = ("automated_test", "contract_test", "property_test", "stateful_test", "concurrency_test", "migration_test", "restart_test", "manual_smoke", "static_check", "review")
STATUS_ZH = {"in_progress": "进行中", "delivered": "已交付", "partial": "部分完成", "blocked": "受阻"}
PRI_ZH = {"P0": "必须", "P1": "重要", "P2": "可选"}
TYPE_ZH = {"FR": "功能", "NFR": "质量属性", "CONSTRAINT": "约束", "DATA": "数据"}
RISK_ZH = {"open": "未关闭", "mitigated": "已缓解", "accepted": "已知并接受", "closed": "已关闭"}
LEVEL_ZH = {"high": "高", "medium": "中", "low": "低"}
VERIFY_ZH = {"pass": "通过", "partial": "部分", "fail": "失败", "not_run": "未运行"}
KIND_ZH = {"automated_test": "自动化测试", "contract_test": "契约测试", "property_test": "性质测试", "stateful_test": "状态机/随机序列测试", "concurrency_test": "并发竞争测试", "migration_test": "迁移/升级测试", "restart_test": "重启持久化测试", "manual_smoke": "人工冒烟", "static_check": "静态检查", "review": "审查"}


def _dict(v): return v if isinstance(v, dict) else {}
def _list(v): return v if isinstance(v, list) else []
def _text(v): return isinstance(v, str) and bool(v.strip())
def _texts(v): return [x.strip() for x in _list(v) if _text(x)]


def new_state(name, goal):
    return {
        "schema_version": SCHEMA,
        "project": {"name": name, "goal": goal, "version": "0.1.0"},
        "status": "in_progress",
        "domain_research": {"domain": "", "business_goal": "", "stakeholders": [], "core_workflows": [], "reference_systems": [], "capability_map": [], "domain_failure_modes": [], "unknowns": []},
        "charter": {"users": [], "outcomes": [], "non_goals": [], "assumptions": [], "constraints": [], "definition_of_done": []},
        "glossary": [],
        "requirements": [],
        "quality_scenarios": [],
        "architecture": {"style": "", "modules": [], "decisions": [], "data_model": {"entities": [], "relationships": []}},
        "state_machines": [],
        "invariants": [],
        "risks": [],
        "changes": [],
        "cycles": [],
        "checks": [],
        "verification": {"status": "not_run", "summary": "", "limitations": []},
        "handoff": {"run": [], "known_limitations": [], "next_options": []},
    }


def state_path(root):
    return Path(root).resolve() / ".spiral" / "state.json"


def load_state(root):
    p = state_path(root)
    if not p.is_file():
        raise FileNotFoundError("state not found: %s (run init first)" % p)
    with p.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def save_state(root, state):
    p = state_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False, indent=2); f.write("\n")
    os.replace(str(tmp), str(p))


def sha256_file(p):
    h = hashlib.sha256()
    with open(str(p), "rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()

def worktree_digest(root):
    """Fingerprint executable product/config/test/docs files; excludes state/evidence/runtime data."""
    root = Path(root).resolve()
    skip_parts = {".git", ".spiral", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache", ".ruff_cache", "data", "qa", ".artifacts", ".browser-probe-temp"}
    exts = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".css", ".json", ".md", ".txt", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".sql", ".sh", ".ps1"}
    h = hashlib.sha256(); count = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file(): continue
        rel = p.relative_to(root)
        if any(part in skip_parts for part in rel.parts): continue
        if p.name == "SPIRAL_REPORT.html": continue
        if p.suffix.lower() not in exts: continue
        # temp/evidence-like names and generated DB/backup artifacts are not source
        if any(x in p.name.lower() for x in (".log", ".tmp", ".bak", ".db", ".sqlite")): continue
        h.update(str(rel).replace("\\", "/").encode("utf-8")); h.update(b"\0"); h.update(p.read_bytes()); h.update(b"\0"); count += 1
    return h.hexdigest(), count


def _check_req_list(errors, prefix, value, allow_empty=True):
    if not isinstance(value, list): errors.append(prefix + " 必须是数组"); return
    for i, x in enumerate(value):
        if not _text(x): errors.append("%s[%d] 必须是非空字符串" % (prefix, i))
    if not allow_empty and not value: errors.append(prefix + " 不能为空")


def validate_state(state, final=False, root=None):
    errors, warnings = [], []
    if not isinstance(state, dict): return ["state 根必须是 JSON 对象"], warnings
    if state.get("schema_version") != SCHEMA: errors.append("schema_version 必须为 %r（这是 v2 的工程台账，不复用 v1 状态）" % SCHEMA)
    project = _dict(state.get("project"))
    if not _text(project.get("name")): errors.append("project.name 必填")
    if not _text(project.get("goal")): errors.append("project.goal 必填")
    status = state.get("status")
    if status not in STATUSES: errors.append("status 必须为 " + "/".join(STATUSES))
    charter = _dict(state.get("charter"))
    # ---- domain reconnaissance / capability map: prevent jumping straight to the user's first-mentioned screen ----
    dr = _dict(state.get("domain_research"))
    if not isinstance(state.get("domain_research"), dict): errors.append("domain_research 必须是对象：先做领域扫描/能力地图，不要一上来只堆前端")
    for k in ("domain", "business_goal"):
        if not _text(dr.get(k)): errors.append("domain_research.%s 必填（先说明领域与真实业务目标，而非照抄用户提的第一个词）" % k)
    for k in ("stakeholders", "core_workflows", "domain_failure_modes"):
        _check_req_list(errors, "domain_research." + k, dr.get(k), allow_empty=not final)
    refs = _list(dr.get("reference_systems"))
    if not isinstance(dr.get("reference_systems"), list): errors.append("domain_research.reference_systems 必须是数组")
    for i, x in enumerate(refs):
        if not isinstance(x, dict) or not all(_text(x.get(k)) for k in ("name", "source", "takeaway")): errors.append("domain_research.reference_systems[%d] 需 name/source/takeaway（来源尽量含可访问URL，或诚实写本地资料/专业经验）" % i)
    if final and not refs: errors.append("final: domain_research.reference_systems 为空——至少记录你据以识别工业级能力/风险的外部参考、标准或同等系统；不得伪编来源")
    if not isinstance(dr.get("unknowns"), list): errors.append("domain_research.unknowns 必须是数组")
    caps = _list(dr.get("capability_map"))
    if final and not caps: errors.append("final: domain_research.capability_map 为空——必须先形成超出用户字面要求的专业能力地图")
    cap_ids = set(); cap_areas = set()
    for i, cap in enumerate(caps):
        pre = "domain_research.capability_map[%d]" % i
        if not isinstance(cap, dict): errors.append(pre + " 必须是对象"); continue
        cid = cap.get("id")
        if not _text(cid): errors.append(pre + ".id 必填（如 CAP-01）"); continue
        if cid in cap_ids: errors.append("重复 capability id: " + cid)
        cap_ids.add(cid)
        for k in ("area", "capability", "why"):
            if not _text(cap.get(k)): errors.append("%s(%s).%s 必填" % (pre, cid, k))
        cap_areas.add(cap.get("area"))
        if cap.get("priority") not in ("must", "should", "could"): errors.append("%s(%s).priority 必须 must/should/could" % (pre, cid))
        if cap.get("status") not in ("implemented", "planned", "deferred"): errors.append("%s(%s).status 必须 implemented/planned/deferred" % (pre, cid))
        if not isinstance(cap.get("requirement_ids"), list): errors.append("%s(%s).requirement_ids 必须是需求 id 数组（已实现的 must 必须有）" % (pre, cid))
        if final and cap.get("status") != "implemented" and not _text(cap.get("reason")):
            errors.append("final: 能力 %s 未实现/延后但没写 reason（为什么可以不做）" % cid)
        if final and cap.get("priority") == "must" and cap.get("status") != "implemented":
            errors.append("final: 工业必备能力 %s(%s) 未实现——先补真实能力/验证，或诚实降级为未完成并说明，不要冒充工业级" % (cid, cap.get("capability", "")))
    if final and len(cap_areas) < 2: errors.append("final: capability_map 至少覆盖2个不同能力领域（如功能、数据、安全、恢复、运维、体验），不要只抄一句前端需求")
    # capability implemented must link to active/existing requirements that are actually verified at final
    for cap in caps:
        if isinstance(cap, dict) and cap.get("status") == "implemented":
            crids = _texts(cap.get("requirement_ids"))
            if final and not crids: errors.append("final: 能力 %s 标 implemented 却没有关联需求（不能用一句宣称代替可验证需求）" % cap.get("id"))
            for rid in crids:
                if rid not in {r.get("id") for r in _list(state.get("requirements")) if isinstance(r, dict)}: errors.append("capability %s 引用了未知需求 %r" % (cap.get("id"), rid))
    for key in ("users", "outcomes", "non_goals", "assumptions", "constraints", "definition_of_done"):
        if key not in charter: errors.append("charter.%s 缺少" % key)
    for key in ("users", "outcomes", "non_goals", "constraints", "definition_of_done"):
        _check_req_list(errors, "charter." + key, charter.get(key), allow_empty=not final)
    for i, a in enumerate(_list(charter.get("assumptions"))):
        pre = "charter.assumptions[%d]" % i
        if not isinstance(a, dict): errors.append(pre + " 必须是对象"); continue
        for k in ("id", "statement", "rationale", "risk_if_wrong"):
            if not _text(a.get(k)): errors.append(pre + "." + k + " 必填")
        if a.get("status") not in ("assumed", "verified"): errors.append(pre + ".status 必须 assumed/verified")
    if final and not _list(charter.get("assumptions")): errors.append("final: 至少记录1条显式假设（若没有实质假设，也写一条说明为何影响可忽略）")

    # ---- checks first (other objects refer to them) ----
    checks = _list(state.get("checks")); check_by_id = {}
    for i, c in enumerate(checks):
        pre = "checks[%d]" % i
        if not isinstance(c, dict): errors.append(pre + " 必须是对象"); continue
        cid = c.get("id")
        if not _text(cid): errors.append(pre + ".id 必填"); continue
        if cid in check_by_id: errors.append("重复 check id: " + cid)
        check_by_id[cid] = c
        for k in ("name", "kind", "command", "status", "ran_at", "log", "sha256"):
            if not _text(c.get(k)): errors.append("%s(%s).%s 必填（请用 `spiral.py run-check` 生成，不要手填）" % (pre, cid, k))
        if c.get("status") not in ("pass", "fail", "not_run"): errors.append("%s(%s).status 非法" % (pre, cid))
        if not isinstance(c.get("returncode"), int): errors.append("%s(%s).returncode 必须由 run-check 写入整数" % (pre, cid))
        if c.get("status") == "pass" and c.get("returncode") != 0: errors.append("%s(%s) status=pass 但 returncode!=0" % (pre, cid))
        cov = c.get("covers")
        if not isinstance(cov, list) or not _texts(cov): errors.append("%s(%s).covers 至少列1个 REQ/INV id" % (pre, cid))
        if c.get("status") == "pass":
            if c.get("returncode") != 0: errors.append("%s(%s) pass 但退出码非0" % (pre, cid))
            loglog = str(c.get("log", ""))
            lp = (Path(root) / loglog) if root and loglog else None
            if final or root:
                if not loglog or lp is None or not lp.is_file():
                    errors.append("%s(%s): 证据日志不存在 %r；必须是 run-check 实际写出的文件" % (pre, cid, loglog))
                elif sha256_file(lp) != c.get("sha256"):
                    errors.append("%s(%s): 证据日志哈希不匹配，内容在运行后被改动" % (pre, cid))
            if not _text(c.get("ran_at")): errors.append("%s(%s).ran_at 缺失" % (pre, cid))
            if final and not _text(c.get("worktree_sha256")):
                errors.append("%s(%s): 缺少 worktree_sha256——请只用新版 run-check 真实执行，不能手填/沿用v1证据" % (pre, cid))
            if final and root is not None and _text(c.get("worktree_sha256")):
                cur_fp, _n = worktree_digest(root)
                if c.get("worktree_sha256") != cur_fp:
                    errors.append("%s(%s): 证据已过期——运行后产品或测试文件已改动，必须重跑该检查并更新证据" % (pre, cid))
        if _text(cid) and final and c.get("status") != "pass": errors.append("final: 检查 %s 未通过或未运行（status=%s）" % (cid, c.get("status")))
    if final and not checks: errors.append("final: checks 为空——没有任何真实执行证据")

    # ---- requirements ----
    reqs = _list(state.get("requirements")); active_ids = set(); all_req_ids = set()
    for i, r in enumerate(reqs):
        pre = "requirements[%d]" % i
        if not isinstance(r, dict): errors.append(pre + " 必须是对象"); continue
        rid = r.get("id")
        if not _text(rid): errors.append(pre + ".id 必填"); continue
        if rid in all_req_ids: errors.append("重复 requirement id: " + rid)
        all_req_ids.add(rid)
        for k in ("statement", "title"): 
            if not _text(r.get(k)): errors.append("%s(%s).%s 必填" % (pre, rid, k))
        if r.get("priority") not in PRIORITIES: errors.append("%s(%s).priority 必须 P0/P1/P2" % (pre, rid))
        if r.get("type") not in REQ_TYPES: errors.append("%s(%s).type 必须 FR/NFR/CONSTRAINT/DATA" % (pre, rid))
        if r.get("status") not in REQ_STATUS: errors.append("%s(%s).status 必须 active/superseded" % (pre, rid))
        if r.get("status") == "active": active_ids.add(rid)
        ver = r.get("verification_ids")
        if not isinstance(ver, list): errors.append("%s(%s).verification_ids 必须是 check id 数组" % (pre, rid)); ver = []
        if final and r.get("status") == "active":
            if not ver: errors.append("final: 活跃需求 %s(%s) 没有 verification_ids（必须映射到至少一条真实验收）" % (rid, r.get("title", "")))
            for cid in ver:
                if cid not in check_by_id: errors.append("需求 %s 引用了不存在的检查 %r" % (rid, cid))
                elif check_by_id[cid].get("status") != "pass": errors.append("需求 %s 的检查 %s 未 pass" % (rid, cid))
                elif rid not in _texts(check_by_id[cid].get("covers")): errors.append("需求 %s 的 verification_ids 含 %s，但该检查 covers 未列 %s（双向追踪不成立）" % (rid, cid, rid))
        if r.get("source") not in ("explicit", "inferred", "derived", "changed"):
            errors.append("%s(%s).source 必须 explicit/inferred/derived/changed" % (pre, rid))
    if final and not active_ids: errors.append("final: 没有活跃需求")
    for r in reqs:
        if isinstance(r, dict) and r.get("status") == "superseded" and not _text(r.get("superseded_by", "")) and not _text(r.get("change_reason", "")):
            warnings.append("已作废需求 %s 未写 superseded_by/change_reason" % r.get("id"))

    # ---- changes ----
    changes = _list(state.get("changes")); chg_ids = set()
    for i, ch in enumerate(changes):
        pre = "changes[%d]" % i
        if not isinstance(ch, dict): errors.append(pre + " 必须是对象"); continue
        cid = ch.get("id")
        if not _text(cid): errors.append(pre + ".id 必填"); continue
        if cid in chg_ids: errors.append("重复 change id: " + cid)
        chg_ids.add(cid)
        if not _text(ch.get("request")): errors.append("%s(%s).request 必填（本轮用户/上游的变更原文或等价摘要）" % (pre, cid))
        imp = ch.get("impact")
        if not isinstance(imp, dict): errors.append("%s(%s).impact 必须是对象：requirements/entities/interfaces/invariants/migrations 数组" % (pre, cid))
        else:
            for k in ("requirements", "entities", "interfaces", "invariants", "migrations"):
                if not isinstance(imp.get(k), list): errors.append("%s(%s).impact.%s 必须是数组（即使空也写[]）" % (pre, cid, k))
        if not _text(ch.get("decision")): errors.append("%s(%s).decision 必填" % (pre, cid))
        if ch.get("status") not in CHANGE_STATUS: errors.append("%s(%s).status 必须 implemented/planned/deferred" % (pre, cid))
        if final and ch.get("status") != "implemented": errors.append("final: 变更 %s 尚未 implemented" % cid)
    if final and not changes: errors.append("final: changes 为空——没有记录需求 intake/影响分析")

    # ---- glossary / quality scenarios / architecture / state machines / invariants ----
    gl = _list(state.get("glossary"))
    if not isinstance(state.get("glossary"), list): errors.append("glossary 必须是数组")
    for i, x in enumerate(gl):
        if not isinstance(x, dict) or not _text(x.get("term")) or not _text(x.get("definition")): errors.append("glossary[%d] 必须含 term/definition" % i)
    if final and not gl: errors.append("final: glossary 为空——领域术语没有统一")
    qs = _list(state.get("quality_scenarios"))
    for i, x in enumerate(qs):
        if not isinstance(x, dict) or not all(_text(x.get(k)) for k in ("id", "stimulus", "response", "measure")): errors.append("quality_scenarios[%d] 必须含 id/stimulus/response/measure" % i)
    if final and not qs: errors.append("final: quality_scenarios 为空——至少写出可度量的质量属性场景")
    arch = _dict(state.get("architecture"))
    mods = _list(arch.get("modules"))
    if final and not mods: errors.append("final: architecture.modules 为空")
    for i, m in enumerate(mods):
        if not isinstance(m, dict) or not _text(m.get("name")) or not _text(m.get("responsibility")): errors.append("architecture.modules[%d] 需要 name/responsibility" % i)
    decs = _list(arch.get("decisions"))
    if final and not decs: errors.append("final: architecture.decisions(ADR) 为空")
    for i, a in enumerate(decs):
        pre = "architecture.decisions[%d]" % i
        if not isinstance(a, dict): errors.append(pre + " 必须是对象"); continue
        for k in ("id", "title", "context", "decision", "consequences"):
            if not _text(a.get(k)): errors.append(pre + "." + k + " 必填")
        opts = a.get("options")
        if not isinstance(opts, list) or len(opts) < 2: errors.append(pre + " 必须有至少两个认真权衡的 options")
        else:
            for j, o in enumerate(opts):
                if not isinstance(o, dict) or not _text(o.get("name")) or not _text(o.get("pros")) or not _text(o.get("cons")): errors.append("%s.options[%d] 需 name/pros/cons" % (pre, j))
        if a.get("status") not in ("proposed", "accepted", "superseded", "rejected"): errors.append(pre + ".status 必须 proposed/accepted/superseded/rejected")
    dm = _dict(arch.get("data_model")); ents = _list(dm.get("entities"))
    if final and not ents: errors.append("final: architecture.data_model.entities 为空")
    ent_names = set()
    for i, e in enumerate(ents):
        pre = "architecture.data_model.entities[%d]" % i
        if not isinstance(e, dict) or not _text(e.get("name")): errors.append(pre + " 需要 name"); continue
        ent_names.add(e.get("name"))
        if not _text(e.get("key")): errors.append("%s(%s).key 必填（主键/身份约束）" % (pre, e.get("name")))
        if not isinstance(e.get("fields"), list) or not e.get("fields"): errors.append("%s(%s).fields 必须非空数组" % (pre, e.get("name")))
    if not isinstance(dm.get("relationships"), list): errors.append("architecture.data_model.relationships 必须是数组")
    sms = _list(state.get("state_machines"))
    if final and not sms: errors.append("final: state_machines 为空——至少记录一个关键实体的状态机")
    for i, sm in enumerate(sms):
        pre = "state_machines[%d]" % i
        if not isinstance(sm, dict) or not _text(sm.get("entity")): errors.append(pre + ".entity 必填"); continue
        states = _texts(sm.get("states")); trans = _list(sm.get("transitions"))
        if len(states) < 2: errors.append("%s(%s).states 至少两个状态" % (pre, sm.get("entity")))
        if not trans: errors.append("%s(%s).transitions 不能为空" % (pre, sm.get("entity")))
        for j, tr in enumerate(trans):
            if not isinstance(tr, dict) or not all(_text(tr.get(k)) for k in ("from", "to", "trigger", "guard")): errors.append("%s.transitions[%d] 必须写 from/to/trigger/guard" % (pre, j))
            elif tr.get("from") not in states or tr.get("to") not in states: errors.append("%s.transitions[%d] 引用了未列出的状态" % (pre, j))
    invs = _list(state.get("invariants")); inv_ids = set()
    for i, inv in enumerate(invs):
        pre = "invariants[%d]" % i
        if not isinstance(inv, dict): errors.append(pre + " 必须是对象"); continue
        iid = inv.get("id")
        if not _text(iid): errors.append(pre + ".id 必填"); continue
        if iid in inv_ids: errors.append("重复 invariant id: " + iid)
        inv_ids.add(iid)
        for k in ("statement", "scope"):
            if not _text(inv.get(k)): errors.append("%s(%s).%s 必填" % (pre, iid, k))
        if inv.get("severity") not in RISK_LEVELS: errors.append("%s(%s).severity 必须 high/medium/low" % (pre, iid))
        ver = inv.get("verification_ids")
        if not isinstance(ver, list): errors.append("%s(%s).verification_ids 必须是数组" % (pre, iid)); ver = []
        if final and not ver: errors.append("final: 不变量 %s 没有 verification_ids（必须被性质/状态机/并发/契约或数据库测试覆盖）" % iid)
        for cid in ver:
            if cid not in check_by_id: errors.append("不变量 %s 引用了不存在的检查 %r" % (iid, cid))
            elif final and check_by_id[cid].get("status") != "pass": errors.append("不变量 %s 的检查 %s 未 pass" % (iid, cid))
            elif iid not in _texts(check_by_id[cid].get("covers")): errors.append("不变量 %s 的 verification_ids 含 %s，但该检查 covers 未列 %s（双向追踪不成立）" % (iid, cid, iid))
    if final and not invs: errors.append("final: invariants 为空——没有把领域规则写成可验证不变量")
    for cid, c in check_by_id.items():
        for t in _texts(c.get("covers")):
            if t.startswith("REQ-") and t not in all_req_ids: warnings.append("check %s covers 未登记需求 %s" % (cid, t))
            if t.startswith("INV-") and t not in inv_ids: warnings.append("check %s covers 未登记不变量 %s" % (cid, t))

    # ---- risks ----
    risks = _list(state.get("risks")); risk_ids = set()
    for i, r in enumerate(risks):
        pre = "risks[%d]" % i
        if not isinstance(r, dict): errors.append(pre + " 必须是对象"); continue
        rid = r.get("id")
        if not _text(rid): errors.append(pre + ".id 必填"); continue
        if rid in risk_ids: errors.append("重复 risk id: " + rid)
        risk_ids.add(rid)
        for k in ("statement", "mitigation"):
            if not _text(r.get(k)): errors.append("%s(%s).%s 必填" % (pre, rid, k))
        if r.get("level") not in RISK_LEVELS: errors.append("%s(%s).level 必须 high/medium/low" % (pre, rid))
        if r.get("status") not in RISK_STATUS: errors.append("%s(%s).status 必须 open/mitigated/accepted/closed" % (pre, rid))
        if r.get("status") in ("mitigated", "closed", "accepted") and not _text(r.get("mitigation")): errors.append("%s(%s) 已处理但 mitigation 缺少依据/理由" % (pre, rid))
        if not isinstance(r.get("cycles"), list): errors.append("%s(%s).cycles 必须是数组" % (pre, rid))
        if r.get("level") in ("high", "medium") and r.get("status") == "open" and final: errors.append("final: 风险 %s 仍为 open（%s）" % (rid, r.get("level")))
    if final and not risks: errors.append("final: risks 为空")

    # ---- cycles ----
    cycles = _list(state.get("cycles"))
    for i, c in enumerate(cycles):
        pre = "cycles[%d]" % i
        if not isinstance(c, dict): errors.append(pre + " 必须是对象"); continue
        expected = "C%d" % (i + 1)
        if c.get("id") != expected: errors.append("%s.id 应为 %s" % (pre, expected))
        for k in ("title", "objective", "delivered", "next_step", "commit"):
            if not _text(c.get(k)): errors.append("%s.%s 必填" % (pre, k))
        ccs = c.get("change_ids")
        if not isinstance(ccs, list) or not ccs: errors.append(pre + ".change_ids 必须至少关联1个变更 intake")
        else:
            for x in ccs:
                if x not in chg_ids: errors.append("%s.change_ids 引用了不存在的 change %r" % (pre, x))
        crs = c.get("risks")
        if not isinstance(crs, list) or not crs: errors.append(pre + ".risks 至少列1个关联风险")
        else:
            for x in crs:
                if x not in risk_ids: errors.append(pre + ".risks 引用未知风险 %r" % (x,))
        opts = c.get("options")
        if not isinstance(opts, list) or len(opts) < 2: errors.append(pre + ".options 至少两个真实备选方案")
        else:
            chosen = 0
            for j, o in enumerate(opts):
                if not isinstance(o, dict): errors.append("%s.options[%d] 必须是对象" % (pre, j)); continue
                if not _text(o.get("name")) or not _text(o.get("tradeoff")): errors.append("%s.options[%d] 需要 name/tradeoff" % (pre, j))
                if not isinstance(o.get("chosen"), bool): errors.append("%s.options[%d].chosen 必须布尔" % (pre, j))
                elif o["chosen"]: chosen += 1
            if chosen != 1: errors.append(pre + ".options 必须恰有一个 chosen:true")
        acc = c.get("acceptance")
        if not isinstance(acc, list) or not acc: errors.append(pre + ".acceptance 至少一条可验收项")
        else:
            for j, a in enumerate(acc):
                apre = "%s.acceptance[%d]" % (pre, j)
                if not isinstance(a, dict): errors.append(apre + " 必须是对象"); continue
                for k in ("id", "criterion"): 
                    if not _text(a.get(k)): errors.append(apre + "." + k + " 必填")
                rids = a.get("requirement_ids")
                if not isinstance(rids, list) or not rids: errors.append(apre + ".requirement_ids 必须至少关联1个需求")
                else:
                    for r in rids:
                        if r not in all_req_ids: errors.append(apre + ".requirement_ids 引用未知需求 %r" % (r,))
                cids = a.get("check_ids")
                if not isinstance(cids, list) or not cids: errors.append(apre + ".check_ids 至少关联1条由 run-check 真实执行的检查")
                else:
                    for cid in cids:
                        if cid not in check_by_id: errors.append(apre + " 引用未知/尚未执行的检查 %r（先 run-check）" % (cid,))
                        elif final and check_by_id[cid].get("status") != "pass": errors.append(apre + " 的检查 %s 不是 pass" % cid)
        rev = _dict(c.get("review"))
        if rev.get("verdict") not in VERDICTS: errors.append(pre + ".review.verdict 必须 continue/fix/stop/blocked")
        if not _text(rev.get("notes")): errors.append(pre + ".review.notes 必填")
        if not isinstance(rev.get("residual_risks"), list): errors.append(pre + ".review.residual_risks 必须是数组")
        if not isinstance(c.get("completed"), bool): errors.append(pre + ".completed 必须布尔")
        if final and c.get("completed") is not True: errors.append(pre + " 尚未 completed")
    if final:
        if not cycles: errors.append("final: 没有 cycle")
        else:
            last_rev = _dict(_dict(cycles[-1]).get("review"))
            if last_rev.get("verdict") != "stop": errors.append("final: 最后一圈 review.verdict 必须为 stop")
            # every active requirement must be referenced by at least one cycle acceptance linked to a passing check
            covered = set()
            for c in cycles:
                if not isinstance(c, dict) or c.get("completed") is not True: continue
                for a in _list(c.get("acceptance")):
                    if isinstance(a, dict) and a.get("check_ids") and all(check_by_id.get(cid, {}).get("status") == "pass" for cid in _list(a.get("check_ids"))):
                        covered.update(_texts(a.get("requirement_ids")))
            for rid in sorted(active_ids - covered):
                errors.append("final: 活跃需求 %s 没有被任何已完成圈子的已通过验收覆盖" % rid)
            for cap in caps:
                if isinstance(cap, dict) and cap.get("status") == "implemented":
                    for rid in _texts(cap.get("requirement_ids")):
                        if rid not in active_ids: errors.append("final: 能力 %s 的已实现依据需求 %s 不是活跃需求" % (cap.get("id"), rid))
                        elif rid not in covered: errors.append("final: 能力 %s 所依据需求 %s 未被已通过验收覆盖" % (cap.get("id"), rid))
            # high-severity invariants require a real behavioural check, not a static/manual assertion
            weak = {"static_check", "manual_smoke", "review"}
            for inv in invs:
                if not isinstance(inv, dict) or inv.get("severity") != "high": continue
                vids = _texts(inv.get("verification_ids"))
                substantive = []
                for cid in vids:
                    cc = check_by_id.get(cid, {})
                    if cc.get("status") == "pass" and cc.get("kind") not in weak: substantive.append(cid)
                if not substantive: errors.append("final: 高严重级不变量 %s 只有静态/人工/自述检查，至少需要一条实际行为类检查（契约/性质/状态机/并发/迁移/重启）" % inv.get("id"))
    # verification / handoff
    ver = _dict(state.get("verification"))
    if ver.get("status") not in VERIFY_STATUS: errors.append("verification.status 必须 pass/partial/fail/not_run")
    if not _text(ver.get("summary")): errors.append("verification.summary 必填")
    _check_req_list(errors, "verification.limitations", ver.get("limitations"), allow_empty=not final)
    if final and ver.get("status") != "pass": errors.append("final: verification.status 必须 pass")
    if final and not _texts(ver.get("limitations")): errors.append("final: verification.limitations 至少诚实写1条未验证边界/局限")
    h = _dict(state.get("handoff"))
    _check_req_list(errors, "handoff.run", h.get("run"), allow_empty=not final)
    _check_req_list(errors, "handoff.known_limitations", h.get("known_limitations"), allow_empty=not final)
    _check_req_list(errors, "handoff.next_options", h.get("next_options"), allow_empty=True)
    if final and status != "delivered": errors.append("final: status 必须 delivered")
    return errors, warnings


def esc(x): return html.escape("" if x is None else str(x), quote=True)
def badge(x, mapping=None, cls="neutral"):
    mapping = mapping or {}; key = str(x or "")
    colors = {"delivered": "ok", "pass": "ok", "mitigated": "ok", "closed": "ok", "verified": "ok", "implemented": "ok", "accepted": "warn", "open": "warn", "high": "bad", "medium": "warn", "low": "neutral", "fail": "bad", "blocked": "bad", "partial": "warn", "in_progress": "info"}
    c = colors.get(key, cls)
    return '<span class="badge %s">%s</span>' % (c, esc(mapping.get(key, key or "—")))


def ul(items, empty="（未填写）"):
    vals = _texts(items)
    if not vals: return '<p class="muted">%s</p>' % esc(empty)
    return "<ul>" + "".join("<li>%s</li>" % esc(x) for x in vals) + "</ul>"


def render_html(state):
    state = _dict(state); pr = _dict(state.get("project")); ch = _dict(state.get("charter")); reqs = [r for r in _list(state.get("requirements")) if isinstance(r, dict)]; checks = [c for c in _list(state.get("checks")) if isinstance(c, dict)]; cyc = [c for c in _list(state.get("cycles")) if isinstance(c, dict)]; risks = [r for r in _list(state.get("risks")) if isinstance(r, dict)]; chs = [c for c in _list(state.get("changes")) if isinstance(c, dict)]; invs = [r for r in _list(state.get("invariants")) if isinstance(r, dict)]; chk = {c.get("id"): c for c in checks}; status = state.get("status", "in_progress"); name = pr.get("name", "未命名项目"); goal = pr.get("goal", "")
    today = datetime.date.today().isoformat(); last = cyc[-1] if cyc else {}; active = [r for r in reqs if r.get("status") == "active"]; passed_checks = sum(1 for c in checks if c.get("status") == "pass"); highopen = [r for r in risks if r.get("status") == "open" and r.get("level") in ("high", "medium")]
    css = """*{box-sizing:border-box}body{margin:0;background:#f4f7fb;color:#172033;font:16px/1.7 'Microsoft YaHei',system-ui,sans-serif}main{max-width:1100px;margin:0 auto;padding:30px 20px 70px}.hero{background:linear-gradient(135deg,#12366d,#2252a3);color:#fff;padding:34px 36px;border-radius:18px}.eyebrow{font-size:13px;letter-spacing:.12em;opacity:.82}.hero h1{margin:.2em 0 .15em;font-size:31px;line-height:1.35}.hero p{margin:.2em 0;font-size:17px}.stats{display:flex;flex-wrap:wrap;gap:12px;margin-top:20px}.stats div{background:#ffffff18;border:1px solid #ffffff33;border-radius:11px;padding:9px 15px;min-width:130px}.stats strong{display:block;font-size:22px}.section{background:#fff;border:1px solid #dbe2ec;border-radius:15px;margin-top:20px;padding:23px 27px;box-shadow:0 3px 14px #1831510b}.section h2{font-size:22px;margin:0 0 .5em;color:#153b74}.section h3{font-size:18px;margin:16px 0 6px}.muted{color:#596579;font-size:14px}.lead{font-size:18px;background:#eef4ff;border-left:5px solid #2252a3;padding:13px 17px;border-radius:6px}.badge{display:inline-block;border-radius:999px;padding:2px 9px;font-size:13px;font-weight:600;white-space:nowrap;background:#eef1f5;color:#354052}.badge.ok{background:#e4f5eb;color:#17643a}.badge.warn{background:#fff2cf;color:#805500}.badge.bad{background:#fde7e7;color:#9d2424}.badge.info{background:#e5f0fc;color:#184a7c}table{width:100%;border-collapse:collapse;font-size:13.8px;margin-top:7px}th,td{text-align:left;vertical-align:top;padding:8px 9px;border-bottom:1px solid #dbe2ec;overflow-wrap:anywhere}th{background:#f5f8fc;color:#344763;font-size:13px}code{font-family:Consolas,monospace;font-size:13px;background:#f0f3f8;padding:2px 5px;border-radius:4px;overflow-wrap:anywhere}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f0f3f8;padding:7px 9px;border-radius:5px;font-size:12.5px;margin:3px 0}ul,ol{padding-left:1.4em;margin:.35em 0}.cycle{border-top:1px solid #dbe2ec;padding:18px 0 9px}.cycle:first-of-type{border-top:0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}.warnbox{background:#fff7df;border:1px solid #ecd692;border-radius:10px;padding:12px 16px;margin-top:12px}.footer{color:#596579;font-size:13px;text-align:center;margin-top:24px}@media(max-width:720px){main{padding:14px 10px 36px}.hero{padding:24px 20px}.section{padding:18px 14px}.grid{grid-template-columns:1fr}th,td{padding:6px 5px}}"""
    p = ['<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>螺旋工程简报 · %s</title><style>%s</style></head><body><main>' % (esc(name), css)]
    p.append('<header class="hero"><div class="eyebrow">SPIRAL DEV v2 · 给普通人的工程交付简报</div><h1>%s</h1><p>%s</p><div class="stats"><div>当前状态<strong>%s</strong></div><div>活跃需求<strong>%d</strong></div><div>真实验证检查<strong>%d / %d</strong></div><div>未关闭高/中风险<strong>%d</strong></div><div>更新日期<strong>%s</strong></div></div></header>' % (esc(name), esc(goal), badge(status, STATUS_ZH), len(active), passed_checks, len(checks), len(highopen), esc(today)))
    p.append('<section class="section"><h2>一分钟看懂</h2><p class="lead">%s</p>' % esc(last.get("delivered", "尚未交付任何增量")))
    if status != "delivered": p.append('<p>当前是真实的阶段进度，尚未宣称最终完成。</p>')
    if highopen: p.append('<div class="warnbox"><b>仍开放的高/中风险：</b>%s</div>' % "；".join(esc(r.get("statement", "")) for r in highopen))
    p.append('</section>')
    dr = _dict(state.get("domain_research")); caps = [c for c in _list(dr.get("capability_map")) if isinstance(c, dict)]
    p.append('<section class="section"><h2>先研究领域，再决定做什么：能力地图</h2><p><b>领域：</b>%s　<b>真实业务目标：</b>%s</p><div class="grid"><div><h4>利益相关者/角色</h4>%s<h4>核心工作流</h4>%s</div><div><h4>领域失效模式/风险</h4>%s<h4>已知未知/待验证</h4>%s</div></div>' % (esc(dr.get("domain", "")), esc(dr.get("business_goal", "")), ul(dr.get("stakeholders")), ul(dr.get("core_workflows")), ul(dr.get("domain_failure_modes")), ul(dr.get("unknowns"))))
    refs = [x for x in _list(dr.get("reference_systems")) if isinstance(x, dict)]
    if refs:
        p.append('<h4>参考系统/标准/资料来源</h4><ul>' + "".join('<li><b>%s</b> — %s（%s）</li>' % (esc(x.get("name", "")), esc(x.get("takeaway", "")), esc(x.get("source", ""))) for x in refs) + '</ul>')
    if caps:
        p.append('<table><thead><tr><th>能力ID</th><th>领域/能力</th><th>为何必须有</th><th>优先级/状态</th><th>关联需求</th></tr></thead><tbody>' + "".join('<tr><td>%s</td><td><b>%s</b>：%s</td><td>%s</td><td>%s / %s</td><td>%s</td></tr>' % (esc(c.get("id", "")), esc(c.get("area", "")), esc(c.get("capability", "")), esc(c.get("why", "")), esc(c.get("priority", "")), esc(c.get("status", "")), esc(", ".join(_texts(c.get("requirement_ids"))) or "—")) for c in caps) + '</tbody></table>')
    p.append('<p class="muted">这张地图用来防止“用户提到一个页面就只做那个页面”。必须能力未真正实现时，不得宣称工业级完成。</p></section>')
    p.append('<section class="section"><h2>这次用户得到了什么、被哪些要求约束</h2><div class="grid"><div><h4>目标用户/场景</h4>%s<h4>用户能得到的结果</h4>%s</div><div><h4>明确不做</h4>%s<h4>完成定义</h4>%s</div></div><h4>约束</h4>%s' % (ul(ch.get("users")), ul(ch.get("outcomes")), ul(ch.get("non_goals")), ul(ch.get("definition_of_done")), ul(ch.get("constraints"))))
    if ch.get("assumptions"):
        p.append('<h3>我替你做了哪些假设（不是已确认事实）</h3>')
        for a in _list(ch.get("assumptions")):
            if isinstance(a, dict): p.append('<p><b>%s</b> %s 　<small class="muted">理由：%s；若错了：%s</small></p>' % (esc(a.get("id", "")), esc(a.get("statement", "")), esc(a.get("rationale", "")), esc(a.get("risk_if_wrong", ""))))
    p.append('</section>')
    p.append('<section class="section"><h2>需求、变更影响与追踪（不是功能清单表演）</h2><p class="muted">每条活跃 P0/P1 要求必须映射到实际执行且通过的检查；新需求先分析影响再实现，旧要求作废必须留原因与替代。</p><table><thead><tr><th>ID</th><th>优先级/类型</th><th>要求</th><th>状态</th><th>验证检查</th></tr></thead><tbody>')
    for r in reqs:
        cid = r.get("id", ""); vids = _texts(r.get("verification_ids")); ok = bool(vids) and all(chk.get(x, {}).get("status") == "pass" for x in vids)
        p.append('<tr><td>%s</td><td>%s / %s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (esc(cid), badge(r.get("priority"), PRI_ZH), esc(TYPE_ZH.get(r.get("type"), r.get("type", ""))), esc(r.get("statement", "")), badge(r.get("status")) + (' <span class="badge ok">有据</span>' if ok else ' <span class="badge warn">缺验证</span>'), esc("、".join(vids) if vids else "—")))
    p.append('</tbody></table>')
    if chs:
        p.append('<h3>本轮/历次变更 intake 与影响范围</h3><table><thead><tr><th>变更</th><th>用户原意摘要</th><th>影响（需求/实体/接口/不变量/迁移）</th><th>决定/状态</th></tr></thead><tbody>')
        for chg in chs:
            imp = _dict(chg.get("impact")); imp_s = "需求:%s；实体:%s；接口:%s；不变量:%s；迁移:%s" % (", ".join(_texts(imp.get("requirements"))) or "—", ", ".join(_texts(imp.get("entities"))) or "—", ", ".join(_texts(imp.get("interfaces"))) or "—", ", ".join(_texts(imp.get("invariants"))) or "—", ", ".join(_texts(imp.get("migrations"))) or "—")
            p.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (esc(chg.get("id", "")), esc(chg.get("request", "")), esc(imp_s), esc(chg.get("decision", "")) + ' ' + badge(chg.get("status", ""))))
        p.append('</tbody></table>')
    p.append('</section>')
    # architecture / invariants
    p.append('<section class="section"><h2>架构、领域模型与不变量</h2>')
    arch = _dict(state.get("architecture")); p.append('<p><b>架构风格/取舍：</b>%s</p>' % esc(arch.get("style", "（未填写）")))
    mods = [m for m in _list(arch.get("modules")) if isinstance(m, dict)]
    if mods:
        p.append('<h3>模块职责</h3><ul>' + "".join("<li><b>%s</b>：%s</li>" % (esc(m.get("name", "")), esc(m.get("responsibility", ""))) for m in mods) + '</ul>')
    decs = [d for d in _list(arch.get("decisions")) if isinstance(d, dict)]
    for d in decs:
        p.append('<h3>ADR %s · %s <small>%s</small></h3><p>%s</p><ul>' % (esc(d.get("id", "")), esc(d.get("title", "")), badge(d.get("status", "")), esc(d.get("context", ""))))
        for o in _list(d.get("options")):
            if isinstance(o, dict): p.append('<li><b>%s</b>　优点：%s　代价：%s</li>' % (esc(o.get("name", "")), esc(o.get("pros", "")), esc(o.get("cons", ""))))
        p.append('</ul><p><b>决定：</b>%s<br><b>后果/代价：</b>%s</p>' % (esc(d.get("decision", "")), esc(d.get("consequences", ""))))
    dm = _dict(arch.get("data_model")); ents = [e for e in _list(dm.get("entities")) if isinstance(e, dict)]
    if ents:
        p.append('<h3>数据模型</h3><table><thead><tr><th>实体</th><th>主键</th><th>字段/约束</th><th>关联不变量</th></tr></thead><tbody>' + "".join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (esc(e.get("name", "")), esc(e.get("key", "")), esc(", ".join(str(x) for x in _list(e.get("fields")))), esc(", ".join(_texts(e.get("invariants"))))) for e in ents) + '</tbody></table>')
    sms = [s for s in _list(state.get("state_machines")) if isinstance(s, dict)]
    for sm in sms:
        p.append('<h3>状态机 · %s</h3><p>状态：%s</p><ul>' % (esc(sm.get("entity", "")), esc("、".join(_texts(sm.get("states"))))))
        for tr in _list(sm.get("transitions")):
            if isinstance(tr, dict): p.append('<li><code>%s</code> → <code>%s</code>：%s；守卫：%s</li>' % (esc(tr.get("from", "")), esc(tr.get("to", "")), esc(tr.get("trigger", "")), esc(tr.get("guard", ""))))
        p.append('</ul>')
    if invs:
        p.append('<h3>可执行不变量</h3><table><thead><tr><th>ID</th><th>级别</th><th>不变量</th><th>验证</th></tr></thead><tbody>')
        for inv in invs:
            vids = _texts(inv.get("verification_ids")); ok = bool(vids) and all(chk.get(x, {}).get("status") == "pass" for x in vids)
            p.append('<tr><td>%s</td><td>%s</td><td>%s<br><span class="muted">范围：%s</span></td><td>%s %s</td></tr>' % (esc(inv.get("id", "")), badge(inv.get("severity"), LEVEL_ZH), esc(inv.get("statement", "")), esc(inv.get("scope", "")), esc("、".join(vids) if vids else "—"), '<span class="badge ok">已覆盖</span>' if ok else '<span class="badge warn">缺验证</span>'))
        p.append('</tbody></table>')
    qs = [q for q in _list(state.get("quality_scenarios")) if isinstance(q, dict)]
    if qs:
        p.append('<h3>质量属性场景</h3><ul>' + "".join("<li><b>%s</b>：当 %s，系统应 %s；度量：%s</li>" % (esc(q.get("id", "")), esc(q.get("stimulus", "")), esc(q.get("response", "")), esc(q.get("measure", ""))) for q in qs) + '</ul>')
    p.append('</section>')
    # risks
    p.append('<section class="section"><h2>风险看板</h2><table><thead><tr><th>编号</th><th>风险/失效模式</th><th>等级</th><th>状态</th><th>缓解/接受理由</th><th>相关圈</th></tr></thead><tbody>')
    for r in risks: p.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (esc(r.get("id", "")), esc(r.get("statement", "")), badge(r.get("level"), LEVEL_ZH), badge(r.get("status"), RISK_ZH), esc(r.get("mitigation", "")), esc(", ".join(str(x) for x in _list(r.get("cycles"))))))
    p.append('</tbody></table></section>')
    # cycles
    p.append('<section class="section"><h2>螺旋进度：每圈交付与复盘</h2>')
    for c in cyc:
        p.append('<div class="cycle"><h3>%s · %s　<span class="badge %s">%s</span></h3><p><b>目标：</b>%s</p><p><b>实际交付：</b>%s</p><p><b>本轮变更：</b>%s　<b>风险：</b>%s</p>' % (esc(c.get("id", "")), esc(c.get("title", "")), "ok" if c.get("completed") is True else "warn", "已完成" if c.get("completed") is True else "未完成", esc(c.get("objective", "")), esc(c.get("delivered", "")), esc("、".join(_texts(c.get("change_ids")))), esc("、".join(_texts(c.get("risks"))))))
        opts = [o for o in _list(c.get("options")) if isinstance(o, dict)]
        if opts: p.append('<ul>' + "".join('<li><b>%s</b>：%s（%s）</li>' % ('选用' if o.get("chosen") is True else '未选', esc(o.get("name", "")), esc(o.get("tradeoff", ""))) for o in opts) + '</ul>')
        for a in _list(c.get("acceptance")):
            if isinstance(a, dict):
                cs = _texts(a.get("check_ids")); ok = bool(cs) and all(chk.get(i, {}).get("status") == "pass" for i in cs)
                p.append('<p><span class="badge %s">%s</span> <b>%s</b> %s　<small class="muted">覆盖：%s；检查：%s</small></p>' % ("ok" if ok else "warn", "通过" if ok else "待验证", esc(a.get("id", "")), esc(a.get("criterion", "")), esc("、".join(_texts(a.get("requirement_ids")))), esc("、".join(cs))))
        rv = _dict(c.get("review")); p.append('<p><b>复盘：</b>%s　<b>决定：</b>%s</p><p><b>下一步：</b>%s　<small class="muted">Git标记：%s</small></p>' % (esc(rv.get("notes", "")), esc(rv.get("verdict", "")), esc(c.get("next_step", "")), esc(c.get("commit", ""))))
        if _texts(rv.get("residual_risks")): p.append('<p class="muted">残余限制：%s</p>' % esc("；".join(_texts(rv.get("residual_risks")))))
        p.append('</div>')
    p.append('</section>')
    # checks/evidence
    p.append('<section class="section"><h2>真实执行过的检查及证据</h2><p class="muted">由 `spiral.py run-check` 实际运行；日志哈希写入状态，更改日志会令 final 闸门失败。</p>')
    if not checks: p.append('<p class="muted">（还没有执行证据）</p>')
    else:
        p.append('<table><thead><tr><th>检查</th><th>类型</th><th>覆盖</th><th>退出码/用时</th><th>实际命令</th><th>证据</th></tr></thead><tbody>')
        for c in checks: p.append('<tr><td><b>%s</b> %s<br>%s %s</td><td>%s</td><td>%s</td><td>%s / %.2fs</td><td><code>%s</code></td><td><code>%s</code><br><span class="muted">%s…</span></td></tr>' % (esc(c.get("id", "")), badge(c.get("status")), esc(c.get("name", "")), '', esc(KIND_ZH.get(c.get("kind"), c.get("kind", ""))), esc("、".join(_texts(c.get("covers")))), esc(c.get("returncode")), float(c.get("duration_s") or 0), esc(c.get("command", "")), esc(c.get("log", "")), esc(str(c.get("sha256", ""))[:16])))
        p.append('</tbody></table>')
    ver = _dict(state.get("verification")); p.append('<h4>验证边界与已知限制</h4>%s' % ul(ver.get("limitations"), "（未填写验证边界）"))
    p.append('</section>')
    h = _dict(state.get("handoff")); p.append('<section class="section"><h2>现在怎么用</h2><ol>')
    for x in _texts(h.get("run")): p.append('<li><code>%s</code></li>' % esc(x))
    if not _texts(h.get("run")): p.append('<li class="muted">（未填写运行方法）</li>')
    p.append('</ol><h4>已知限制</h4>%s<h4>下一步可做但还没做</h4>%s</section>' % (ul(h.get("known_limitations")), ul(h.get("next_options"), "（暂无）")))
    p.append('<div class="footer">由 spiral-dev v2 的 <code>spiral.py report</code> 从 <code>.spiral/state.json</code> 自动生成 · %s</div>' % esc(today))
    p.append('</main></body></html>')
    return "\n".join(p)


def render_md(state):
    pr = _dict(state.get("project")); ch = _dict(state.get("charter")); reqs = [r for r in _list(state.get("requirements")) if isinstance(r, dict)]; checks = [c for c in _list(state.get("checks")) if isinstance(c, dict)]; cyc = [c for c in _list(state.get("cycles")) if isinstance(c, dict)]; risks = [r for r in _list(state.get("risks")) if isinstance(r, dict)]; chk = {c.get("id"): c for c in checks}; L = []
    L += ["# 螺旋工程简报 · %s" % (pr.get("name") or "未命名项目"), "", "> " + (pr.get("goal") or "（未写目标）"), "", "- 当前状态：**%s**" % STATUS_ZH.get(state.get("status"), str(state.get("status"))), "- 活跃需求：%d；检查通过：%d/%d" % (sum(1 for r in reqs if r.get("status") == "active"), sum(1 for c in checks if c.get("status") == "pass"), len(checks)), "- 数据更新：%s" % datetime.date.today().isoformat(), "", "## 一分钟看懂", "", (cyc[-1].get("delivered") if cyc else "尚未交付任何增量") or "", "", "## 目标、非目标与完成定义", "", "**用户/场景：** " + ("；".join(_texts(ch.get("users"))) or "—"), "", "**用户得到：** " + ("；".join(_texts(ch.get("outcomes"))) or "—"), "", "**明确不做：** " + ("；".join(_texts(ch.get("non_goals"))) or "—"), "", "**完成定义：** " + ("；".join(_texts(ch.get("definition_of_done"))) or "—"), "", "## 需求与追踪", "", "|ID|优先级|类型|要求|状态|验证|", "|---|---|---|---|---|---|"]
    for r in reqs:
        vids = _texts(r.get("verification_ids")); ok = bool(vids) and all(chk.get(x, {}).get("status") == "pass" for x in vids); L.append("|%s|%s|%s|%s|%s|%s|" % (r.get("id", ""), r.get("priority", ""), r.get("type", ""), str(r.get("statement", "")).replace("|", "/"), r.get("status", "") + (" 有据" if ok else " 缺验证"), ", ".join(vids) or "—"))
    arch = _dict(state.get("architecture")); L += ["", "## 架构决策/领域模型/不变量", "", "**架构风格：** " + str(arch.get("style", ""))]
    for d in _list(arch.get("decisions")):
        if isinstance(d, dict):
            L += ["", "### ADR %s · %s" % (d.get("id", ""), d.get("title", "")), "- 背景：%s" % d.get("context", "")]
            for o in _list(d.get("options")):
                if isinstance(o, dict): L.append("- 方案 %s：优点 %s；代价 %s" % (o.get("name", ""), o.get("pros", ""), o.get("cons", "")))
            L += ["- 决定：%s" % d.get("decision", ""), "- 后果：%s" % d.get("consequences", "")]
    for i in [x for x in _list(state.get("invariants")) if isinstance(x, dict)]:
        L.append("- **%s** [%s] %s（验证：%s）" % (i.get("id", ""), i.get("severity", ""), i.get("statement", ""), ", ".join(_texts(i.get("verification_ids"))) or "缺验证"))
    for sm in [x for x in _list(state.get("state_machines")) if isinstance(x, dict)]:
        L.append("- 状态机 **%s**：%s；转移：%s" % (sm.get("entity", ""), "、".join(_texts(sm.get("states"))), "；".join("%s→%s(%s; %s)" % (t.get("from", ""), t.get("to", ""), t.get("trigger", ""), t.get("guard", "")) for t in _list(sm.get("transitions")) if isinstance(t, dict))))
    for c in [x for x in _list(state.get("changes")) if isinstance(x, dict)]:
        imp = _dict(c.get("impact")); L.append("- 变更 **%s**：%s → %s；影响需求:%s 实体:%s 接口:%s 不变量:%s 迁移:%s" % (c.get("id", ""), c.get("request", ""), c.get("status", ""), ", ".join(_texts(imp.get("requirements"))) or "—", ", ".join(_texts(imp.get("entities"))) or "—", ", ".join(_texts(imp.get("interfaces"))) or "—", ", ".join(_texts(imp.get("invariants"))) or "—", ", ".join(_texts(imp.get("migrations"))) or "—"))
    L += ["", "## 风险看板", ""]
    for r in risks: L.append("- **%s** [%s/%s] %s；措施：%s" % (r.get("id", ""), LEVEL_ZH.get(r.get("level"), r.get("level", "")), RISK_ZH.get(r.get("status"), r.get("status", "")), r.get("statement", ""), r.get("mitigation", "")))
    L += ["", "## 螺旋进度", ""]
    for c in cyc:
        rv = _dict(c.get("review")); L += ["### %s · %s [%s]" % (c.get("id", ""), c.get("title", ""), "已完成" if c.get("completed") is True else "未完成"), "", "- 目标：%s" % c.get("objective", ""), "- 交付：%s" % c.get("delivered", "")]; L += ["  - 方案%s：%s — %s" % ("（选用）" if o.get("chosen") is True else "", o.get("name", ""), o.get("tradeoff", "")) for o in _list(c.get("options")) if isinstance(o, dict)]
        for a in _list(c.get("acceptance")):
            if isinstance(a, dict): L.append("- 验收 %s：%s（需求 %s；检查 %s）" % (a.get("id", ""), a.get("criterion", ""), ", ".join(_texts(a.get("requirement_ids"))), ", ".join(_texts(a.get("check_ids")))))
        L += ["- 复盘：%s；决定：%s；下一步：%s；Git：%s" % (rv.get("notes", ""), rv.get("verdict", ""), c.get("next_step", ""), c.get("commit", "")), "- 残余限制：%s" % ("；".join(_texts(rv.get("residual_risks"))) or "无记录"), ""]
    L += ["## 真实执行过的检查", ""]
    for c in checks: L.append("- **%s %s** [%s] `%s` → exit=%s, %.2fs；覆盖：%s；证据 `%s` sha256=%s" % (c.get("id", ""), c.get("name", ""), c.get("status", ""), c.get("command", ""), c.get("returncode"), float(c.get("duration_s") or 0), ", ".join(_texts(c.get("covers"))), c.get("log", ""), str(c.get("sha256", ""))[:16] + "…"))
    ver = _dict(state.get("verification")); L += ["", "## 最后验收与限制", "", "- 状态：%s；摘要：%s" % (ver.get("status", ""), ver.get("summary", "")), "- 尚未验证/不保证：%s" % ("；".join(_texts(ver.get("limitations"))) or "（未填写）")]
    h = _dict(state.get("handoff")); L += ["", "## 现在怎么用", ""] + ["%d. `%s`" % (i + 1, x) for i, x in enumerate(_texts(h.get("run")))] + ["", "**已知限制：** " + ("；".join(_texts(h.get("known_limitations"))) or "—"), "", "**下一步可做：** " + ("；".join(_texts(h.get("next_options"))) or "暂无"), "", "---", "由 spiral-dev v2 的 `spiral.py report` 自动生成；真实证据以 `.spiral/evidence/` 和复现为准。", ""]
    return "\n".join(L)


def command_init(args):
    root = Path(args.root).resolve(); p = state_path(root)
    if p.exists() and not args.force:
        print("ERROR: %s 已存在；不要覆盖已有工程台账。若确认重置请自行备份后用 --force。" % p, file=sys.stderr); return 2
    p.parent.mkdir(parents=True, exist_ok=True); state = new_state(args.name.strip(), args.goal.strip()); save_state(root, state)
    print("[OK] created", p); print("下一步：先把用户需求写成 changes/REQ/ARCH/INV 等；之后用 `run-check` 真实执行验收，不要手填 pass。")
    return 0


def command_run_check(args):
    root = Path(args.root).resolve()
    try: state = load_state(root)
    except Exception as e: print("ERROR: "+str(e), file=sys.stderr); return 2
    cid = args.id.strip()
    if not re.match(r"^[A-Za-z0-9_.-]+$", cid): print("ERROR: check id 只能含字母数字_.-", file=sys.stderr); return 2
    covers = [x.strip() for x in args.covers.split(",") if x.strip()]
    if not covers: print("ERROR: --covers 至少列一个 REQ/INV id", file=sys.stderr); return 2
    if not args.cmd.strip(): print("ERROR: --cmd 不能为空", file=sys.stderr); return 2
    evdir = root / ".spiral" / "evidence"; evdir.mkdir(parents=True, exist_ok=True)
    logpath = evdir / (cid + ".log")
    t0 = time.time(); started = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    timed_out = False
    try:
        proc = subprocess.run(args.cmd, cwd=str(root), shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=args.timeout)
        outb = proc.stdout or b""; rc = proc.returncode
    except subprocess.TimeoutExpired as e:
        outb = (e.stdout or b"") + b"\n[TIMEOUT]\n"; rc = 124; timed_out = True
    except Exception as e:
        outb = ("[FAILED TO START] %s\n" % e).encode("utf-8", "replace"); rc = 127
    duration = round(time.time() - t0, 3)
    header = ("$ cd %s\n$ %s\n# check-id: %s\n# kind: %s\n# covers: %s\n# started: %s\n# exit-code: %s\n# duration-seconds: %s\n\n" % (root, args.cmd, cid, args.kind, ", ".join(covers), started, rc, duration)).encode("utf-8")
    data = header + outb
    tmp = logpath.with_suffix(".log.tmp")
    with tmp.open("wb") as f: f.write(data)
    os.replace(str(tmp), str(logpath))
    digest = hashlib.sha256(data).hexdigest(); status = "pass" if rc == 0 else "fail"
    fp, _n = worktree_digest(root)
    entry = {"id": cid, "name": args.name.strip() or cid, "kind": args.kind, "covers": covers, "command": args.cmd, "status": status, "returncode": rc, "ran_at": started, "duration_s": duration, "log": ".spiral/evidence/" + cid + ".log", "sha256": digest, "size": len(data), "worktree_sha256": fp}
    checks = state.setdefault("checks", []); checks[:] = [c for c in checks if not (isinstance(c, dict) and c.get("id") == cid)]; checks.append(entry); save_state(root, state)
    tail = outb.decode("utf-8", "replace")[-3500:]
    print("[%s] %s exit=%s duration=%.2fs log=%s sha256=%s" % (status.upper(), cid, rc, duration, entry["log"], digest[:16]+"…"))
    if tail.strip(): print("--- last output ---\n"+tail)
    if timed_out: print("[TIMEOUT] exceeded %ss" % args.timeout)
    return 0 if rc == 0 else (rc if 0 < rc < 126 else 1)


def command_validate(args):
    root = Path(args.root).resolve()
    try: state = load_state(root)
    except FileNotFoundError as e: print("ERROR: "+str(e), file=sys.stderr); return 2
    except Exception as e: print("ERROR: cannot parse state.json: %s" % e, file=sys.stderr); return 2
    errors, warnings = validate_state(state, final=args.final, root=root)
    for w in warnings: print("[WARN] "+w)
    for e in errors: print("[ERROR] "+e)
    if errors:
        print("FAILED: %d error(s)%s" % (len(errors), " (final engineering gate)" if args.final else "")); return 1
    print("[OK] state valid (%s); %d active requirement(s), %d check(s), %d cycle(s)." % ("final gate" if args.final else "structure", sum(1 for r in _list(state.get("requirements")) if isinstance(r,dict) and r.get("status")=="active"), len(_list(state.get("checks"))), len(_list(state.get("cycles")))))
    return 0


def command_report(args):
    root = Path(args.root).resolve()
    try: state = load_state(root)
    except Exception as e: print("ERROR: "+str(e), file=sys.stderr); return 2
    errors, warnings = validate_state(state, final=False, root=root)
    sp = root / ".spiral"; sp.mkdir(parents=True, exist_ok=True)
    hp = root / "SPIRAL_REPORT.html"; mp = sp / "STATUS.md"
    with hp.open("w", encoding="utf-8", newline="\n") as f: f.write(render_html(state))
    with mp.open("w", encoding="utf-8", newline="\n") as f: f.write(render_md(state))
    print("[OK] wrote", hp); print("[OK] wrote", mp)
    for e in errors[:12]: print("[WARN] "+e)
    if len(errors)>12: print("[WARN] ... plus %d more validation errors" % (len(errors)-12))
    if errors:
        print("REPORT WRITTEN AS DRAFT: %d validation error(s) remain; fix them and run validate --final." % len(errors)); return 1
    return 0


def command_trace(args):
    root = Path(args.root).resolve()
    try: state = load_state(root)
    except Exception as e: print("ERROR: "+str(e), file=sys.stderr); return 2
    checks = {c.get("id"): c for c in _list(state.get("checks")) if isinstance(c, dict)}
    print("%-12s %-3s %-8s %-10s %s" % ("REQ", "PRI", "STATUS", "EVIDENCE", "TITLE"))
    for r in _list(state.get("requirements")):
        if not isinstance(r, dict): continue
        vids = _texts(r.get("verification_ids")); ok = bool(vids) and all(checks.get(x, {}).get("status") == "pass" for x in vids)
        print("%-12s %-3s %-8s %-10s %s [%s]" % (r.get("id", ""), r.get("priority", ""), r.get("status", ""), "ok" if ok else "MISSING", r.get("title", ""), ", ".join(vids)))
    print("\nINVARIANTS")
    for i in _list(state.get("invariants")):
        if isinstance(i, dict):
            vids = _texts(i.get("verification_ids")); ok = bool(vids) and all(checks.get(x, {}).get("status") == "pass" for x in vids)
            print("%-10s %-6s %-8s %s [%s]" % (i.get("id", ""), i.get("severity", ""), "ok" if ok else "MISSING", i.get("statement", ""), ", ".join(vids)))
    return 0


def build_parser():
    p = argparse.ArgumentParser(description="Spiral Dev v2 engineering ledger / executable evidence / report")
    sub = p.add_subparsers(dest="command")
    pi = sub.add_parser("init", help="创建 v2 空台账"); pi.add_argument("--root", default="."); pi.add_argument("--name", required=True); pi.add_argument("--goal", required=True); pi.add_argument("--force", action="store_true"); pi.set_defaults(func=command_init)
    pc = sub.add_parser("run-check", help="实际执行检查并把 stdout/退出码/哈希写入 .spiral/evidence 与 state"); pc.add_argument("--root", default="."); pc.add_argument("--id", required=True); pc.add_argument("--name", default=""); pc.add_argument("--kind", default="automated_test"); pc.add_argument("--covers", required=True, help="REQ-001,INV-001,..."); pc.add_argument("--cmd", required=True, help="完整命令字符串，在项目根目录执行"); pc.add_argument("--timeout", type=int, default=900); pc.set_defaults(func=command_run_check)
    pv = sub.add_parser("validate", help="结构校验或最终工程闸门（核对证据哈希/覆盖）"); pv.add_argument("--root", default="."); pv.add_argument("--final", action="store_true"); pv.set_defaults(func=command_validate)
    pr = sub.add_parser("report", help="从台账生成人类可读 HTML/MD 报告"); pr.add_argument("--root", default="."); pr.set_defaults(func=command_report)
    pt = sub.add_parser("trace", help="打印需求/不变量→证据矩阵"); pt.add_argument("--root", default="."); pt.set_defaults(func=command_trace)
    return p


def main(argv=None):
    parser = build_parser(); args = parser.parse_args(argv)
    if not getattr(args, "func", None): parser.print_help(); return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
