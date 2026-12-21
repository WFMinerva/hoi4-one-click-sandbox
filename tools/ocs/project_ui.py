"""Research orders and reversible navigation for the reward ledger."""
from .core import DRAFT, GOT
from .panel import (HUMAN, NORMAL, YES, Row, allof, block, check, either, flag, fx, go, mark,
                    neg, pair, ref, require, scope, seq, setv, unmark)
from .projects import (ALTERNATES, BBA, GROUPS, ICONS, LABELS, MTG, PAYLOADS, REWARDS, SHARED,
                       add, chosen_group, group_of, has_route, letters, reserved, result)

# Filter codes stored in saves. Entries 1..5 match GROUPS.
ALL, RECOMMENDED, TRADEOFF, HISTORY = 0, 6, 7, 8
LIST, QUESTION, CONFIRM, RECORD = 219, 220, 221, 222
BATCH, PICK = 215, 218


def count(name):
    return "[?PRC_OCS_" + name + "|0]"


def positive(key):
    return check(key, 0, ">")


def mode(k):
    return check("filter", k)


def show_list(k):
    return seq(setv("filter", k), setv("list_start", 0), LIST)


def projects(u):
    allow = ref("tracking")
    incomplete = check("projects", "PRC_OCS_eligible_projects", "<")
    active = allof(GOT, allow, incomplete)
    none = u.switch("empty_choices", [
        (positive("held"), "暂无可领取奖励，可查看保留原因|No open choices. Review protected rewards in History."),
        (positive("waiting"), "请先完成对应项目|Finish the relevant projects first.")],
        "全部可选奖励均已领取|All eligible choices claimed.")
    project_state = u.switch("sp_state", [
        (neg(GOT), "缺少 DLC|DLC required"),
        (neg(allow), "已保护|Protected")], "已完成|Done")
    empty = "0 组|0 groups"
    status = u.switch("sp_caption", [(GOT, (
        "项目 " + count("projects") + "/" + count("eligible_projects") + "   已选 " + count("resolved") + "/" + count("eligible_rewards"),
        "Projects " + count("projects") + "/" + count("eligible_projects") + "   Picked " + count("resolved") + "/" + count("eligible_rewards")))])
    reason = u.switch("sp_reason", [
        (neg(GOT), "需要 Götterdämmerung，其他分类仍可使用|Requires Götterdämmerung. Other tabs still work."),
        (neg(allow), "旧档或跟踪中断，保留现有研究进度|Previous progress unknown. Existing work protected.")],
        "已完成全部可用项目|All available projects completed")
    summary = u.switch("sp_overview", [
        (neg(GOT), "当前内容包不支持此页|Project features are unavailable."),
        (neg(allow), "无法确认历史，不接管本国未完成研究|Unverified history. Unfinished research stays untouched."),
        (positive("unavailable"), (count("unavailable") + " 组仅可手选  ·  已保留 " + count("held") + " 组",
                                    count("unavailable") + " individual only. Protected " + count("held")))],
        ("待选 " + count("outstanding") + " 组   尚未解锁 " + count("waiting") + " 组   保留 " + count("held") + " 组",
         "Available " + count("outstanding") + "    Locked " + count("waiting") + "    Protected " + count("held")))
    u.page(4, 4, "特殊科研|Special projects", rows=[
        Row("完成全部项目|Complete eligible projects", "按前置顺序补齐，奖励另选|Respect dependencies. Choose rewards separately.",
            206, DRAFT, "research", active, reason, accent=True, locked_tag=project_state),
        Row("分组完成|Complete by branch", "陆军、海军、空军、核能与火箭|Land, naval, air, nuclear or rockets",
            200, NORMAL, "operation", active, reason, show=GOT, locked_tag=project_state),
        Row("采用推荐路线|Apply recommendations", "仅处理预览中的选项，可先逐项改选|Review or override individual choices first",
            BATCH, count("suggested") + " 组|" + count("suggested") + " groups", "political_address",
            allof(GOT, positive("suggested")), "没有适用的推荐项|No recommendations available", show=GOT, accent=True, locked_tag=empty),
        Row("逐项手选|Choose individually", "按分类挑选、跳过或继续上次选择|Filter, skip or resume an earlier choice",
            PICK, count("outstanding") + " 组|" + count("outstanding") + " groups", "decision",
            allof(GOT, positive("outstanding")), none, show=GOT, locked_tag=empty),
        Row("需要取舍|Trade-offs", "只看不会自动采用的高影响方案|High-impact choices excluded from the batch",
            show_list(TRADEOFF), count("manual") + " 组|" + count("manual") + " groups", "political_discourse",
            allof(GOT, positive("manual")), "目前没有待取舍的奖励|No trade-offs pending", show=GOT, locked_tag=empty),
        Row("已选与保留记录|Choice history", "只读，查看已选路线与保护原因|Review selections and protected rewards",
            show_list(HISTORY), NORMAL, "operation",
            allof(GOT, either(positive("resolved"), positive("held"))), "尚无记录|No records yet", show=GOT, locked_tag="暂无|Empty")],
        caption=status, note=summary, enter=scope(GOT, seq(fx("watch_native"), fx("sp_totals"))))
    research(u)
    menus(u)
    entries(u)
    detail(u)


def research(u):
    details = {
        "land": "含州级要塞群及适用陆军装备|Stronghold networks and available land equipment",
        "air": "含雷达、直升机及喷气式飞机|Radar, helicopters and jet aircraft",
        "naval": "部分潜艇与鱼雷还需要核能和火箭项目|Some submarines require nuclear and rocket projects",
        "rocket": "远程弹道导弹还需要核弹头|Long-range missiles need nuclear warheads",
        "nuclear": "核弹头还需要中程弹道导弹|Warheads need medium-range ballistic missiles",
    }
    rows = []
    for i, g in enumerate(GROUPS[1:], 1):
        progress = count("done_" + g) + "/" + count("total_" + g)
        rows.append(Row(LABELS[i], details[g], 200 + i, progress, ICONS[i],
                        allof(GOT, ref("tracking"), positive("todo_" + g)),
                        "已完成或受保护，原版研究保持原状|Complete or protected. Native research untouched."))
    u.page(200, 4, "分组完成|Research by branch", 4, rows,
           note="右侧为完成数与本局可用项目数|Right column shows completed / eligible projects.",
           enter=fx("sp_totals"))
    warnings = {
        "land": ("包含要塞群科技。适用时生成列车炮。无 NSB 时陆地巡洋舰会提供一件装备并申请一条产线。",
                 "Includes strongholds. May create a railway gun. Without NSB, a land cruiser and production line may be added."),
        "naval": ("冰航母会申请 1 个船坞与 95% 进度产线。意大利袖珍潜艇可能新建产线、退役旧设计。部分潜艇和鱼雷依赖核能、火箭。",
                  "Ice carrier requests 1 dockyard at 95% progress. Italian midget subs can affect production and retire designs. Some projects require nuclear or rocket research."),
        "air": ("包含雷达和喷气机分支，按内容包授予对应航空科技。",
                "Radar and jet research included. Aircraft technology depends on your DLC."),
        "nuclear": ("核弹项目会发核弹并可能写入全球首发记录。首都如符合条件补建普通反应堆，已有或在建不替换。核弹头需要中程弹道导弹。",
                    "May grant a bomb and record the global first. Adds a standard reactor in the capital if eligible. Existing or queued reactors stay. Warheads require medium-range missiles."),
        "rocket": ("远程弹道导弹还需要核弹头。可在核能项目完成后重新补齐。",
                   "Long-range missiles also require nuclear warheads. Return after nuclear research to finish."),
        "all": ("适用时生成列车炮。无 NSB 时陆巡附库存与产线。冰航母申请 1 船坞、95% 进度。意大利袖珍潜艇可能开线并退役旧设计。\n\n核弹项目可能发放核弹及写入全球首发记录。首都尝试补建普通堆，不替换已有或在建反应堆。",
                "May create a railway gun. Without NSB, land cruiser stock and production. Ice carrier requests 1 dockyard at 95%. Italian midget subs may add a line and retire designs.\n\nMay grant a bomb, record the global first and add a capital reactor. Existing or queued reactors stay."),
    }
    for page, i in [(200 + k, k) for k in range(1, 6)] + [(206, 0), (207, 1)]:
        group = GROUPS[i]
        zh, en = pair(LABELS[i])
        title = (zh + "项目", en + " projects")
        warning, english = warnings[group]
        target = count("planned")
        entry = seq(setv("project_group", i), fx("plan_projects"))
        back = 62 if page == 207 else (200 if i else 4)
        tail = "未完成中跳过 " + count("blocked") + " 项，缺前置 " + count("missing_parent") + " 项，其余受保护。"
        skipped = "Skipped " + count("blocked") + " unfinished (" + count("missing_parent") + " missing prerequisites)."
        info = (f"本次计划完成 §Y{target} 项§!，原型奖励另选。\n{tail}\n\n{warning}",
                f"§Y{target} planned.§! Rewards are separate. {skipped}\n\n{english}")
        notice = u.switch("plan_hint_" + str(page), [
            (neg(positive("planned")), "本次没有合格项目，请检查前置或研究状态|Check dependencies or native research. Nothing eligible.")],
            ("§Y原版会逐项弹出完成通知，可按回车关闭。§! 研究不可撤销。",
             "§YOne game popup per project. Enter closes it.§! Permanent."))
        receipt = u.note(201, "§G本次完成 " + count("new_projects") + " 项§!  原型奖励另选|§GCompleted " +
                         count("new_projects") + " projects.§! Choose rewards separately.")
        u.confirm(page, 4, back, title, info,
                  seq(fx("authorize_plan"), 62 if page == 207 else 4, receipt),
                  allof(GOT, ref("tracking"), chosen_group(group), positive("planned")),
                  (f"确认完成 {target} 项", f"Complete {target}"), enter=entry, note=notice)


def menus(u):
    n = count("batch_size")
    report = count("awarded")
    note = u.note(215, f"§G本次采用 {report} 组推荐§!  其余保留手选|§GApplied {report} recommendations.§! Remaining choices are yours.")
    match = ref("batch_matches")
    u.confirm(BATCH, 4, 4, "采用推荐路线|Recommendations", (
        f"§Y本次将采用 {n} 组§!\n\n优先不附带明确惩罚的选项。不会覆盖手选、处理旧档冲突或公开核能成果。\n\n装备加成多数只影响新设计。研究目标耗尽时跳过。\n确认后不能反选，可先逐组查看并改选。",
        f"§YApply {n} recommendations§!\n\nPrefer choices without explicit penalties. Skip previous decisions, conflicts and public nuclear announcements.\n\nMost bonuses apply to new designs. No unused research bonuses. Confirmed choices are permanent."),
        seq(fx("claim_batch"), 4, note), allof(GOT, match), (f"采用 {n} 组", f"Apply {n}"),
        enter=seq(fx("sp_totals"), fx("preview_batch")),
        alternative=Row("逐项查看推荐与改选|Review and override", "", show_list(RECOMMENDED),
                        enabled=allof(GOT, positive("batch_size"))),
        note=u.switch("batch_notice", [(check("receipt", 223),
             "§G已按手选领取该组§!  推荐清单已刷新|§GIndividual choice saved.§! Recommendations updated.")],
             "名单变化后请重新预览，已手选的奖励始终保留|Reopen after changes. Individual choices are preserved."))
    saved = u.switch("saved_title", [(check("saved_question", k), names(k)) for k in REWARDS])
    descriptions = (
        "跨分类浏览，领取后自动查看下一组|All branches. Advance after each choice.",
        "要塞群、陆地巡洋舰与超重型榴弹炮|Strongholds, land cruisers and heavy howitzers",
        "潜艇、水面舰艇与舰队补给|Submarines, surface ships and fleet support",
        "喷气机、直升机、轰炸机与空天母舰|Jets, helicopters, bombers and motherships",
        "同位素分离、反应堆测试与设计|Isotope separation, reactor trials and design",
        "飞行炸弹与弹道导弹制导|Flying bombs and missile guidance")
    rows = [Row("继续待选奖励|Resume saved choice", saved,
                seq(setv("filter", "PRC_OCS_saved_filter"), setv("list_start", 0),
                    setv("question", "PRC_OCS_saved_question"), fx("restore_question")),
                NORMAL, "operation", allof(GOT, flag("resume")), "在奖励详情中点击「稍后继续」即可保留|Use Resume later on a reward to save your place.",
                locked_tag="未暂存|No bookmark")]
    for i, group in enumerate(GROUPS):
        total = count("pick_" + group) if i else count("outstanding")
        text = "所有待选奖励|All pending rewards" if not i else LABELS[i]
        rows.append(Row(text, descriptions[i], show_list(i),
                        total + " 组|" + total + " groups", ICONS[i],
                        allof(GOT, positive("pick_" + group if i else "outstanding")),
                        "本组没有待选奖励|No choices currently available", accent=i == 0,
                        locked_tag="0 组|0 groups"))
    u.page(PICK, 4, "逐项手选|Individual choices", 4, rows, enter=fx("sp_totals"))


def names(eid):
    data = REWARDS[eid]
    return data["zh"][0], data["en"][0]


def which(eid):
    return check("question", eid)


def matches(eid):
    g = GROUPS.index(group_of(eid))
    open_ = ref(f"open_{eid}")
    terms = [require(either(mode(ALL), mode(g)), open_)]
    if REWARDS[eid]["choice"]:
        terms.append(require(mode(RECOMMENDED), ref(f"suggest_{eid}")))
    else:
        terms.append(require(mode(TRADEOFF), open_))
    return either(*terms)


def entries(u):
    # Rebuild on user action only. Five visible entries reference the same
    # array. Stale entries revalidate before both navigation and award.
    build = ["clear_array = PRC_OCS_choices", setv("list_size", 0), setv("found", -1)]
    def append_item(eid, condition):
        return scope(condition, seq(
            scope(which(eid), setv("found", "PRC_OCS_list_size")),
            f"add_to_array = {{ PRC_OCS_choices = {eid} }}", add("list_size")))
    # Group old claims at the front. Otherwise a single claimed route could
    # be buried among dozens of protected rewards in an imported game.
    history = [append_item(eid, allof(ref("allowed_" + r["project"]), ref(f"{state}_{eid}")))
               for state in ("taken", "hold") for eid, r in REWARDS.items()]
    build.extend([scope(mode(HISTORY), seq(*history)),
                  block("else", *(append_item(eid, matches(eid)) for eid in REWARDS))])
    build.append(scope(neg(check("list_start", "PRC_OCS_list_size", "<")), setv("list_start", 0)))
    u.effect("build_choices", scope(allof(HUMAN, GOT), seq(*build)))
    restore = seq(setv("position", "PRC_OCS_found"), setv("list_start", "PRC_OCS_found"),
                  "modulo_variable = { var = PRC_OCS_list_start value = 5 }",
                  "multiply_variable = { PRC_OCS_list_start = -1 }",
                  "add_to_variable = { PRC_OCS_list_start = PRC_OCS_position }",
                  setv("cursor", "PRC_OCS_list_start"), add("cursor", 5), QUESTION)
    u.effect("restore_question", scope(allof(HUMAN, GOT), seq(
        unmark("resume"), fx("build_choices"),
        scope(check("found", -1, ">"), restore),
        block("else", seq(4, setv("receipt", 217))))))
    u.note(217, "此奖励已不在清单中，请重新选择|That entry is no longer available.")
    rows = []
    display = [fx("build_choices"), setv("cursor", "PRC_OCS_list_start")]
    for i in range(5):
        key = f"item_{i}"
        label = u.switch("name_" + key, [(check(key, eid), names(eid)) for eid in REWARDS])
        captions = []
        for eid, r in REWARDS.items():
            is_this = check(key, eid)
            if r["choice"]:
                letter = r["choice"]
                for test, _historical, text in variants(eid, letter):
                    zh, en = (s.split("|")[0] for s in text)
                    captions.append((allof(is_this, ref(f"suggest_{eid}"), test),
                                     (f"建议 {letter.upper()}   {zh}", f"Suggested {letter.upper()}   {en}")))
        read_only = u.switch("decided_" + key,
                     [(allof(check(key, eid), ref(f"taken_{eid}")), "已领取，点击查看路线|Claimed. View route.")
                      for eid in REWARDS], "已保护，点击查看原因|Protected. Review details.")
        describe = u.switch("desc_" + key, [(mode(HISTORY), read_only), *captions],
                            "查看收益与代价，选择后再确认|Compare options before confirming.")
        status = u.switch("tag_" + key, [(mode(HISTORY), "只读|Read only")], "查看|Review")
        display.extend((setv(key, 0), scope(check("cursor", "PRC_OCS_list_size", "<"),
                       setv(key, "PRC_OCS_choices^PRC_OCS_cursor")), add("cursor")))
        rows.append(Row(label, describe, seq(
            setv("position", "PRC_OCS_list_start"), add("position", i),
            setv("question", "PRC_OCS_" + key),
            scope(mode(HISTORY), go(RECORD)), block("else", go(QUESTION))),
            status, "research", GOT, show=positive(key)))
    display.extend((setv("list_from", "PRC_OCS_list_start"), add("list_from"),
                    setv("list_to", "PRC_OCS_cursor"), scope(check("list_to", "PRC_OCS_list_size", ">"),
                    setv("list_to", "PRC_OCS_list_size"))))
    title = u.switch("list_title", [(mode(i), t) for i, t in enumerate((*LABELS,
                     "推荐路线|Recommendations", "需要取舍|Trade-offs", "已选与保留|History"))])
    exit_list = seq(scope(mode(RECOMMENDED), go(BATCH)),
                    scope(either(mode(TRADEOFF), mode(HISTORY)), go(4), "else_if"),
                    block("else", go(PICK)))
    prev = seq(add("list_start", -5), LIST)
    nxt = seq(add("list_start", 5), LIST)
    overview = count("list_from") + " - " + count("list_to") + " / " + count("list_size")
    u.page(LIST, 4, title, exit_list, rows, enter=scope(GOT, seq(*display)),
           caption=u.switch("range", [(positive("list_size"), overview)], "0 / 0"),
           pager=[Row("上一页|Previous", "", prev, enabled=positive("list_start")),
                  Row("刷新|Refresh", "", LIST),
                  Row("下一页|Next", "", nxt, enabled=check("cursor", "PRC_OCS_list_size", "<"))],
           note=u.switch("no_entries", [(neg(positive("list_size")), "暂无可用条目，请返回|No available entries. Go back."),
                      (mode(HISTORY), "已领在前，保留在后。所有记录只供查阅|Claimed first, protected last. Read only.")],
                      "点选一组，确认前可以更改选择|Review one group at a time. Confirm to apply."))
    # After an award the item at the same position is the next entry.
    # Skipping leaves the current item in the list and advances by one.
    u.effect("step_choice", scope(allof(HUMAN, GOT), seq(
        fx("build_choices"),
        scope(check("position", "PRC_OCS_list_size", "<"), seq(
            setv("question", "PRC_OCS_choices^PRC_OCS_position"),
            scope(neg(check("position", "PRC_OCS_cursor", "<")),
                  seq(add("list_start", 5), add("cursor", 5))), QUESTION)),
        block("else", seq(scope(positive("list_size"), go(LIST)), block("else", go(4)),
                          setv("receipt", 218))))))
    u.note(218, "已到清单末尾，跳过的选项仍可手选|End of list. Skipped entries remain available.")


# Non-designer rewards follow different objects and percentages. Remember the
# original branch for historical receipts even if DLC changes on the next load.
LEGACY = {
    "17b": ("折中|可靠性 +5%", "Compromise|Reliability +5%"),
    "19a": ("灵活运用|巡洋潜艇航程 +10%", "Flexible operations|Cruiser submarine range +10%"),
    "31a": ("适应海况|海况惩罚 −20%", "Seakeeping|Weather penalty -20%"),
    "37a": ("低调行动|可见度 −10%，水面探测 +5%，造价 +10%",
            "Stealth|Visibility -10%, detection +5%, cost +10%"),
    "37c": ("强化船体|船体强度 +5%，海况惩罚 −20%，造价 +10%",
            "Strength|HP +5%, weather penalty -20%, cost +10%"),
    "39a": ("航程|航程 +15%，可见度 +5%，造价 +10%", "Range|Range +15%, visibility +5%, cost +10%"),
    "39b": ("可靠性|可靠性 +5%", "Reliability|Reliability +5%"),
    "39c": ("隐匿性|可见度 −15%，航程 −5%，造价 +10%", "Stealth|Visibility -15%, range -5%, cost +10%"),
}
for _k, _delta, _reliability in [(15, 5, 3), (16, 3, 5)]:
    LEGACY[str(_k) + "a"] = (f"优先战斗机|战斗机提速增敏，战术轰炸机性能下降，差值 {_delta}%",
                            f"Fighters first|Fighter gains, tactical bomber losses ({_delta}%)")
    LEGACY[str(_k) + "b"] = (f"折中|两类喷气机可靠性 +{_reliability}%",
                            f"Compromise|Both jet types gain +{_reliability}% reliability")
    LEGACY[str(_k) + "c"] = (f"优先轰炸机|战术轰炸机强化对地与航程，战斗机性能下降 {_delta}%",
                            f"Bombers first|Tactical bomber gains, fighter losses ({_delta}%)")

# The row is a compact synopsis. The next screen always shows the full effect.
SHORT = {
    "23c": ("装甲、防御、突破 +10%，油耗 +15%，造价 +10%", "Armor, DEF, BRK +10%, fuel +15%, cost +10%"),
    "27a": ("研究 +75% × 1，合格闲置陆军科学家另加经验", "Research +75% x1, eligible idle land scientist XP"),
    "38a": ("造价与航程 −10%，可靠性 −5%，可见度 +10%", "Cost/range -10%, reliability -5%, visibility +10%"),
    "46b": ("核生产 +50%，项目 +5%，消费品系数 +10% 持续 365 天",
            "Output +50%, projects +5%, goods +10% for 365d"),
    "47b": ("政治点 +100，执政党支持率 +10%，惠及别国", "+100 PP, +10% popularity. Helps other nations."),
    "70b": ("解锁重水堆，首都符合条件时补建", "Unlock, then build in the capital if eligible."),
}


def variants(eid, letter):
    """Yield (live predicate, historical predicate, bilingual name/benefit)."""
    index = ord(letter) - 96
    token = f"{eid}{letter}"
    if token in LEGACY:
        yield neg(ALTERNATES[eid]), flag(f"legacy_design_{eid}"), LEGACY[token]
    yield YES, YES, tuple(REWARDS[eid][lang][index] for lang in ("zh", "en"))


def explanation(eid, letter, full, legacy):
    token = f"{eid}{letter}"
    if legacy and eid in (15, 16) and letter != "b":
        n = 5 if eid == 15 else 3
        s, t = ("+", "-") if letter == "a" else ("-", "+")
        return (f"喷气战斗机速度与机动 {s}{n}%，造价 {t}{n}%。喷气战术轰炸机对地与航程 {t}{n}%，造价 {s}{n}%。",
                f"Jet fighter speed and agility {s}{n}%, cost {t}{n}%. Jet tactical bomber ground attack and range {t}{n}%, cost {s}{n}%.")
    if token == "46b":
        return ("解锁离心分离法。核生产 +50%，两项核武项目速度 +5%。\n§R生活消费品工厂系数 +10%，持续 365 天。§!",
                "Unlock centrifuges. Nuclear output +50%, two nuclear projects +5% speed.\n§RConsumer goods factor +10% for 365 days.§!")
    if token == "47b":
        return ("政治点 +100，执政党支持率 +10%。\n§R全球公开。§! 符合条件的别国获得反应堆项目进度 +10% 或一次原子研究 +25% 加成。",
                "+100 political power and +10% ruling party popularity.\n§RPublic worldwide.§! Eligible nations gain 10% reactor progress or one +25% atomic research bonus.")
    if token == "70b":
        return ("解锁重水堆科技。首都必须拥有、控制且能容纳，普通、民用和重水堆共用名额，已有或在建不替换。",
                "Unlock heavy-water reactors. Construction requires space and control in the owned capital. All three reactor types share a slot. Existing or queued buildings stay.")
    if token == "47a":
        return ("本 MOD 锁定保密选择，不阻止别国自行公开。", "Keep this choice private. Other nations may still publish.")
    return full


def timing(eid, letter, legacy):
    token = f"{eid}{letter}"
    payload = PAYLOADS["reward_" + token]
    if "instant = yes" in payload:
        return ("对适用装备立即生效，含已有设计。", "Applies immediately, including existing applicable designs.")
    if (eid in (15, 16) and not legacy) or (eid in (26, 27, 28) and letter == "a"):
        return ("适用于尚未完成的对应科技。", "Applies to eligible research still to be completed.")
    if "add_equipment_bonus" in payload and (token != "19a" or legacy):
        if 54 <= eid <= 61:
            return ("按内容包作用于新底盘设计或新整装型号。", "For new chassis designs or equipment models, depending on DLC.")
        return ("适用于新建的相应设计，已有设计不会自动更新。", "Applies to new designs. Existing variants stay unchanged.")
    return ("", "")


def detail(u):
    title = u.switch("question_title", [(which(eid), names(eid)) for eid in REWARDS])
    confirm_info, history = [], []
    options, can_confirm = [], []
    for i, letter in enumerate("abc", 1):
        valid, choices, buttons, brief, tags = [], [], [], [], []
        for eid, reward in REWARDS.items():
            if letter not in letters(eid):
                continue
            token = f"{eid}{letter}"
            match = which(eid)
            valid.append(require(match, ref("may_" + token)))
            choices.append(match)
            if reward["choice"] == letter:
                tags.append((match, "§Y推荐§!|§YSuggested§!"))
            for condition, historical, text in variants(eid, letter):
                current = allof(match, condition)
                names_, desc = zip(*(s.split("|", 1) for s in text))
                route = tuple(letter.upper() + "   " + name for name in names_)
                buttons.append((current, route))
                brief.append((current, SHORT.get(token, desc)))
                prose = explanation(eid, letter, desc, condition != YES)
                when = timing(eid, letter, condition != YES)
                body = tuple(f"§Y{name}§!\n\n{detail}" + ("\n\n" + time if time else "")
                             for name, detail, time in zip(route, prose, when))
                confirm_info.append((allof(current, check("letter", i)), body))
                history.append((allof(match, has_route(eid, letter), historical), body))
        ok = u.trigger(f"can_pick_{i}", either(*valid))
        can_confirm.append(require(check("letter", i), ok))
        why = u.switch(f"option_reason_{i}", [
            (allof(which(47), SHARED), "测试成果已由其他国家公开|These results are already public."),
            (either(*(which(k) for k in (15, 16, 26, 27, 28))),
             "已无适用研究或奖励条件已改变|No eligible research or the reward has changed.")],
            "选项已失效，请返回刷新|Choice no longer available. Refresh the list.")
        options.append(Row(u.switch("pick_" + letter, buttons), u.switch("benefit_" + letter, brief),
                           seq(setv("letter", i), CONFIRM),
                           u.switch("target_" + letter, tags, "预览|Preview"), "research", ok, why,
                           show=either(*choices) if letter == "c" else YES))
    available = either(*(require(which(eid), ref(f"open_{eid}")) for eid in REWARDS))
    save = seq(setv("saved_filter", "PRC_OCS_filter"), setv("saved_question", "PRC_OCS_question"),
               mark("resume"), 4, u.note(219, "§G已保存位置§!  逐项手选 → 继续待选奖励|§GPlace saved.§! Individual choices > Resume saved choice."))
    options.extend([
        Row("先看下一组|Skip for now", "暂时跳过，不领取也不锁定|Leave this reward unclaimed",
            seq(add("position"), fx("step_choice")), "跳过|Skip", "operation", GOT),
        Row("稍后继续|Resume later", "保存这一组的位置，回到特殊科研|Remember this group and return to Projects",
            save, "保存|Save", "decision", allof(GOT, available))])
    u.page(QUESTION, 4, title, LIST, options,
           note=u.switch("pick_hint", [(allof(which(27), neg(ref("research_left_forts"))),
               "无剩余适用研究，只有合格闲置科学家可获经验|Research exhausted. Only eligible scientists can gain XP.")],
               "点选后查看完整说明，确认时才会领取|Select for full details. Confirm to claim."))
    # A saved place expires only when the same reward is claimed or explicitly
    # resumed. Applying a batch cannot grant the saved reward a second time.
    erase = scope(allof(flag("resume"), check("question", "PRC_OCS_saved_question")), unmark("resume"))
    route = seq(scope(mode(RECOMMENDED),
                      seq(scope(positive("suggested"), go(BATCH)), block("else", go(4)))),
                block("else", fx("step_choice")))
    receipt = seq(scope(allof(check("last_award", 70), check("letter", 2), flag("placed_heavy_water")),
                        u.note(221, "§G已解锁重水堆，首都已补建 1 座§!|§GHeavy-water technology and one reactor added.§!")),
                  scope(allof(check("last_award", 70), check("letter", 2)),
                        u.note(222, "§G已获重水科技§!  首都无适用空位，未补建|§GTechnology granted.§! No eligible space in capital."), "else_if"),
                  block("else", u.note(223, "§G已记录本组选择§!  可从特研页查阅|§GChoice recorded.§! Review in project history.")))
    run = seq(setv("last_award", "PRC_OCS_question"), fx("claim_one"), scope(check("awarded", 1), seq(erase, route, receipt)),
              block("else", seq(4, u.note(224, "条件已改变，没有领取奖励|Conditions changed. No reward claimed."))))
    publish = allof(which(47), check("letter", 2))
    recipients, same_recipients = u.freeze_countries("atomic_bonus",
        allof("exists = yes", neg("has_tech = atomic_research")))
    experiments, same_experiments = u.freeze_countries("reactor_progress", allof(
        "exists = yes", "has_tech = atomic_research", neg("is_special_project_completed = sp:sp_nuclear_reactor")))
    approve = either(neg(publish), require(same_recipients, same_experiments))
    u.confirm(CONFIRM, 4, QUESTION, title, u.switch("pick_preview", confirm_info), run,
              allof(GOT, either(*can_confirm), approve), "确认选定|Confirm choice",
              note="确认将锁定本组路线，不能反选|This choice is permanent. Cancel to change it.",
              enter=scope(publish, seq(recipients, experiments)), final_when=publish,
              final_title="公开核反应堆成果|Publish reactor results",
              final="§R全球公开核反应堆成果§!\n\n本国政治点 +100，执政党支持率 +10%。\n\n[?PRC_OCS_reactor_progress_size|0] 国获得反应堆项目进度 +10%。另有 [?PRC_OCS_atomic_bonus_size|0] 国获得一次原子研究 +25% 加成。\n\n选择永久锁定。|§RPublish the reactor results worldwide§!\n\nGain 100 political power and 10% ruling party support.\n\n[?PRC_OCS_reactor_progress_size|0] countries get 10% reactor progress. Another [?PRC_OCS_atomic_bonus_size|0] get one +25% atomic research bonus.\n\nThis choice is permanent.")
    history.extend([
        (either(*(require(which(k), result(k)) for k in REWARDS)),
         "旧档已领取，路线未知。\n\n已有结果完整保留，不再补发。|Claimed in an older save. Route unknown.\n\nThe original outcome is preserved."),
        (either(*(require(which(k), neg(ref(f"clear_{k}"))) for k in REWARDS)),
         "已存在路线科技或结果标志。\n\n保留原有内容，避免重复领取或授予互斥科技。|A route technology or outcome already exists.\n\nPreserved to avoid duplicate or conflicting rewards."),
        (either(*(require(which(k), ref(f"spent_{k}"), flag("from_" + REWARDS[k]["project"]))
                  for k in (15, 16, 26, 27, 28))),
         "对应研究已完成。\n\n没有适用的研究加成或可获经验的闲置科学家，本组暂不发放。|Research complete.\n\nNo applicable research or eligible idle scientist. No reward has been claimed."),
        (either(*(require(which(k), reserved(r["project"])) for k, r in REWARDS.items())),
         "检测到原版研究。\n\n本项目由原版继续处理，不重复发放原型奖励。|Native research detected.\n\nThe original project keeps control of its rewards.")])
    u.page(RECORD, 4, title, LIST, info=u.switch("read_receipt", history,
           "无法确认项目或奖励来源。\n\n保护原版研究和旧存档的既有进度。|Research origin unknown.\n\nExisting progress and rewards are protected."),
           note="只读记录，返回后仍在原页|Read only. Back returns to the same page.")
