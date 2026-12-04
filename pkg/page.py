# -*- coding: utf-8 -*-
"""SL-APPROVAL 报价审批 —— 服务端渲染页面，JS 只做交互。

硬约束（#3244 / #2573 教训）：流程条、报价摘要、超权限明细、版本对比、
状态帧的**全部文案与数值必须渲染进 HTML**，JS 只负责「标签页切换 / 弹窗开关 /
按钮启用条件」这类交互。因此断网双击打开、或 jsdom 不跑 JS 时内容仍可读、可断言。
"""
import engine as E
from kitlib import html as H

FRAMES = [
    "list_pending", "list_mine", "list_done",
    "tier1", "tier2", "tier3",
    "reject_empty", "reject_filled", "version_diff", "overdue",
    "empty", "conflict", "submit_fail", "loading", "error", "effective",
]

FRAME_TITLE = {
    "list_pending": "审批列表 · 待我审批（含 48 小时超时标记）",
    "list_mine": "审批列表 · 我发起的",
    "list_done": "审批列表 · 已处理",
    "tier1": "审批详情 · T1 主管档（超出 3.0 pp，流程停在招商主管）",
    "tier2": "审批详情 · T2 总监档（超出 7.5 pp，流程停在运营总监）",
    "tier3": "审批详情 · T3 总经理档（超出 12.5 pp，流程停在总经理）",
    "reject_empty": "驳回弹窗：原因为空 → 提交按钮禁用（AC2）",
    "reject_filled": "驳回弹窗：已填原因 → 提交按钮启用（AC2 反向对照）",
    "version_diff": "版本对比：V1 与 V2，5 个变化字段高亮、其余不高亮（AC3）",
    "overdue": "超时：等待 >48h 的审批显示超时标记并提示已通知上级（AC4）",
    "empty": "空态：当前没有待你审批的报价（AC5）",
    "conflict": "冲突：该审批已被他人处理（AC5）",
    "submit_fail": "提交失败（AC5）",
    "loading": "加载态：骨架屏",
    "error": "报错态：接口 500 含重试",
    "effective": "通过后：报价单状态变「已生效」并可导出 PDF",
}

EXTRA_CSS = """
.wrap{max-width:1240px;margin:0 auto;padding:20px 24px 48px}
h1{font-size:20px;margin:0 0 4px} .sub{color:#94a3b8;font-size:12px;margin-bottom:14px}
.tabs{display:flex;gap:8px;margin:6px 0 14px}
.tab{background:#1e293b;border:1px solid #334155;border-radius:8px 8px 0 0;
padding:7px 16px;font-size:13px;cursor:pointer}
.tab.on{background:#2563eb;border-color:#2563eb;color:#fff}
.flow{display:flex;align-items:center;gap:0;margin:6px 0 4px;flex-wrap:wrap}
.node{display:flex;flex-direction:column;align-items:center;min-width:104px}
.node .dot{width:26px;height:26px;border-radius:50%;background:#334155;color:#94a3b8;
display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:600}
.node.done .dot{background:#16a34a;color:#fff}
.node.current .dot{background:#2563eb;color:#fff;box-shadow:0 0 0 4px #2563eb44}
.node.skipped .dot{background:#1e293b;color:#475569;border:1px dashed #475569}
.node .lb{font-size:12px;margin-top:4px}
.node.current .lb{color:#60a5fa;font-weight:700}
.node.skipped .lb{color:#64748b;text-decoration:line-through}
.link{height:2px;width:46px;background:#334155;margin-bottom:18px}
.link.done{background:#16a34a}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.kv{background:#1e293b;border:1px solid #334155;border-radius:10px;padding:12px}
.kv .k{color:#94a3b8;font-size:12px}
.kv .v{font-size:16px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}
.od{background:#7f1d1d55;border:1px solid #7f1d1d;border-radius:6px;padding:2px 8px;
font-size:11px;color:#fca5a5;margin-left:6px}
.ok-t{color:#34d399} .bad-t{color:#f87171}
tr.chg td{background:#78350f55}
td.mk{font-weight:700;color:#fbbf24}
.modal{position:fixed;inset:0;background:#000a;display:flex;align-items:center;
justify-content:center}
.modal .box{background:#1e293b;border:1px solid #334155;border-radius:12px;
padding:20px;width:520px}
.btn:disabled,.btn.dis{background:#334155;color:#64748b;cursor:not-allowed}
.note{background:#1e293b;border-left:3px solid #2563eb;padding:8px 12px;
font-size:12px;color:#cbd5e1;margin:10px 0;border-radius:0 6px 6px 0}
.sk{background:#1e293b;border-radius:6px;height:44px;margin:8px 0;animation:sk 1.2s infinite}
@keyframes sk{0%,100%{opacity:.35}50%{opacity:.85}}
"""

SCRIPT = """
function canSubmitReason(r){ return (r || '').trim().length >= 1; }
function onReasonInput(el){
  var ok = canSubmitReason(el.value);
  var b = document.getElementById('btnRejectSubmit');
  if(!b) return;
  b.disabled = !ok;
  b.setAttribute('data-can-submit', ok ? '1' : '0');
  if(ok){ b.classList.remove('dis'); } else { b.classList.add('dis'); }
}
document.querySelectorAll('[data-tab]').forEach(function(el){
  el.addEventListener('click', function(){
    document.querySelectorAll('[data-tab]').forEach(function(e){e.classList.remove('on')});
    el.classList.add('on');
    var want = el.getAttribute('data-tab');
    document.querySelectorAll('[data-pane]').forEach(function(p){
      p.style.display = (p.getAttribute('data-pane') === want) ? '' : 'none';
    });
  });
});
"""


def _fen(x):
    return "{:,}".format(x)


def _flow(excess_pp):
    path = E.approve_path(excess_pp)
    L = ['<div class="flow">']
    for i, (name, st) in enumerate(path):
        if i:
            prev = path[i - 1][1]
            L.append('<div class="link %s"></div>'
                     % ("done" if prev == "done" and st in ("done", "current") else ""))
        L.append('<div class="node %s" data-node="%s" data-idx="%d" data-state="%s">'
                 '<div class="dot">%s</div><div class="lb">%s</div></div>'
                 % (st, H.esc(name), i, st,
                    "✓" if st == "done" else ("●" if st == "current" else "—"),
                    H.esc(name)))
    L.append("</div>")
    end = [n for n, s in path if s == "current"]
    L.append('<div class="note" data-field="flow-end">审批终点：<b>%s</b>'
             "（共 %d 个节点，按超出幅度 0–5 到主管、5–10 到总监、10 以上到总经理）</div>"
             % (H.esc(end[0] if end else "—"), len(E.NODES)))
    return "\n".join(L)


def _summary(pp):
    rows = [("企业", E.QUOTE_META["enterprise"]),
            ("空间", E.QUOTE_META["space"]),
            ("租期", E.QUOTE_META["term"]),
            ("目录总价（分）", _fen(E.CATALOG_TOTAL)),
            ("成交总价（分）", _fen(E.quote_total(pp))),
            ("整体折扣率", "%.2f%%" % E.overall_discount_pp(pp))]
    L = ['<div class="sec"><h2>报价摘要</h2><div class="grid3">']
    for k, v in rows:
        L.append('<div class="kv" data-k="%s"><div class="k">%s</div>'
                 '<div class="v" data-field="%s">%s</div></div>'
                 % (H.esc(k), H.esc(k), H.esc(k), H.esc(v)))
    L.append("</div></div>")
    return "\n".join(L)


def _overflow(pp):
    rows = E.overflow_rows(pp)
    L = ['<div class="sec"><h2>超权限明细（哪一行 / 申请折扣 / 发起人权限上限 / 所需审批层级）</h2>']
    L.append('<table class="tbl" id="tblOverflow"><thead><tr><th>行</th><th>费用项</th>'
             "<th>申请折扣</th><th>发起人权限上限</th><th>超出</th>"
             "<th>所需审批层级</th></tr></thead><tbody>")
    for cid, name, app, cap, ex, lvl in rows:
        L.append('<tr data-line="%s"><td>%s</td><td>%s</td>'
                 "<td>%.1f%%</td><td>%.1f%%</td>"
                 '<td class="bad-t" data-excess="%.2f">%+.2f pp</td>'
                 '<td class="mk" data-level="%s">%s</td></tr>'
                 % (cid, cid, H.esc(name), app, cap, ex, ex, H.esc(lvl), H.esc(lvl)))
    L += ["</tbody></table>"]
    L.append('<div class="note" data-field="max-excess">本单最大超出 %.2f pp，'
             "对应档位 <b>%s</b></div>"
             % (E.max_excess_pp(pp), E.tier_of(E.max_excess_pp(pp))[0]))
    L.append("</div>")
    return "\n".join(L)


def _ops(reason="", frame=""):
    """操作区：同意 / 驳回（须填原因）/ 转交 / 加签。"""
    can = E.can_submit_reject(reason)
    L = ['<div class="sec"><h2>审批意见与操作</h2>']
    L.append('<textarea id="txtOpinion" rows="3" '
             'placeholder="审批意见（选填）">同意，按上述折扣执行。</textarea>')
    L.append('<div class="bar">')
    L.append('<button class="btn" id="btnAgree" data-can-submit="1" '
             'data-need-reason="0">同意</button>')
    L.append('<button class="btn" id="btnReject" data-toggle="reject">驳回</button>')
    L.append('<button class="btn" id="btnTransfer">转交</button>')
    L.append('<button class="btn" id="btnCountersign">加签</button>')
    L.append("</div>")
    if frame in ("reject_empty", "reject_filled"):
        L.append('<div class="modal"><div class="box" id="boxReject">')
        L.append('<div class="card-h">驳回报价审批（原因必填）</div>')
        L.append('<textarea id="txtReason" rows="4" data-field="reason" '
                 'placeholder="%s" oninput="onReasonInput(this)">%s</textarea>'
                 % (H.esc(E.REJECT_REASON_PLACEHOLDER), H.esc(reason)))
        L.append('<div class="bar">'
                 '<button class="btn%s" id="btnRejectSubmit" data-field="reject-submit" '
                 'data-can-submit="%s" data-need-reason="1"%s>提交驳回</button>'
                 '<button class="btn" id="btnRejectCancel">取消</button></div>'
                 % ("" if can else " dis", "1" if can else "0",
                    "" if can else " disabled"))
        L.append('<div class="note" data-field="reason-state">原因长度 %d 字符 → %s'
                 "</div>" % (len(reason), "可提交" if can else "不可提交（按钮禁用）"))
        L.append("</div></div>")
    L.append("</div>")
    return "\n".join(L)


def _list(tab, with_overdue_note=True):
    L = ['<div class="tabs">']
    for key, name in E.TABS:
        L.append('<div class="tab%s" data-tab="%s">%s</div>'
                 % (" on" if key == tab else "", key, H.esc(name)))
    L.append("</div>")
    for key, name in E.TABS:
        items = [a for a in E.APPROVALS if a["tab"] == key]
        L.append('<div data-pane="%s"%s>' % (key, "" if key == tab else ' style="display:none"'))
        L.append('<table class="tbl" id="tbl_%s"><thead><tr><th>审批编号</th><th>报价</th>'
                 "<th>发起人</th><th>档位</th><th>状态</th><th>等待时长</th>"
                 "<th>超时标记</th></tr></thead><tbody>" % key)
        for a in items:
            od = E.is_overdue(a["hours"]) and key == "pending"
            L.append('<tr data-aid="%s" data-overdue="%d"><td>%s</td><td>%s</td>'
                     "<td>%s</td><td>%s</td><td>%s</td><td>%.2f h</td>"
                     % (a["aid"], 1 if od else 0, a["aid"], a["qid"],
                        H.esc(E.PEOPLE[a["applicant"]]), a["tier"], H.esc(a["status"]),
                        a["hours"]))
            if od:
                L.append('<td><span class="od" data-field="overdue">%s</span>'
                         '<span class="od" data-field="notified">%s</span></td></tr>'
                         % (H.esc(E.OVERDUE_TEXT), H.esc(E.NOTIFIED_TEXT)))
            else:
                L.append("<td>—</td></tr>")
        L += ["</tbody></table>"]
        if not items:
            L.append('<div class="empty">%s</div>' % H.esc(E.STATE_TEXT["empty"]))
        L.append("</div>")
    if with_overdue_note:
        L.append('<div class="note" data-field="overdue-rule">超时口径：等待时长严格大于 '
                 "48.0 小时才显示超时标记；恰好 48.0 小时不标。</div>")
    return "\n".join(L)


def _version_diff():
    fields = E.version_fields()
    chg = E.changed_fields()
    L = ['<div class="sec"><h2>版本对比：V1（被驳回）vs V2（修改后重提）</h2>']
    L.append('<div class="note" data-field="diff-rule">变化字段高亮显示；未变化字段不高亮。'
             "本单变化字段 %d 个。</div>" % len(chg))
    L.append('<table class="tbl" id="tblDiff"><thead><tr><th>分组</th><th>字段</th>'
             "<th>V1</th><th>V2</th><th>变化</th></tr></thead><tbody>")
    for fid, grp, name, a, b in fields:
        same = (a == b)
        L.append('<tr data-fid="%s" data-diff="%s"><td>%s</td><td>%s</td>'
                 "<td>%s</td><td>%s</td><td>%s</td></tr>"
                 % (fid, "same" if same else "changed", H.esc(grp), H.esc(name),
                    H.esc(a), H.esc(b), "未变" if same else "**变化**"))
    L += ["</tbody></table>", "</div>"]
    return "\n".join(L)


def _head(title):
    return ('<h1>%s</h1><div class="sub">路径 /sales/approvals · SL-APPROVAL · '
            "全部数据为虚构测试数据</div>" % H.esc(title))


def build(frame):
    if frame not in FRAMES:
        raise ValueError("unknown frame %r" % frame)
    title = FRAME_TITLE[frame]
    L = ['<div class="wrap">', _head(title)]

    if frame in ("list_pending", "list_mine", "list_done"):
        L.append(_list(frame.replace("list_", "")))
    elif frame in ("tier1", "tier2", "tier3"):
        idx = {"tier1": 0, "tier2": 1, "tier3": 2}[frame]
        q = E.QUOTES[idx]
        pp = q["applied_pp"]
        ex = E.max_excess_pp(pp)
        L.append('<div class="note" data-field="quote-tier">报价 %s · %s · 最大超出 %.2f pp'
                 "</div>" % (q["qid"], H.esc(q["note"]), ex))
        L.append(_flow(ex))
        L.append(_summary(pp))
        L.append(_overflow(pp))
        L.append(_ops(frame=frame))
    elif frame in ("reject_empty", "reject_filled"):
        pp = E.V1_APPLIED
        ex = E.max_excess_pp(pp)
        L.append(_flow(ex))
        L.append(_summary(pp))
        L.append(_ops(reason=("" if frame == "reject_empty" else "折扣超出权限，请重新报价"), frame=frame))
    elif frame == "version_diff":
        L.append(_version_diff())
    elif frame == "overdue":
        L.append(_list("pending"))
        L.append('<div class="sec"><h2>超时明细</h2>')
        od = E.overdue_items("pending")
        L.append('<div class="note" data-field="overdue-count">待我审批中共 %d 条超时'
                 "（严格 >48h）：%s</div>"
                 % (len(od), "、".join("%s(%.2fh)" % (a["aid"], a["hours"]) for a in od)))
        L.append("</div>")
    elif frame == "effective":
        L.append('<div class="sec"><h2>审批通过后</h2>')
        L.append('<div class="note" data-field="effective">报价单状态已变为 <b>%s</b>，'
                 '可导出 PDF。</div>' % H.esc(E.EFFECTIVE))
        L.append('<div class="bar"><span class="tag" data-field="status">%s</span>'
                 '<button class="btn" id="btnExport">%s</button></div>'
                 % (H.esc(E.EFFECTIVE), H.esc(E.EXPORT_PDF)))
        L.append(_summary(E.V2_APPLIED))
        L.append("</div>")
    elif frame in ("empty", "conflict", "submit_fail", "loading", "error"):
        if frame == "empty":
            L.append('<div class="sec"><h2>待我审批</h2><div class="empty" '
                     'data-field="empty">%s</div></div>' % H.esc(E.STATE_TEXT["empty"]))
        elif frame == "conflict":
            L.append('<div class="sec"><h2>审批详情</h2><div class="err" '
                     'data-field="conflict">%s</div></div>' % H.esc(E.CONFLICT_TEXT))
        elif frame == "submit_fail":
            L.append('<div class="sec"><h2>提交驳回</h2><div class="err" '
                     'data-field="submit_fail">%s</div></div>' % H.esc(E.SUBMIT_FAIL_TEXT))
        elif frame == "loading":
            L.append('<div class="sec"><h2>加载中</h2>')
            L += ['<div class="sk"></div>'] * 5
            L.append('<div class="load"><i></i></div></div>')
        else:
            L.append('<div class="sec"><h2>加载失败</h2><div class="err" '
                     'data-field="error">接口返回 500 Internal Server Error'
                     '<div class="bar"><button class="btn">重试</button></div></div></div>')

    L.append("</div>")
    return H.page(title, H.BASE_CSS + EXTRA_CSS, "\n".join(L), "{}", SCRIPT)
