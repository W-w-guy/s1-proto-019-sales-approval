# -*- coding: utf-8 -*-
"""逐例 Markdown 渲染：超权限明细逐行说明 + 三档阈值口径。"""
import engine as E


def md_head():
    L = ["# SL-APPROVAL 报价审批：分档阈值与超权限明细", "",
         "> 本文件由 `python tools/gen.py` 从 `pkg/engine.py` 生成，**不是手写**。",
         "> 全部企业、空间、人员、金额、时间均为**虚构**测试数据。", "",
         "## 一、审批流程条（4 节点，顺序固定）", "",
         "| 序号 | 节点 |", "| --- | --- |"]
    for i, n in enumerate(E.NODES):
        L.append("| %d | %s |" % (i + 1, n))
    L += ["", "## 二、3 档阈值（虚构值，含边界口径）", "",
          "| 档位 | 超出幅度 | 审批终点 | 终点节点序号 |", "| --- | --- | --- | --- |"]
    for tid, desc, end, idx in E.TIER_TABLE:
        L.append("| %s | %s | %s | 第 %d 个节点 |" % (tid, desc, end, idx + 1))
    L += ["", "> 边界口径（左开右闭，硬编码进断言）：",
          "> - 超出 `x <= 0` → 权限内，**无需审批**（不发起）",
          "> - `0 < x <= 5` → 停在招商主管",
          "> - `5 < x <= 10` → 停在运营总监",
          "> - `x > 10` → 停在总经理",
          ">",
          "> 因此 x = 5.0 判 T1、x = 5.01 判 T2；x = 10.0 判 T2、x = 10.01 判 T3。", "",
          "## 三、发起人权限上限", "",
          "| 项 | 值 |", "| --- | --- |",
          "| 发起人 | %s |" % E.PEOPLE[E.INITIATOR],
          "| 整体折扣权限上限 | %.1f%% |" % E.PERMISSION_CAP_PP,
          "| 审批人 | %s（不可为发起人本人） |" % E.PEOPLE[E.APPROVER_OF[E.INITIATOR]], "",
          "## 四、三张报价的超权限明细（逐行）", ""]
    L += ["| 行 | 报价 | 档位 | 费用项 | 申请折扣 | 权限上限 | 超出 | 所需审批层级 |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for c in E.CASES:
        L.append("| %s | %s | %s | %s | %.1f%% | %.1f%% | %.2f pp | %s |"
                 % (c["id"], c["qid"], c["tier"], c["line"], c["applied"], c["cap"],
                    c["excess"], c["lvl"]))
    L += ["", "## 五、48 小时超时判定", "",
          "> 严格大于 48.0 小时才算超时；**恰好 48.0 小时不算**（边界必须可区分）。",
          "> 超时的行显示「%s」并提示「%s」。" % (E.OVERDUE_TEXT, E.NOTIFIED_TEXT), "",
          "| 审批 | 等待时长（小时） | 是否超时 |", "| --- | --- | --- |"]
    for a in E.APPROVALS:
        L.append("| %s | %.2f | %s |" % (a["aid"], a["hours"],
                                          "是" if E.is_overdue(a["hours"]) else "否"))
    L += ["", "## 六、版本对比：V1 与 V2 的变化字段", "",
          "| 字段 | 分组 | V1 | V2 | 是否变化 |", "| --- | --- | --- | --- | --- |"]
    for fid, grp, name, a, b in E.version_fields():
        L.append("| %s | %s | %s | %s | %s |"
                 % (name, grp, a, b, "**变化**" if a != b else "未变"))
    L += ["", "> V1 为被驳回的原版本，V2 为修改后重提的版本。",
          "> 变化字段共 %d 个：%s。" % (len(E.changed_fields()), "、".join(E.changed_fields())),
          "> 未变字段**不得**高亮——这是「全高亮」这一类假实现的判别点。", ""]
    return L


def md_section(c):
    return ["### %s" % c["id"], "",
            "| 项 | 值 |", "| --- | --- |",
            "| 报价 | %s |" % c["qid"],
            "| 档位 | %s |" % c["tier"],
            "| 费用项 | %s |" % c["line"],
            "| 申请折扣 | %.1f%% |" % c["applied"],
            "| 权限上限 | %.1f%% |" % c["cap"],
            "| 超出 | %.2f pp |" % c["excess"],
            "| 所需审批层级 | %s |" % c["lvl"],
            ""]
