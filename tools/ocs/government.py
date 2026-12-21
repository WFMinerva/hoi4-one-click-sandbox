"""Domestic decisions, occupied states, and strictly bilateral market access."""
from .core import AAT, ACT, DRAFT
from .panel import (HUMAN, NORMAL, YES, Row, allof, block, check, either, flag, fx, go,
                    mark, neg, pair, ref, require, scope, seq, setv)

RULES = "慎用|Caution"
LAWS = (
    ("经济法案|Economy", "industry", (
        ("undisturbed_isolation", "与世隔绝|Undisturbed Isolation"),
        ("isolation", "孤立主义|Isolation"),
        ("civilian_economy", "民用经济|Civilian Economy"),
        ("low_economic_mobilisation", "前期动员|Early Mobilization"),
        ("partial_economic_mobilisation", "部分动员|Partial Mobilization"),
        ("war_economy", "战时经济|War Economy"),
        ("tot_economic_mobilisation", "总动员|Total Mobilization"),
        ("totaler_krieg_economy", "总体战|Total War"),
        ("national_defense_state", "国家防卫体制|National Defense State"))),
    ("外贸法案|Trade", "consumer_goods", (
        ("uncontrolled_exports", "不受控制的出口|Uncontrolled Exports"),
        ("free_trade", "自由贸易|Free Trade"),
        ("export_focus", "重视出口|Export Focus"),
        ("limited_exports", "有限出口|Limited Exports"),
        ("autarkic_economy", "自给经济|Autarky"),
        ("autarkic_economy_improved", "改良自给经济|Improved Autarky"),
        ("closed_economy", "封闭经济|Closed Economy"),
        ("special_economic_zones", "经济特区|Special Economic Zones"))),
    ("征兵法案|Conscription", "army_support", (
        ("disarmed_nation", "非军事化国家|Disarmed Nation"),
        ("volunteer_only", "志愿兵役制|Volunteer Only"),
        ("limited_conscription", "有限征兵|Limited Conscription"),
        ("extensive_conscription", "广泛征兵|Extensive Conscription"),
        ("service_by_requirement", "按需求服兵役|Service by Requirement"),
        ("all_adults_serve", "所有成人服兵役|All Adults Serve"),
        ("scraping_the_barrel", "榨干他们|Scraping the Barrel"))),
)
PARTIES = (("democratic", "民主主义|Democratic"), ("fascism", "法西斯主义|Fascist"),
           ("communism", "共产主义|Communist"), ("neutrality", "中立|Non-Aligned"))
MARKET_RULE = "has_rule = can_access_market"
REGIONS = (("", "所有国家|All countries"), ("neighbors", "陆地邻国|Neighbors"),
           ("europe", "欧洲|Europe"), ("asia", "亚洲|Asia"), ("middle_east", "中东|Middle East"),
           ("africa", "非洲|Africa"), ("north_america", "北美洲|North America"),
           ("south_america", "南美洲|South America"), ("australia", "大洋洲|Oceania"))
OWNED_BY_OTHER = neg("is_owned_by = ROOT")
OCCUPATION = allof(OWNED_BY_OTHER, "has_resistance = yes")


def government(u):
    u.page(5, 5, "内政与外交|Government and diplomacy", rows=[
        Row("稳定度与战争支持|Stability and war support", "单项调整 10 个百分点，或同时拉满|Adjust by 10 points or maximize both",
            100, NORMAL, "civil_support"),
        Row("更换法案|Change laws", "经济、外贸与征兵，分别选择|Economy, trade and conscription",
            101, NORMAL, "political_discourse"),
        Row("意识形态与国体|Ideology and government", "支持度与执政党分别调整|Change popularity or the ruling party separately",
            102, NORMAL, "political_rally"),
        Row("占领治理|Occupation policy", "平定或提高抵抗，影响所有合格占领州|Pacify or raise resistance across occupied states",
            103, NORMAL, "police_action"),
        Row("外交与市场|Diplomacy and arms market", "单国准入、改善关系与自治度|Bilateral access, relations and autonomy",
            104, NORMAL, "political_address"),
        Row("特殊规则与战争借口|Rules and war goals", "调整九项规则或获得对外吞并目标|Change nine rules or grant annexation goals",
            105, RULES, "break_treaty", danger=True)],
        note="更换执政党、法案或外交关系前建议另存游戏|Save before changing laws, government or diplomacy.")
    public_support(u)
    laws(u)
    parties(u)
    occupation(u)
    diplomacy(u)
    market(u)


def public_support(u):
    show = "[?has_stability|%0]  /  [?has_war_support|%0]"
    rows = []
    for i, (key, title, icon, field) in enumerate((
        ("stability", "稳定度|Stability", "civil_support", "[?has_stability|%0]"),
        ("war_support", "战争支持|War support", "army_support", "[?has_war_support|%0]"))):
        zh, en = pair(title)
        before = setv("support_before", "has_" + key)
        receipt = u.switch(key + "_result", [
            (check("support_before", "has_" + key),
             (f"显示值未变  {field}  ·  可能受上下限或修正影响",
              f"Unchanged  {field}  ·  Check caps and modifiers"))],
            (f"调整后{zh}  {field}  ·  包含当前修正",
             f"Current {en.lower()}  {field}  with modifiers"))
        rows.append(Row((f"{zh}  +10", f"{en}  +10"), "基础值增加 10 个百分点，受上限约束|Raise base value by 10 points, capped at 100%",
                        seq(before, f"add_{key} = 0.10", u.note(100 + i, receipt)), ACT, icon))
        rows.append(Row((f"{zh}  -10", f"{en}  -10"), "降低基础值，可能影响国策与经济|Lower the base value. May affect focuses and industry.",
                        106 + i, DRAFT, icon, danger=True))
        u.confirm(106 + i, 5, 100, title,
                  (f"当前显示　{field}\n\n§R{zh}基础值降低 10 个百分点§!，最低为零。\n\n显示值还包含政党、精神、战争等修正。处于上下限时，显示值可能不动。降低该值可能影响经济或国策。",
                   f"Current value   {field}\n\n§RLower base {en.lower()} by 10 percentage points§!, to a minimum of zero.\n\nDisplayed values include modifiers and may stay unchanged at a cap. This may affect your economy or national focuses."),
                  seq(before, f"add_{key} = -0.10", 100, setv("receipt", 100 + i)),
                  label="确认降低|Lower by 10")
    rows.append(Row("两项同时拉满|Maximize both", "同时提高稳定度与战争支持至基础上限|Raise both base values to their caps",
                    108, DRAFT, "political_rally"))
    u.page(100, 5, "民意|Public support", 5, rows, caption=show,
           note="右上依次为稳定度和战争支持的显示值，含修正|Top right shows modified stability and war support.")
    u.confirm(108, 5, 100, "两项同时拉满|Maximize both",
              "稳定度与战争支持的基础值都会拉到上限。\n\n国家精神和当前战争等修正仍然有效，最终显示值可能低于 100%。|Raise both base values to their caps.\n\nOngoing modifiers and penalties still apply. Displayed values may remain below 100%.",
              seq("add_stability = 5", "add_war_support = 5", 100,
                  u.note(102, "调整后显示值  " + show + "|Updated values  " + show)))


def laws(u):
    main = []
    for i, (label, icon, entries) in enumerate(LAWS):
        page = 110 + i
        current = u.switch("law_current_" + str(i),
                           [("has_idea = " + k, v) for k, v in entries], "其他法案|Other law")
        main.append(Row(label, f"当前　{current}|Current   {current}", page, NORMAL, icon))
        choices = []
        selected = []
        tests = []
        apply = []
        for j, (key, name) in enumerate(entries):
            active = "has_idea = " + key
            this = check("law", j + 1)
            selected.append((this, name))
            caption = u.switch(f"law_{i}_{j}", [(active, tuple("§Y" + s + "§!" for s in pair(name)))], name)
            choices.append(Row(caption, "", seq(setv("law", j + 1), page + 3), enabled=neg(active)))
            tests.append(require(this, neg(active)))
            apply.append(scope(allof(this, neg(active)), seq("add_ideas = " + key, page,
                         scope(active, setv("receipt", 110)),
                         block("else", setv("receipt", 111))), "else_if" if j else "if"))
        target = u.switch("law_target_" + str(i), selected)
        u.page(page, 5, label, 101, grid=choices, note="金色为现有法案，选择另一项预览|Gold marks the current law. Choose another to review.")
        u.confirm(page + 3, 5, page, label, (
            f"目前　{current}\n更换为　§Y{target}§!\n\n这是沙盒强制更换，会绕过正常政治点和解锁条件。可能改变可用人力、经济、资源或国策条件。\n\n§g其他两类法案保持原状。§!",
            f"Current   {current}\nChange to   §Y{target}§!\n\nThis sandbox action bypasses political costs and normal unlocks. It can affect manpower, trade, the economy and national focuses.\n\n§gOther law groups remain unchanged.§!"),
            seq(*apply), either(*tests), "确认更换|Replace law")
    u.note(110, "§G已更换法案§!  当前法案已标为金色|§GLaw changed.§! Current law shown in gold.")
    u.note(111, "未检测到法案变化，请检查国别条件|No change detected. Check country conditions.")
    u.page(101, 5, "更换法案|Change laws", 5, main,
           info="各类法案互相独立。选择后可先预览，再决定是否覆盖当前法案。\n\n部分选项为特定国家的特殊法案。|Each group is independent. Review a law before replacing the current one.\n\nSome laws normally belong to specific countries.")


def parties(u):
    u.page(102, 5, "意识形态与国体|Ideology and government", 5, [
        Row("拉满政党支持度|Maximize party popularity", "只改支持度，不主动变更执政党|Change popularity without changing government",
            116, NORMAL, "political_rally"),
        Row("切换执政党|Change ruling party", "直接更换国体，可能中断国策|Replaces the government and can cancel focuses",
            117, RULES, "political_discourse", danger=True)],
        info="两种操作分开进行。只想增加支持度，请选第一项。\n\n§R更换执政党可能影响外交、国策、选举与可用角色。§!|These actions are separate. Choose popularity to keep your government.\n\n§RA new government can affect diplomacy, focuses, elections and leaders.§!")
    for mode in (0, 1):
        rows = []
        for j, (party, title) in enumerate(PARTIES):
            z, en = pair(title)
            num = 120 + mode * 4 + j
            rule = "has_government = " + party
            test = neg(rule) if mode else neg(party + " > 0.999")
            effect = ("set_politics = { ruling_party = " + party + " }" if mode else
                      "add_popularity = { ideology = " + party + " popularity = 1.0 }")
            rows.append(Row(title, "设为执政党，可能影响国策|Set as ruling party. May affect focuses." if mode else
                            "将支持度提高至上限|Raise popularity to the cap", num, DRAFT, "political_rally", test,
                            "当前已在执政|Already ruling" if mode else "支持度已满|Already at maximum", danger=bool(mode)))
            info = ((f"§R切换为{z}政府。§!\n\n可能中断正在进行的国策，改变外交关系和可用角色。本操作不主动拉满政党支持度。",
                     f"§RSwitch to a {en.lower()} government.§!\n\nThis can cancel active focuses and affect diplomacy and leaders. Popularity is not maximized.") if mode else
                    (f"将 §Y{z}§! 的支持度提高到上限。其他政党的支持度将随之变化。\n\n不主动更换执政党，原版选举与政治事件仍会生效。",
                     f"Maximize §Y{en.lower()}§! popularity. Other parties will lose support.\n\nThe ruling party remains in place. Elections and political events still apply."))
            u.confirm(num, 5, 116 + mode, title, info,
                      seq(effect, 116 + mode, scope(neg(test), setv("receipt", 116 + mode)),
                          block("else", setv("receipt", 118))), test, "切换执政党|Change government" if mode else "拉满支持度|Maximize support")
        u.page(116 + mode, 5, "切换执政党|Change government" if mode else "拉满支持度|Maximize popularity",
               102, rows)
    u.note(116, "§G已拉满该党支持度§!|§GPopularity maximized.§!")
    u.note(117, "§G已切换执政党§!|§GRuling party changed.§!")
    u.note(118, "未检测到预期结果，请查看政治界面|Check the result in Politics.")


def occupation(u):
    count = "PRC_OCS_occupied"
    actual = block("any_controlled_state", OCCUPATION, "is_in_array = { ROOT.PRC_OCS_foreign_states = THIS }")
    sample = scope(check("occupied", 0), seq(
        setv("example", "PREV"), setv("compliance", "PREV.compliance"),
        setv("resistance", "PREV.resistance")))
    survey = seq("clear_array = PRC_OCS_foreign_states", setv("occupied", 0),
                 scope(OCCUPATION, block("ROOT", sample, "add_to_array = { PRC_OCS_foreign_states = PREV }",
                 "add_to_variable = { " + count + " = 1 }"), "every_controlled_state"))
    ready = check("occupied", 0, ">")
    missing = "需要受控、非自有且存在抵抗机制的州|No controlled foreign state with resistance enabled"
    status = u.switch("occupation_sample", [(ready,
              "抽样　[?PRC_OCS_example.GetName]\n顺从度 [?PRC_OCS_compliance|1]%     抵抗度 [?PRC_OCS_resistance|1]%|"
              "Example   [?PRC_OCS_example.GetName]\nCompliance [?PRC_OCS_compliance|1]%     Resistance [?PRC_OCS_resistance|1]%")], missing)
    pct = "合格 [?PRC_OCS_occupied|0] 州|[?PRC_OCS_occupied|0] states"
    u.page(103, 5, "占领治理|Occupation", 5, [
        Row("平定占领区|Pacify occupied states", "顺从度设为 100，抵抗度设为 0|Set compliance to 100 and resistance to 0",
            130, DRAFT, "civil_support", ready, missing),
        Row("提高抵抗|Increase resistance", "顺从度 -10，抵抗度 +10，均为百分点|Compliance -10, resistance +10 points",
            131, RULES, "scorched_earth", ready, missing, danger=True)],
        caption=pct, enter=survey, info=(
            f"{status}\n\n作用于全部合格州。无抵抗机制的州会跳过，抵抗度恰为零的合格州仍保留。",
            f"{status}\n\nTargets all eligible states, even at zero resistance. States without the resistance mechanic are skipped."),
        note="重开本页刷新样本  ·  原版后续仍会演算|Reopen to refresh. Normal changes resume over time.")
    for i, (title, changes, effect) in enumerate((
        ("平定占领区|Pacify occupied states", "顺从度 100，抵抗度 0|Compliance 100, resistance 0", "max_compliance"),
        ("提高抵抗|Increase resistance", "顺从度 -10，抵抗度 +10 个百分点|Compliance -10, resistance +10 points", "raise_resistance"))):
        zh, en = pair(changes)
        u.confirm(130 + i, 5, 103, title, (
            f"{status}\n\n§Y{zh}§!\n\n§R将调整全部 [?PRC_OCS_occupied|0] 个合格州。§! 实际数值受 0 至 100 限制。不会改变所有权、控制权或占领法。",
            f"{status}\n\n§Y{en}§!\n\n§RAffects all [?PRC_OCS_occupied|0] eligible states.§! Values are limited to 0–100. No ownership, control or occupation law changes."),
            seq(setv("governed", 0), fx(effect), 103,
                u.note(130 + i, "已调整 [?PRC_OCS_governed|0] 个占领州，样本已刷新|Updated [?PRC_OCS_governed|0] occupied states. Example refreshed.")),
            allof(ready, actual), "确认调整|Update all", enter=survey)


def diplomacy(u):
    market_ok = allof(AAT, MARKET_RULE)
    # Special subject ladders are not interchangeable with the standard one.
    # Never turn a player colony into a collaboration government to raise progress.
    top_up = allof("is_subject = yes", "compare_autonomy_progress_ratio < 0.9")
    regular = u.trigger("ordinary_subject", allof("num_subjects = 0", either(*(
        "has_autonomy_state = autonomy_" + level for level in ("dominion", "colony", "puppet")))))
    lower = allof("is_subject_of = ROOT", either(regular, "compare_autonomy_progress_ratio > 0"))
    subjects = either(block("any_other_country", lower), require(top_up))
    relations, same_relations = u.freeze_countries("partners", "exists = yes")
    vassals, same_vassals = u.freeze_countries("subjects", lower)
    liege, same_liege = u.freeze_countries("overlords", block("ROOT", "is_subject_of = PREV", top_up))
    enemies, same_enemies = u.freeze_countries("goals", allof("exists = yes",
        block("ROOT", neg("has_wargoal_against = { target = PREV type = annex_everything }"))))
    can_relations = neg(flag("opinion_cd"))
    can_adjust = allof(subjects, neg(flag("autonomy_cd")))
    u.page(104, 5, "外交与市场|Diplomacy and market", 5, [
        Row("国际军火市场|International arms market", "只给一个国家与本国互开市场|Open bilateral access with one country",
            140, NORMAL, "industry", market_ok, u.switch("market_missing", [
                (neg(AAT), "需要 Arms Against Tyranny|Requires Arms Against Tyranny")],
                "本国规则不允许进入市场|Your country cannot access the market")),
        Row("改善各国对我关系|Improve foreign opinion", "其他国家对我增加 5 000 关系修正|+5,000 opinion modifier toward this country",
            132, DRAFT, "political_address", can_relations, "两天后可再次执行|Two-day cooldown"),
        Row("调整自治度|Adjust autonomy", "涉及本国附庸或本国与宗主的关系|Changes subjects or relations with your overlord",
            133, RULES, "independence", can_adjust,
            u.switch("autonomy_reason", [(flag("autonomy_cd"), "两天后可再次执行|Two-day cooldown"),
                ("is_subject = yes", "本国进度已达 90%，没有待调附庸|At least 90% progress. No eligible subjects.")],
                "没有待调整的附庸或宗主关系|No eligible subjects or overlord"), danger=True)],
        info="市场准入一次只处理一对国家。改善关系和自治度的影响范围更大，确认前请核对。|Market access affects one pair. Check the wider scope of the other options before confirming.")
    u.confirm(132, 5, 104, "改善各国对我关系|Improve foreign opinion",
              "§Y其余 [?PRC_OCS_partners_size|0] 个现存国家§! 对本国增加 5 000 关系修正。\n\n实际关系值仍受游戏上下限约束。不会改变本国对外态度、开放市场、停战或缔结同盟。|§YAll [?PRC_OCS_partners_size|0] other existing countries§! receive a +5,000 opinion modifier toward you.\n\nGame caps still apply. Does not change your opinion of them, grant market access, end wars or create alliances.",
              seq(fx("improve_relations"), mark("opinion_cd", 2), 104,
                  u.note(132, "已添加对本国的关系修正|Foreign opinion modifier applied.")),
              allof(can_relations, same_relations, check("partners_size", 0, ">")),
              "确认改善关系|Improve opinion", enter=relations,
              final="为其他 [?PRC_OCS_partners_size|0] 个国家添加对本国的 +5000 关系修正。实际数值受游戏上下限约束。\n\n不会结盟、停战或开放市场。|Give [?PRC_OCS_partners_size|0] other countries a +5,000 opinion modifier toward you. Game caps apply.\n\nNo alliances, peace deals or market access.")
    u.confirm(133, 5, 104, "调整自治度|Adjust autonomy",
              "§R涉及直属附庸及本国的自治进度。§!\n\n作为宗主，将常规的自治领、殖民地和傀儡国转为整合傀儡，进度归零。特殊体系或另有附庸的国家只清空进度。\n\n作为附庸，将本国当前等级的进度补至 90%，更高时原样保留。\n\n不直接吞并或独立。|§RChanges subject autonomy.§!\n\nOverlord   Reduce standard dominions, colonies and puppets to integrated puppets at zero progress. Special tiers and countries with subjects only lose progress.\n\nSubject   Top up to 90% in the current tier. Higher progress is kept.\n\nNo annexation or independence.",
              seq(fx("adjust_subject_autonomy"), mark("autonomy_cd", 2), 104,
                  u.note(133, "已调整 [?PRC_OCS_autonomy_count|0] 国，请查看附庸管理|[?PRC_OCS_autonomy_count|0] adjusted. See Manage Subjects.")),
              allof(can_adjust, same_vassals, same_liege, either(check("subjects_size", 0, ">"), check("overlords_size", 0, ">"))),
              "确认调整自治度|Change autonomy", enter=seq(vassals, liege),
              final="直属附庸 [?PRC_OCS_subjects_size|0] 国。无下属的常规自治领、殖民地和傀儡国转为整合傀儡。所有目标的自治进度清零。\n\n本国若为附庸，将当前等级的进度补至 90%，已达到时不变。\n\n§R不会直接吞并或独立，无法在这里还原。§!|Subjects affected   [?PRC_OCS_subjects_size|0]. Standard dominions, colonies and puppets without subjects become integrated puppets. Zero progress for all targets.\n\nIf a subject, top up to 90% in your current tier. Higher progress stays unchanged.\n\n§RNo annexation or independence. No undo.§!")
    can_war = neg(flag("war_cd"))
    u.page(105, 5, "规则与战争借口|Rules and war goals", 5, [
        Row("放宽特殊规则|Relax country rules", "改变九项国家规则，可能影响外交与人事|Change nine diplomatic and personnel rules",
            134, RULES, "political_discourse", danger=True),
        Row("获取全面吞并借口|Annexation war goals", "对其他现存国家申请战争目标，不自动宣战|Request war goals. Does not declare war.",
            135, RULES, "break_treaty", can_war, "两天后可再次申请|Two-day cooldown", danger=True)],
        info="§R范围广，建议另存后使用。§!\n\n这里不会解除其他国家或事件对你的限制，后续国策也可能再次修改规则。|§RSave first. These actions have broad effects.§!\n\nOther restrictions remain in effect and national focuses may change these rules later.")
    u.confirm(134, 5, 105, "放宽特殊规则|Relax country rules",
              "允许派志愿军、创建或加入阵营、提高其他意识形态支持度、生成女性王牌飞行员、将领与国家领导人、使用神风飞行员。\n\n移除只能对制造紧张度国家正当化的限制。\n\n§R不会在本 MOD 内自动恢复原规则。§!|Enable volunteers, creating and joining factions, boosting other ideologies, female aces, commanders and country leaders, and kamikaze pilots.\n\nRemove the restriction on justifying only against threatening countries.\n\n§RThe mod does not restore the previous rules.§!",
              seq(fx("unlock_special_rules"), 105, u.note(134, "已请求调整九项规则|Nine rule changes requested.")),
              label="确认放宽规则|Change rules")
    u.confirm(135, 5, 105, "获取全面吞并借口|Annexation war goals",
              "§R向 [?PRC_OCS_goals_size|0] 国申请全面吞并目标。§!\n\n跳过已有同类目标的国家。游戏仍可能阻止部分目标或限制宣战。\n\n这一步不会自动宣战，后果无法通过返回恢复。|§RRequest annexation goals against [?PRC_OCS_goals_size|0] countries.§!\n\nSkip matching goals already held. Game rules may still block some targets or prevent war.\n\nThis does not declare war. You cannot undo these goals from the panel.",
              seq(fx("wargoals"), mark("war_cd", 2), 105, u.note(135,
                  "已申请战争目标，请在外交界面核对|War goals requested. Check Diplomacy.")),
              allof(can_war, same_enemies, check("goals_size", 0, ">")), "申请战争目标|Request war goals", enter=enemies,
              final="对预览中的 [?PRC_OCS_goals_size|0] 个国家申请全面吞并目标。\n\n§R不会自动宣战，无法通过返回撤销。§!|Request annexation goals against [?PRC_OCS_goals_size|0] countries in the preview.\n\n§RNo automatic declarations. No undo.§!")


def market(u):
    eligible = u.trigger("market_partner", allof(
        "exists = yes", neg("tag = ROOT"), MARKET_RULE, neg("has_war_with = ROOT"),
        neg("is_embargoing = ROOT"), neg("is_embargoed_by = ROOT"), neg("has_market_access_with = ROOT"),
        block("ROOT", HUMAN, AAT, MARKET_RULE,
              neg("is_embargoing = PREV"), neg("is_embargoed_by = PREV"),
              neg("has_market_access_with = PREV"))))
    filters, grid = [], []
    for i, (region, title) in enumerate(REGIONS):
        condition = "is_neighbor_of = ROOT" if i == 1 else (
            block("capital_scope", "is_on_continent = " + region) if region else YES)
        filters.append(require(block("ROOT", check("market_area", i)), condition))
        grid.append(Row(title, "", seq(setv("market_area", i), setv("market_start", 0),
                                      fx("list_market"), 141), enabled=allof(AAT, MARKET_RULE)))
    u.effect("list_market", scope(allof(HUMAN, AAT, MARKET_RULE), seq(
        "clear_array = PRC_OCS_market",
        scope(allof(eligible, either(*filters)), "add_to_array = { ROOT.PRC_OCS_market = THIS }", "every_other_country"),
        setv("market_count", "PRC_OCS_market^num"),
        # The last entry on the final page may have just been accepted.
        scope(allof(check("market_start", 0, ">"), neg(check("market_start", "PRC_OCS_market_count", "<"))),
              setv("market_start", 0)))))
    u.page(140, 5, "国际军火市场|Arms market", 104, grid=grid,
           note="按首都所在地区筛选，已准入或受限的国家自动略过|By capital region. Excludes existing access and restrictions.")
    rows, display = [], [setv("market_cursor", "PRC_OCS_market_start")]
    for i in range(5):
        key = f"partner_{i}"
        active = flag(key)
        target = "var:PRC_OCS_" + key
        display.extend((f"clr_country_flag = PRC_OCS_{key}",
                        scope(check("market_cursor", "PRC_OCS_market_count", "<"),
                              seq(setv(key, "PRC_OCS_market^PRC_OCS_market_cursor"), mark(key))),
                        "add_to_variable = { PRC_OCS_market_cursor = 1 }"))
        rows.append(Row(f"[?PRC_OCS_{key}.GetName]",
                        f"[?PRC_OCS_{key}.GetTag]   双边市场准入|[?PRC_OCS_{key}.GetTag]   Bilateral market access",
                        seq(setv("market_target", "PRC_OCS_" + key), 142), DRAFT, "industry",
                        block(target, eligible), "条件已改变，请刷新|Conditions changed. Refresh the list.",
                        show=active))
    display.extend((setv("market_from", "PRC_OCS_market_start"),
                    "add_to_variable = { PRC_OCS_market_from = 1 }",
                    setv("market_to", "PRC_OCS_market_cursor"),
                    scope(check("market_to", "PRC_OCS_market_count", ">"),
                          setv("market_to", "PRC_OCS_market_count"))))
    area_name = u.switch("market_region", [(check("market_area", i), title)
                                          for i, (_, title) in enumerate(REGIONS)])
    prev = seq("subtract_from_variable = { PRC_OCS_market_start = 5 }", 141)
    nxt = seq("add_to_variable = { PRC_OCS_market_start = 5 }", 141)
    u.page(141, 5, area_name, 140, rows, enter=seq(*display),
           caption=u.switch("market_range", [(check("market_count", 0, ">"),
               "[?PRC_OCS_market_from|0] - [?PRC_OCS_market_to|0] / [?PRC_OCS_market_count|0]")], "0 / 0"),
           pager=[Row("上一页|Previous", "", prev, enabled=check("market_start", 0, ">")),
                  Row("刷新名单|Refresh", "", seq(fx("list_market"), 141), enabled=allof(AAT, MARKET_RULE)),
                  Row("下一页|Next", "", nxt, enabled=check("market_cursor", "PRC_OCS_market_count", "<"))],
           note=u.switch("market_empty", [(check("market_count", 0), "本区无可用目标，返回更换区域|No eligible partners. Try another region.")],
                         "排除交战、禁运、规则受限或已有准入的国家|Excludes war, embargo, ineligible rules and existing access."))
    target = "var:PRC_OCS_market_target"
    guard = u.trigger("market_ok", allof(HUMAN, AAT, MARKET_RULE,
                      "has_variable = PRC_OCS_market_target",
                      "is_in_array = { PRC_OCS_market = PRC_OCS_market_target }", block(target, eligible)))
    access = allof("has_market_access_with = " + target, block(target, "has_market_access_with = ROOT"))
    execute = u.effect("open_market", scope(guard, seq(
        "give_market_access = " + target, fx("list_market"), 141,
        scope(access, u.note(140, "§G与 [?PRC_OCS_market_target.GetName] 已双向准入§!|§GAccess confirmed with [?PRC_OCS_market_target.GetName].§!")),
        block("else", u.note(141, "未确认双向准入，请查看国际市场|Access unconfirmed. Check the market.")))))
    u.confirm(142, 5, 141, "开放国际军火市场|Grant market access",
              "本国　§Y[ROOT.GetName]§!\n对方　§Y[?PRC_OCS_market_target.GetName]§!\n\n仅对这两个国家开放双边市场。不会签约、买卖装备或改变其他国家的准入。\n\n交战、任一方禁运或规则发生变化将阻止执行。|You     §Y[ROOT.GetName]§!\nPartner     §Y[?PRC_OCS_market_target.GetName]§!\n\nOnly these countries gain mutual access. No sales, contracts or access changes for third parties.\n\nWar, an embargo or rule changes block this action.",
              execute, allof(guard, check("market_target", "PRC_OCS_market_preview")),
              "确认双边准入|Grant mutual access", enter=setv("market_preview", "PRC_OCS_market_target"),
              final="本国　[ROOT.GetName]\n对方　[?PRC_OCS_market_preview.GetName]\n\n仅为上述两国互开军火市场。不会自动采购、签约或开放第三国。|You     [ROOT.GetName]\nPartner     [?PRC_OCS_market_preview.GetName]\n\nOpen bilateral market access for this pair only. No contracts, purchases or third countries.")
