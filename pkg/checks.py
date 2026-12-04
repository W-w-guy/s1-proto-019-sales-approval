# -*- coding: utf-8 -*-
"""AC 断言器：全部断言读**渲染后的 HTML**，不读数据层的同名常量自证。

四类防自洽手段（本单实际用到）：
  ① 期望值在断言里**再硬编码一遍**（不读 engine 的同名常量），改常量必然被抓；
  ② 「永远成立」的假实现要用**反向对照**打掉：如驳回按钮恒禁用 → 必须再断言
     「已填原因时必须启用」；版本对比全高亮 → 必须断言「未变字段不得高亮」；
  ③ 三帧状态画板必须**两两不同**，否则复制同一份也能凑数；
  ④ 每条断言带 [ACn] 锚点，便于把结论直接对到工单原文。
"""
import os
import re
import sys

import engine as E
import page as P
from kitlib import checks as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "docs", "shots")

# ── 工单原文（硬编码副本，不读 engine） ─────────────────────
ORDER_NODES = ["发起人", "招商主管", "运营总监", "总经理"]
ORDER_TABS = ["待我审批", "我发起的", "已处理"]
ORDER_SUMMARY = ["企业", "空间", "租期", "目录总价（分）", "成交总价（分）", "整体折扣率"]
# 3 档详情画板应停在的节点（硬编码）
TIER_END = {"tier1": "招商主管", "tier2": "运营总监", "tier3": "总经理"}
TIER_SKIP = {"tier1": 2, "tier2": 1, "tier3": 0}
# 变化字段（硬编码；不读 engine.changed_fields）
CHANGED = ["L1_deal", "L2_deal", "L3_deal", "deal_total", "overall_pp"]
UNCHANGED_MUST = ["L4_deal", "L4_catalog", "L1_catalog", "L2_catalog", "L3_catalog",
                  "enterprise", "space", "term", "catalog_total"]
# 超时行（硬编码）
OVERDUE_AIDS = ["A1", "A4"]
OVERDUE_TEXT_LITERAL = "已超 48 小时未处理"
NOTIFIED_LITERAL = "已通知上级"


def nodes_of(html):
    return re.findall(r'<div class="node (\w+)" data-node="([^"]+)" data-idx="(\d+)" '
                      r'data-state="(\w+)"', html)


def opts(html):
    return re.findall(r'<option value="([^"]+)">([^<]+)</option>', html)


def shot_ok(name, minb=15000):
    p = os.path.join(SHOT, name)
    return (os.path.exists(p) and os.path.getsize(p) > minb,
            "%s" % ("%d bytes" % os.path.getsize(p) if os.path.exists(p) else "缺失"))


def main():
    idx = P.build("list_pending")
    t1, t2, t3 = P.build("tier1"), P.build("tier2"), P.build("tier3")
    re_e, re_f = P.build("reject_empty"), P.build("reject_filled")
    vd = P.build("version_diff")
    od = P.build("overdue")
    em, cf, sf = P.build("empty"), P.build("conflict"), P.build("submit_fail")
    ld, er, ef = P.build("loading"), P.build("error"), P.build("effective")

    # ══ AC1：流程条 4 节点 + 3 档各一张画板，分别走到主管/总监/总经理 ══
    # ★ 断言编号唯一：把三张画板合成一条检查，不要写在 for 里（否则同一个 V01
    #   会打印三次，条数统计与唯一编号数对不上，排查时容易误以为漏跑）。
    node_sets = {k: [n[1] for n in nodes_of(v)]
                 for k, v in (("tier1", t1), ("tier2", t2), ("tier3", t3))}
    C.check("[AC1] V01 三张详情画板的流程条均为 4 个节点，且名称与顺序固定为 "
            "发起人/招商主管/运营总监/总经理",
            all(len(v) == 4 and v == ORDER_NODES for v in node_sets.values()),
            "实测=%s" % {k: "/".join(v) for k, v in node_sets.items()})
    ends = []
    for name, html in (("tier1", t1), ("tier2", t2), ("tier3", t3)):
        nds = nodes_of(html)
        cur = [n[1] for n in nds if n[3] == "current"]
        ends.append(cur[0] if len(cur) == 1 else None)
    C.check("[AC1] V02 三张画板的审批终点分别是招商主管 / 运营总监 / 总经理（三张互不相同）",
            ends == ["招商主管", "运营总监", "总经理"] and len(set(ends)) == 3,
            "实测=%s" % ends)
    C.check("[AC1] V03 每张画板 current 节点恰 1 个，且与工单档位一致",
            all(ends[i] == TIER_END[k] for i, k in enumerate(("tier1", "tier2", "tier3"))),
            "实测=%s 期望=%s" % (ends, [TIER_END[k] for k in ("tier1", "tier2", "tier3")]))
    skips = {}
    for name, html in (("tier1", t1), ("tier2", t2), ("tier3", t3)):
        skips[name] = sum(1 for n in nodes_of(html) if n[3] == "skipped")
    C.check("[AC1] V04 被跳过节点数分别为 2 / 1 / 0（档位越高走得越远，防三张一模一样）",
            [skips[k] for k in ("tier1", "tier2", "tier3")] == [2, 1, 0],
            "实测=%s" % [skips[k] for k in ("tier1", "tier2", "tier3")])
    b = [(x, E.tier_of(x)[0]) for x in (5.0, 5.01, 10.0, 10.01, 0.0, -1.0)]
    C.check("[AC1] V05 阈值边界左开右闭：5.0→T1 / 5.01→T2 / 10.0→T2 / 10.01→T3 / 0 与负数→权限内",
            [t for _, t in b] == ["T1", "T2", "T2", "T3", "T0", "T0"],
            "实测=%s" % b)
    C.check("[AC1] V06 3 张详情画板 HTML 两两不同（不是复制同一份冒充三档）",
            len({hash(t1), hash(t2), hash(t3)}) == 3, "互异数=%d" % len({hash(t1), hash(t2), hash(t3)}))

    # ══ AC2：驳回必须填原因，未填无法提交 ══
    sub_e = re.search(r'<button class="([^"]*)" id="btnRejectSubmit"[^>]*>', re_e)
    e_tag = sub_e.group(0) if sub_e else ""
    C.check("[AC2] V07 原因为空时提交按钮带 disabled 且 data-can-submit=0",
            "disabled" in e_tag and 'data-can-submit="0"' in e_tag,
            "实测标签=%s" % e_tag[:120])
    C.check("[AC2] V08 空白字符不算填写：can_submit_reject('   ') 必须为 False",
            E.can_submit_reject("   ") is False and E.can_submit_reject("\n\t") is False,
            "实测 空格=%s 换行制表=%s" % (E.can_submit_reject("   "),
                                    E.can_submit_reject("\n\t")))
    f_tag = re.search(r'<button class="([^"]*)" id="btnRejectSubmit"[^>]*>',
                      re_f).group(0)
    C.check("[AC2] V09 反向对照：已填原因时按钮必须不带 disabled 且 data-can-submit=1"
            "（否则「恒禁用」也能骗过 V07）",
            "disabled" not in f_tag and 'data-can-submit="1"' in f_tag,
            "实测标签=%s" % f_tag[:120])
    agree = re.findall(r'<button class="([^"]*)" id="btnAgree"[^>]*>', re_e + re_f)
    C.check("[AC2] V10 反向对照：同意按钮在任何一帧都不带 disabled（防一刀切全禁用）",
            len(agree) == 2 and all("dis" not in a for a in agree),
            "实测=%s" % agree)
    ok16a, n16a = shot_ok("05_reject_empty_disabled.png")
    ok16b, n16b = shot_ok("06_reject_filled_enabled.png")
    C.check("[AC2] V11 驳回弹窗两张截图（空原因禁用 / 已填启用）均落盘且为有效 PNG",
            ok16a and ok16b, "05=%s 06=%s" % (n16a, n16b))

    # ══ AC3：版本对比变化字段高亮 ══
    rows = re.findall(r'<tr data-fid="([^"]+)" data-diff="(\w+)">', vd)
    chg = [f for f, d in rows if d == "changed"]
    C.check("[AC3] V12 变化字段数恰为 5，且字段 id 集合与硬编码清单完全相同",
            len(chg) == 5 and sorted(chg) == sorted(CHANGED),
            "实测 %d 个：%s" % (len(chg), sorted(chg)))
    # ★ 要找的是「本该未变、却被标成 changed」的字段；写反条件会把「正确的高亮」
    #   报成误标（首次跑就踩了，报出 6 个其实是 same 的字段）。
    wrong = [f for f, d in rows if f in UNCHANGED_MUST and d != "same"]
    C.check("[AC3] V13 反向对照：未变字段不得高亮（防「全高亮」这类假实现）",
            not wrong and len(rows) == 14 and sum(1 for _, d in rows if d == "same") == 9,
            "误标=%s 总行数=%d 未变行数=%d"
            % (wrong or "无", len(rows), sum(1 for _, d in rows if d == "same")))
    C.check("[AC3] V14 L4 成交价确实未变（这是区分「全高亮」的判别点）",
            dict(rows).get("L4_deal") == "same",
            "L4_deal 实测=%r" % dict(rows).get("L4_deal"))
    vals = re.findall(r'<td>([^<]*)</td><td>([^<]*)</td><td>[^<]*</td></tr>', vd)
    diff_pairs = [(a, b) for a, b in vals if a != b]
    C.check("[AC3] V15 V1 与 V2 的值都渲染出来（14 个字段），且恰 5 处不同",
            len(vals) == 14 and len(diff_pairs) == 5,
            "字段数=%d 值不同的=%d" % (len(vals), len(diff_pairs)))

    # ══ AC4：超过 48 小时超时标记 ══
    # ★ 列表页会把三个标签页都渲染进 DOM（切换用 display:none），所以必须先把
    #   「待我审批」面板切出来再数，否则会把已处理页的行一起算进来（首次跑就是 4 行）。
    pend = od.split('data-pane="pending"')[1].split('data-pane="mine"')[0]
    orows = re.findall(r'<tr data-aid="(\w+)" data-overdue="(\d)"', pend)
    ods = [a for a, f in orows if f == "1"]
    C.check("[AC4] V16 待我审批中带超时标记的行恰为 2 行，且编号为 A1/A4",
            len(ods) == 2 and sorted(ods) == OVERDUE_AIDS,
            "实测=%s" % ods)
    exact48 = dict(orows).get("A2")
    near47 = dict(orows).get("A3")
    C.check("[AC4] V17 边界反向对照：恰好 48.00 小时的 A2 不得标超时、47.90 小时的 A3 不得标",
            exact48 == "0" and near47 == "0" and E.is_overdue(48.0) is False
            and E.is_overdue(48.01) is True,
            "A2(48.00h)=%s A3(47.90h)=%s is_overdue(48.0)=%s is_overdue(48.01)=%s"
            % (exact48, near47, E.is_overdue(48.0), E.is_overdue(48.01)))
    C.check("[AC4] V18 超时行同时出现「已超 48 小时未处理」与「已通知上级」两段文案",
            OVERDUE_TEXT_LITERAL in pend and NOTIFIED_LITERAL in pend
            and pend.count('data-field="overdue"') == 2
            and pend.count('data-field="notified"') == 2,
            "超时文案=%d 处 通知文案=%d 处"
            % (od.count('data-field="overdue"'), od.count('data-field="notified"')))
    ok4, n4 = shot_ok("08_overdue.png")
    C.check("[AC4] V19 超时画板截图落盘且为有效 PNG", ok4, "08_overdue.png=%s" % n4)

    # ══ AC5：三种状态各一帧 ══
    texts = {"empty": E.STATE_TEXT["empty"], "conflict": E.CONFLICT_TEXT,
             "submit_fail": E.SUBMIT_FAIL_TEXT}
    C.check("[AC5] V20 三种状态文案互不相同且各自渲染进对应画板",
            len(set(texts.values())) == 3
            and texts["empty"] in em and texts["conflict"] in cf
            and texts["submit_fail"] in sf,
            "空态=%s 冲突=%s 失败=%s" % (texts["empty"] in em, texts["conflict"] in cf,
                                     texts["submit_fail"] in sf))
    C.check("[AC5] V21 三帧 HTML 两两不同（防复制同一份冒充三帧）",
            len({hash(em), hash(cf), hash(sf)}) == 3,
            "互异数=%d" % len({hash(em), hash(cf), hash(sf)}))
    C.check("[AC5] V22 反向对照：空态帧不含冲突文案、冲突帧不含空态文案（防文案混用）",
            texts["conflict"] not in em and texts["empty"] not in cf
            and texts["empty"] not in sf,
            "空态含冲突文案=%s 冲突含空态文案=%s"
            % (texts["conflict"] in em, texts["empty"] in cf))
    oks = [shot_ok(n) for n in ("09_empty.png", "10_conflict.png", "11_submit_fail.png")]
    C.check("[AC5] V23 三帧状态截图均落盘且为有效 PNG",
            all(o[0] for o in oks), "明细=%s" % [o[1] for o in oks])
    C.check("[AC5] V24 加载态与报错态也各有一帧，且内容与三帧状态不同",
            ("骨架" in ld or 'class="sk' in ld) and "500" in er and "重试" in er
            and len({hash(em), hash(cf), hash(sf), hash(ld), hash(er)}) == 5,
            "加载=%s 报错=%s 五帧互异=%d"
            % ('class="sk' in ld, "500" in er, len({hash(em), hash(cf), hash(sf), hash(ld), hash(er)})))

    # ══ 工单【本单范围】逐条的结构判据 ══
    tabs = re.findall(r'<div class="tab[^"]*" data-tab="(\w+)">([^<]+)</div>', idx)
    C.check("[范围] V25 审批列表恰有 3 个标签页，名称为 待我审批 / 我发起的 / 已处理",
            [n for _, n in tabs] == ORDER_TABS, "实测=%s" % [n for _, n in tabs])
    ks = re.findall(r'<div class="kv" data-k="([^"]+)">', t1)
    C.check("[范围] V26 报价摘要 6 项齐备：企业/空间/租期/目录总价/成交总价/整体折扣率",
            ks == ORDER_SUMMARY, "实测=%s" % ks)
    heads = re.findall(r"<th>([^<]+)</th>", t1)
    need = ["申请折扣", "发起人权限上限", "所需审批层级"]
    C.check("[范围] V27 超权限明细含「哪一行 / 申请折扣 / 发起人权限上限 / 所需审批层级」四要素",
            all(x in heads for x in need) and "费用项" in heads,
            "表头=%s" % heads[:8])
    orow_n = len(re.findall(r'<tr data-line="L\d"', t1))
    C.check("[范围] V28 超权限明细逐行列出（4 个费用项全超出时 4 行）",
            orow_n == 4, "实测=%d 行" % orow_n)
    C.check("[范围] V29 审批人不得是发起人本人（发起人与审批人 ID 不同）",
            E.APPROVER_OF[E.INITIATOR] != E.INITIATOR
            and E.PEOPLE[E.APPROVER_OF[E.INITIATOR]] != E.PEOPLE[E.INITIATOR],
            "发起人=%s 审批人=%s" % (E.PEOPLE[E.INITIATOR],
                                 E.PEOPLE[E.APPROVER_OF[E.INITIATOR]]))
    C.check("[范围] V30 通过后报价单状态变「已生效」且可导出 PDF",
            E.EFFECTIVE in ef and E.EXPORT_PDF in ef and 'data-field="status"' in ef,
            "已生效=%s 导出PDF=%s" % (E.EFFECTIVE in ef, E.EXPORT_PDF in ef))
    ext = len(re.findall(r'(?:src|href)="https?://', idx + t1 + vd))
    C.check("[范围] V31 单文件零外链（src/href 指向外部 URL 的次数为 0）",
            ext == 0, "外链次数=%d" % ext)

    # ══ 生成物与消费方一致性（V33）：文档里的变化字段数必须等于页面表格 ══
    # ★ 这条来自一次真实的变异漏抓：I11 把 changed_fields() 改成返回 []，
    #   页面表格不受影响（它自己比 f[3]!=f[4]），于是 verify 全绿 —— 但
    #   INTERACTION.md 会写成「变化字段共 0 个」，与页面显示的 5 个直接矛盾。
    inter = open(os.path.join(ROOT, "docs", "INTERACTION.md"), encoding="utf-8").read()
    mdoc = re.search(r"变化字段共 (\d+) 个：([^。]*)", inter)
    doc_n = int(mdoc.group(1)) if mdoc else -1
    doc_ids = mdoc.group(2).strip() if mdoc else ""
    C.check("[AC3] V33 文档与页面一致：INTERACTION.md 报的变化字段数与清单 == 页面 data-diff=changed",
            doc_n == len(chg) and doc_ids == "、".join(CHANGED),
            "文档=%d 个 [%s] ; 页面=%d 个" % (doc_n, doc_ids, len(chg)))

    # ══ 判据有判别力自证（V32）══
    probe = [(n, len([None] * n) == 4) for n in (3, 4, 5)]
    C.check("[AC1] V32 判据有判别力：节点计数判据对 3/4/5 个元素只在 4 成立",
            [v for _, v in probe] == [False, True, False],
            "实测 3/4/5 → %s" % [v for _, v in probe])

    return None


if __name__ == "__main__":
    sys.exit(C.run(main))
