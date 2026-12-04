# -*- coding: utf-8 -*-
"""SL-APPROVAL 报价审批原型 —— 虚构数据层（本单唯一真相源）。

工单点名的每条规则都硬编码在此，断言里再硬编码一遍（防自洽）：
  · 审批流程条 4 节点：发起人 → 招商主管 → 运营总监 → 总经理
  · 3 档阈值（虚构值）：超出 0–5 个百分点到主管、5–10 到总监、10 以上到总经理
  · 审批人不能是发起人本人
  · 审批通过后报价单状态变「已生效」且可导出 PDF
  · 超过 48 小时未处理 → 超时标记 + 提示已通知上级
  · 驳回必须填原因，未填无法提交
"""

# ── 流程条 4 节点（工单原文顺序，逐字） ─────────────────────
NODES = ["发起人", "招商主管", "运营总监", "总经理"]
NODE_KEYS = ["initiator", "supervisor", "director", "gm"]

# ── 3 档阈值：超出幅度（百分点）→ 走到哪一级 ───────────────
# 工单原文：「超出 0–5 个百分点到主管、5–10 到总监、10 以上到总经理」
# 边界口径（INTERACTION.md 与断言都按此，硬编码两次）：
#   x <= 0        → 权限内，无需审批（不发起）
#   0 < x <= 5    → 招商主管（停在第 2 节点）
#   5 < x <= 10   → 运营总监（停在第 3 节点）
#   x > 10        → 总经理（停在第 4 节点）
TIER_TABLE = [
    ("T1", "超出 0–5 个百分点", "招商主管", 1),
    ("T2", "超出 5–10 个百分点", "运营总监", 2),
    ("T3", "超出 10 个百分点以上", "总经理", 3),
]
TIERS = [t[0] for t in TIER_TABLE]


def tier_of(excess_pp):
    """超出幅度（百分点，float）→ (档位 id, 审批终点节点名, 终点节点下标)。"""
    if excess_pp <= 0:
        return ("T0", "权限内", 0)
    if excess_pp <= 5:
        return ("T1", "招商主管", 1)
    if excess_pp <= 10:
        return ("T2", "运营总监", 2)
    return ("T3", "总经理", 3)


# ── 人员（虚构） ────────────────────────────────────────────
PEOPLE = {
    "U01": "招商顾问 C",
    "U02": "招商主管 王",
    "U03": "运营总监 李",
    "U04": "总经理 张",
    "U05": "招商顾问 D",
}
INITIATOR = "U01"          # 本单示例的发起人
APPROVER_OF = {"U01": "U02", "U05": "U02"}   # 发起人的直属上级（不可为自己）

# ── 权限上限（%） ───────────────────────────────────────────
PERMISSION_CAP_PP = 8.0    # 发起人权限上限：整体折扣 8%

# ── 金额以「分」存整数 ──────────────────────────────────────
CATALOG_LINES = [
    ("L1", "基础租金", 57600000),
    ("L2", "物业费", 14400000),
    ("L3", "装修补贴", 9600000),
    ("L4", "车位使用费", 4800000),
]
CATALOG_TOTAL = sum(x[2] for x in CATALOG_LINES)

QUOTE_META = {
    "enterprise": "示例甲科技（虚构）",
    "space": "沪东园区 3F · A-01",
    "term": "2026-01-01 ~ 2027-12-31",
}

# ── 三张报价（分别落在三档） ────────────────────────────────
# applied_pp: 每行申请的成交折扣率（%）
QUOTES = [
    dict(qid="Q1", tier="T1", initiator="U01", applied_pp=[11.0, 11.0, 11.0, 11.0],
         note="T1 主管档：超出 3.0 个百分点"),
    dict(qid="Q2", tier="T2", initiator="U01", applied_pp=[15.5, 15.5, 15.5, 15.5],
         note="T2 总监档：超出 7.5 个百分点"),
    dict(qid="Q3", tier="T3", initiator="U01", applied_pp=[20.5, 20.5, 20.5, 20.5],
         note="T3 总经理档：超出 12.5 个百分点"),
]

V1_APPLIED = [10.0, 10.0, 10.0, 10.0]      # 被驳回的 V1
V2_APPLIED = [8.0, 8.0, 6.0, 10.0]         # 修改后重提的 V2（L4 未改，用于抓「全高亮」）


def deal_fen(catalog_fen, pp):
    """成交价 = 目录价 ×(1 − 折扣率)，按分取整（四舍五入到分）。"""
    return int(round(catalog_fen * (1000 - int(round(pp * 10))) / 1000.0))


def quote_lines(applied_pp):
    return [(cid, name, cat, deal_fen(cat, pp), pp)
            for (cid, name, cat), pp in zip(CATALOG_LINES, applied_pp)]


def quote_total(applied_pp):
    return sum(deal_fen(cat, pp) for (_, _, cat), pp in zip(CATALOG_LINES, applied_pp))


def overall_discount_pp(applied_pp):
    """整体折扣率（%）= (1 − 成交总价/目录总价) ×100。"""
    return round((1 - quote_total(applied_pp) / float(CATALOG_TOTAL)) * 100, 2)


def max_excess_pp(applied_pp):
    """超权限明细取「超出最多」的那一行：申请折扣 − 权限上限。"""
    worst = max(applied_pp)
    return round(worst - PERMISSION_CAP_PP, 2)


def overflow_rows(applied_pp):
    """逐行给出 申请折扣 / 权限上限 / 超出 / 所需审批层级，只列超出的行。"""
    out = []
    for (cid, name, cat), pp in zip(CATALOG_LINES, applied_pp):
        ex = round(pp - PERMISSION_CAP_PP, 2)
        if ex > 0:
            t = tier_of(ex)
            out.append((cid, name, pp, PERMISSION_CAP_PP, ex, t[1]))
    return out


def approve_path(excess_pp):
    """返回本题的审批路径：4 节点 + 每节点状态（done / current / todo / skipped）。"""
    _, _, end = tier_of(excess_pp)
    st = []
    for i, n in enumerate(NODES):
        if i == 0:
            st.append((n, "done"))
        elif i < end:
            st.append((n, "done"))
        elif i == end:
            st.append((n, "current"))
        else:
            st.append((n, "skipped"))
    return st


# ── 审批列表：三个标签页 ────────────────────────────────────
# hours_waiting 用于 48 小时超时判定（>48 才算超时，恰好 48 不算）
APPROVALS = [
    dict(aid="A1", qid="Q1", tab="pending", hours=50.5, applicant="U01",
         status="待我审批", tier="T1"),
    dict(aid="A2", qid="Q2", tab="pending", hours=48.0, applicant="U01",
         status="待我审批", tier="T2"),
    dict(aid="A3", qid="Q3", tab="pending", hours=47.9, applicant="U01",
         status="待我审批", tier="T3"),
    dict(aid="A4", qid="Q1", tab="pending", hours=72.25, applicant="U05",
         status="待我审批", tier="T1"),
    dict(aid="A5", qid="Q2", tab="pending", hours=12.0, applicant="U01",
         status="待我审批", tier="T2"),
    dict(aid="B1", qid="Q1", tab="mine", hours=6.0, applicant="U01",
         status="已驳回", tier="T1"),
    dict(aid="B2", qid="Q2", tab="mine", hours=30.0, applicant="U01",
         status="待我审批", tier="T2"),
    dict(aid="C1", qid="Q3", tab="done", hours=96.0, applicant="U05",
         status="已通过", tier="T3"),
    dict(aid="C2", qid="Q1", tab="done", hours=120.0, applicant="U01",
         status="已驳回", tier="T1"),
]
TABS = [("pending", "待我审批"), ("mine", "我发起的"), ("done", "已处理")]

# ── 48 小时超时 ─────────────────────────────────────────────
OVERDUE_HOURS = 48.0
OVERDUE_TEXT = "已超 48 小时未处理"
NOTIFIED_TEXT = "已通知上级"


def is_overdue(hours):
    """严格大于 48 小时才算超时（恰好 48.0 不算，边界必须可区分）。"""
    return hours > OVERDUE_HOURS


def overdue_items(tab="pending"):
    return [a for a in APPROVALS if a["tab"] == tab and is_overdue(a["hours"])]


# ── 版本对比：V1 vs V2，变化字段高亮 ────────────────────────
# 字段三元组：(字段 id, 分组, 显示名, V1 值, V2 值)；值相同则不标变化
def _fmt_fen(x):
    return "{:,}".format(x)


def version_fields():
    l1v1 = quote_lines(V1_APPLIED)
    l1v2 = quote_lines(V2_APPLIED)
    out = [
        ("enterprise", "报价摘要", "企业", QUOTE_META["enterprise"], QUOTE_META["enterprise"]),
        ("space", "报价摘要", "空间", QUOTE_META["space"], QUOTE_META["space"]),
        ("term", "报价摘要", "租期", QUOTE_META["term"], QUOTE_META["term"]),
        ("catalog_total", "报价摘要", "目录总价（分）",
         _fmt_fen(CATALOG_TOTAL), _fmt_fen(CATALOG_TOTAL)),
    ]
    for (cid, name, _cat), a, b in zip(CATALOG_LINES, l1v1, l1v2):
        out.append(("%s_catalog" % cid, "目录价（分）", "%s 目录价" % name,
                    _fmt_fen(a[2]), _fmt_fen(b[2])))
        out.append(("%s_deal" % cid, "成交价（分）", "%s 成交价" % name,
                    _fmt_fen(a[3]), _fmt_fen(b[3])))
    out.append(("deal_total", "报价摘要", "成交总价（分）",
                _fmt_fen(quote_total(V1_APPLIED)), _fmt_fen(quote_total(V2_APPLIED))))
    out.append(("overall_pp", "报价摘要", "整体折扣率（%）",
                "%.2f%%" % overall_discount_pp(V1_APPLIED),
                "%.2f%%" % overall_discount_pp(V2_APPLIED)))
    return out


def changed_fields():
    """变化字段 id 列表（硬编码在断言里的是同一份，但断言不读本函数，读自写常量）。"""
    return [f[0] for f in version_fields() if f[3] != f[4]]


# ── 状态：五种（含 AC5 点名的三种） ─────────────────────────
STATES = ["empty", "conflict", "submit_fail", "loading", "error"]
STATE_TEXT = {
    "empty": "当前没有待你审批的报价",
    "conflict": "该审批已被他人处理",
    "submit_fail": "提交失败",
    "loading": "正在加载审批列表",
    "error": "接口返回 500",
}
CONFLICT_TEXT = "该审批已被他人处理，请刷新后查看最新状态"
SUBMIT_FAIL_TEXT = "提交失败，请重试；若连续失败请联系管理员"
EXPORT_PDF = "导出 PDF"
EFFECTIVE = "已生效"
REJECT_REASON_MIN = 1        # 工单只要求「未填写无法提交」，故 ≥1 个非空字符即可
REJECT_REASON_PLACEHOLDER = "请填写驳回原因（必填）"

# ── CSV：超权限明细（供买家逐行核对） ──────────────────────
CSV_COLS = ["row_id", "quote_id", "tier", "line", "applied_pp", "cap_pp",
            "excess_pp", "approver_level", "expected_tier"]
CASES = []
for q in QUOTES:
    for r in overflow_rows(q["applied_pp"]):
        CASES.append(dict(id="%s-%s" % (q["qid"], r[0]), qid=q["qid"], tier=q["tier"],
                          line=r[1], applied=r[2], cap=r[3], excess=r[4], lvl=r[5]))
CATS = [(q[0], q[3]) for q in [(x["tier"], x["note"], x["qid"], x["note"]) for x in QUOTES]]


def case_id(c):
    return c["id"]


def cats_of(c):
    return [c["tier"]]


def row_of(c):
    return dict(row_id=c["id"], quote_id=c["qid"], tier=c["tier"], line=c["line"],
                applied_pp="%.1f" % c["applied"], cap_pp="%.1f" % c["cap"],
                excess_pp="%.2f" % c["excess"], approver_level=c["lvl"],
                expected_tier=tier_of(c["excess"])[0])


# ── 驳回原因必填（AC2） ─────────────────────────────────────
def can_submit_reject(reason):
    """驳回必须填写原因：去掉首尾空白后长度 >= REJECT_REASON_MIN 才可提交。

    边界（断言里硬编码一遍）：
      ""      -> False
      "   "   -> False（只有空白也算未填）
      "\n\t"  -> False
      "理由"   -> True
    """
    return len((reason or "").strip()) >= REJECT_REASON_MIN
