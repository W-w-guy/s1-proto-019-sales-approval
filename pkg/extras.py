# -*- coding: utf-8 -*-
"""附加交付物：index.html + 16 张画板截图 + INTERACTION.md + VERIFICATION_MATRIX.md。"""
import os

import engine as E
import matrix as MX
import page as P
from kitlib import shot as S
from kitlib import tables as T

JOBS = [
    ("list_pending",  "01_list_pending.png",            1440, 900),
    ("tier1",         "02_tier1_supervisor.png",        1440, 1650),
    ("tier2",         "03_tier2_director.png",          1440, 1650),
    ("tier3",         "04_tier3_gm.png",                1440, 1650),
    ("reject_empty",  "05_reject_empty_disabled.png",   1440, 1300),
    ("reject_filled", "06_reject_filled_enabled.png",   1440, 1300),
    ("version_diff",  "07_version_diff.png",            1440, 1000),
    ("overdue",       "08_overdue.png",                 1440, 900),
    ("empty",         "09_empty.png",                   1440, 500),
    ("conflict",      "10_conflict.png",                1440, 400),
    ("submit_fail",   "11_submit_fail.png",             1440, 400),
    ("loading",       "12_loading.png",                 1440, 500),
    ("error",         "13_error.png",                   1440, 400),
    ("list_mine",     "14_list_mine.png",               1440, 700),
    ("list_done",     "15_list_done.png",               1440, 700),
    ("effective",     "16_effective.png",               1440, 700),
]


def write_extras(docs):
    out = []
    index = os.path.join(docs, "index.html")
    with open(index, "w", encoding="utf-8", newline="\n") as f:
        f.write(P.build("list_pending"))
    out.append(index)

    shotdir = os.path.join(docs, "shots")
    os.makedirs(shotdir, exist_ok=True)
    tmpdir = os.path.join(docs, "_frames")
    os.makedirs(tmpdir, exist_ok=True)
    jobs = []
    for frame, png, w, h in JOBS:
        fp = os.path.join(tmpdir, "f_%s.html" % frame)
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(P.build(frame))
        jobs.append((fp, png, w, h))
    if os.environ.get("AGENT_SKIP_SHOTS") == "1":
        print("SHOTS skipped by AGENT_SKIP_SHOTS=1")
    else:
        res = S.shoot_many(jobs, shotdir)
        print("SHOTS %d/%d 成功" % (sum(1 for _, ok, _ in res if ok), len(res)))

    out.append(T.write_text(os.path.join(docs, "INTERACTION.md"), _interaction()))
    out.append(T.write_text(os.path.join(docs, "VERIFICATION_MATRIX.md"), _matrix()))
    return out


def _interaction():
    L = ["# SL-APPROVAL 报价审批 · 交互说明与口径", "",
         "> 原型为单文件静态 HTML：`docs/index.html`，断网双击即可打开，**零外链**。",
         "> 流程条、报价摘要、超权限明细、版本对比表的全部文案与数值**已由服务端渲染进 HTML**，",
         "> 不依赖 JS 执行成功；JS 只负责标签页切换与驳回按钮的启用条件。", "",
         "## 一、审批流程条（4 节点，顺序固定）", "",
         "| 序号 | 节点 | 何时成为当前节点 |", "| --- | --- | --- |",
         "| 1 | 发起人 | 提交后即为已完成 |",
         "| 2 | 招商主管 | 超出幅度 ≤ 5 个百分点时，审批终点停在这里 |",
         "| 3 | 运营总监 | 超出幅度 5–10 个百分点时，审批终点停在这里 |",
         "| 4 | 总经理 | 超出幅度 > 10 个百分点时，审批终点停在这里 |", "",
         "> 「当前节点」之后的所有节点显示为**跳过**（虚线 + 删除线），",
         "> 因此三档画板里被跳过的节点数分别是 2 / 1 / 0 —— 三张画板肉眼即可区分。", "",
         "## 二、3 档阈值与边界口径（虚构值）", "",
         "| 档位 | 超出幅度 | 审批终点 |", "| --- | --- | --- |"]
    for tid, desc, end, idx in E.TIER_TABLE:
        L.append("| %s | %s | %s（第 %d 个节点） |" % (tid, desc, end, idx + 1))
    L += ["", "> 边界左开右闭，硬编码进断言：",
          "> - `x <= 0` → 权限内，**无需审批**（不发起流程）",
          "> - `0 < x <= 5` → 招商主管（5.0 判第 1 档，5.01 判第 2 档）",
          "> - `5 < x <= 10` → 运营总监（10.0 判第 2 档，10.01 判第 3 档）",
          "> - `x > 10` → 总经理",
          ">",
          "> 边界值必须可区分，否则「<= 改成 <」这类错误无法被任何断言抓到。", "",
          "## 三、超权限明细的四个要素", "",
          "| 要素 | 含义 | 本单取值 |", "| --- | --- | --- |",
          "| 哪一行 | 具体费用项（L1 基础租金 / L2 物业费 / L3 装修补贴 / L4 车位使用费） | 三张报价均为 4 行全超 |",
          "| 申请折扣 | 该行申请的成交折扣率 | T1 11.0%% / T2 15.5%% / T3 20.5%% |",
          "| 发起人权限上限 | 发起人自身可批的上限 | %.1f%% |" % E.PERMISSION_CAP_PP,
          "| 所需审批层级 | 按超出幅度算出的终点节点 | 主管 / 总监 / 总经理 |", "",
          "## 四、驳回原因必填（AC2）", "",
          "| 输入 | 能否提交 | 说明 |", "| --- | --- | --- |",
          "| 空字符串 `\"\"` | 否（按钮禁用） | 未填写 |",
          "| 只有空白 `\"   \"` | 否（按钮禁用） | 空白不算填写 |",
          "| 任意非空白字符 | 是（按钮启用） | 例如「折扣超出权限，请重新报价」 |", "",
          "> 判定函数 `can_submit_reject(reason)` 与页面上的 JS 判定 `canSubmitReason()`",
          "> 语义一致（去掉首尾空白后长度 ≥ 1）。**同意操作不要求填写原因** —— 这是",
          "> 「一刀切全禁用」的判别点：如果只测「空原因不能提交」，把同意也禁用同样能通过。", "",
          "## 五、48 小时超时口径（AC4）", "",
          "> 严格大于 48.0 小时才显示超时标记。**恰好 48.00 小时不标**。", "",
          "| 审批 | 等待时长 | 是否超时 |", "| --- | --- | --- |"]
    for a in E.APPROVALS:
        if a["tab"] == "pending":
            L.append("| %s | %.2f h | %s |" % (a["aid"], a["hours"],
                                               "是" if E.is_overdue(a["hours"]) else "否"))
    L += ["", "> 超时行同时显示「%s」与「%s」两段文案。" % (E.OVERDUE_TEXT, E.NOTIFIED_TEXT), "",
          "## 六、版本对比（AC3）", "",
          "> V1 为被驳回的原版本，V2 为修改后重提的版本。**只高亮发生变化的字段**。", "",
          "| 字段 | V1 | V2 | 是否变化 |", "| --- | --- | --- | --- |"]
    for fid, grp, name, a, b in E.version_fields():
        L.append("| %s | %s | %s | %s |" % (name, a, b, "**变化**" if a != b else "未变"))
    L += ["", "> 本单变化字段共 %d 个：%s。" % (len(E.changed_fields()),
                                          "、".join(E.changed_fields())),
          "> 特意让 **L4 车位使用费的成交价保持 10.0%% 不变** —— 如果实现「把整列都高亮」，",
          "> L4 会被误标，断言 V13/V14 立刻变红。这是区分真实现与假实现的关键判别点。", "",
          "## 七、五种状态与文案", "",
          "| 状态 | 文案 | 画板 |", "| --- | --- | --- |",
          "| 无待审批空态 | %s | 09_empty.png |" % E.STATE_TEXT["empty"],
          "| 已被他人处理冲突 | %s | 10_conflict.png |" % E.CONFLICT_TEXT,
          "| 提交失败 | %s | 11_submit_fail.png |" % E.SUBMIT_FAIL_TEXT,
          "| 加载 | 骨架屏 | 12_loading.png |",
          "| 报错 | 接口 500 + 重试 | 13_error.png |", "",
          "## 八、画板清单（%d 帧）" % len(JOBS), "",
          "| 序号 | 文件 | 尺寸 | 内容 |", "| --- | --- | --- | --- |"]
    L += ["| %d | `shots/%s` | %d×%d | %s |" % (i + 1, png, w, h, P.FRAME_TITLE[fr])
          for i, (fr, png, w, h) in enumerate(JOBS)]
    L += ["", "## 九、本原型不实现的部分（如实说明）", "",
          "- 数据为虚构静态数据，不含真实接口；加载/报错/冲突是画板，非真实异步流程；",
          "- 转交与加签只渲染按钮，未实现弹窗（本单工单只要求「操作」可见）；",
          "- 导出 PDF 只渲染入口按钮，PDF 生成由后续工单实现；",
          "- 审批权限的角色体系用固定二人示例（发起人 / 审批人），未接 IAM 工单。", "",
          "## 十、截图生成方式（可复核）", "",
          "```",
          "msedge --headless --screenshot=shots/02_tier1_supervisor.png \\",
          "       --window-size=1440,1650 file:///.../docs/_frames/f_tier1.html",
          "```", "",
          "> Windows 侧用 Edge 无头渲染，已实测成功；Ubuntu 侧 Firefox 为 snap 包无法无头截图，",
          "> 故 Ubuntu 侧以「HTML 结构断言 + 与 Windows 逐字节一致」复核。", ""]
    return L


def _matrix():
    L = ["# 验收判据表（VERIFICATION MATRIX）", "",
         "> 本文件回答一个问题：**买家拿到这个包，怎么判定它合格？**",
         "> 不含「我做了什么」的叙述，只有可执行的判据与阈值。", "",
         "## 一、正向判据：每条 AC 对应哪几条断言、阈值是多少", "",
         "| AC | 断言编号 | 判据内容 | 通过阈值 |", "| --- | --- | --- | --- |"]
    for ac, ids, how, thr in MX.RULE:
        L.append("| %s | %s | %s | %s |" % (ac, " / ".join(ids), how, thr))
    L += ["", "## 二、结构判据（工单【本单范围】逐条，不属五条 AC 但仍需通过）", "",
          "| 组 | 断言编号 | 判据内容 | 通过阈值 |", "| --- | --- | --- | --- |"]
    for ac, ids, how, thr in MX.STRUCT_RULE:
        L.append("| %s | %s | %s | %s |" % (ac, " / ".join(ids), how, thr))
    L += ["", "## 三、反向判据：刻意注入了哪些缺陷、每一处都必须被抓", "",
          "> `python tools/inject.py` 会往交付件的临时副本里注入下面每一处缺陷，",
          "> 并要求 `tools/verify.py` **必须变红**。若某处注入未被抓到，说明对应判据",
          "> 对该类缺陷没有判别力，属于**判据本身的缺陷**，与交付件缺陷同等严重。", "",
          "| 编号 | 归属 | 注入的缺陷 | 改动文件 |", "| --- | --- | --- | --- |"]
    for iid, ac, desc, rel, _o, _n in MX.INJECT:
        L.append("| %s | %s | %s | `%s` |" % (iid, ac, desc, rel))
    L += ["", "## 四、验收阈值（三项必须同时满足）", "",
          "| 项 | 阈值 |", "| --- | --- |"]
    for k, v in MX.THRESHOLDS:
        L.append("| %s | %s |" % (k, v))
    L += ["", "## 五、不通过怎么办（避免验收当天扯皮）", "",
          "| 情形 | 处置 |", "| --- | --- |"]
    for k, v in MX.HANDLING:
        L.append("| %s | %s |" % (k, v))
    L += ["", "## 六、可独立验收 vs 须集成后验收", "",
          "> 本单工单写明「由核心团队统一验收、集成」，且【依赖】列为 S1-RULE（规则模板）。",
          "> 因此必须把验收边界写清，而不是含糊带过。", "",
          "| 分类 | 内容 |", "| --- | --- |"]
    for k, v in MX.SPLIT:
        L.append("| %s | %s |" % (k, v))
    L += ["", "## 七、一条命令复验", "", "```",
          "python tools/verify.py     # 正向判据 %d 条，必须 %d/%d PASS、0 FAIL、0 SKIP"
          % (MX.N_VERIFY, MX.N_VERIFY, MX.N_VERIFY),
          "python tools/inject.py     # 反向判据 %d 处，必须 %d/%d 全部被抓"
          % (len(MX.INJECT), len(MX.INJECT), len(MX.INJECT)),
          "python -m pytest tests -v  # 期望值与引擎重算逐字段比对",
          "```", "",
          "> 三项都不需要任何第三方服务、不需要联网；在空机器上解压即跑。", ""]
    return L
