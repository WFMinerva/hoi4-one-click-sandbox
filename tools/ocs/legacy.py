"""Keep old save IDs. Only three vanilla decisions still own real timers.

A console or queued legacy choice event can only open a menu. It never chooses
a route, marks completion, restarts a timer or issues a second award.
"""
from .forces import AGENCY, LAR, UPGRADES
from .panel import HEAD, HUMAN, NO, allof, block, check, go, mark, neg, ref, scope, seq
from .projects import GROUPS, REWARDS

# The value is the page from which the player now starts the action.
# Preserve the old one-day cooldown definitions for in-progress decisions.
MOVED = {
    "initialize": 0, "add_stockpile": 2, "create_preset_designs": 2, "max_stability": 100,
    **{f"research_year_{year}": 21 for year in range(1936, 1946)},
    "resupply": 2, "maximize_mios": 50, "reorganize_army": 53, "skull_divisions": 2,
    "set_build_lot": 60, "adjust_subject_autonomy": 104, "improve_relations": 104,
    "max_compliance": 103, "unlock_special_rules": 105, "create_wargoals": 105,
    "unlock_all_shared_slots": 60, "queue_transport_and_bases": 61, "queue_power_grids": 61,
    "queue_national_defenses": 62, "queue_petrochemical_program": 60,
    "queue_coastal_dockyards": 60, "queue_civilian_industry": 60,
    "queue_arms_factories": 60, "queue_major_structures": 62, "queue_fortresses": 62,
    "set_economy_law": 110, "set_trade_law": 111, "set_conscription_law": 112,
    "max_ideology_support": 102, "raise_24_infantry_divisions": 2,
    "evolve_special_project_forces": 2,
    **{f"complete_{g}_special_projects": 200 for g in GROUPS[1:]},
    **{f"choose_{g}_special_project_bonuses": 218 for g in GROUPS[1:]},
    "add_points": 0, "develop_occupied_territory": 3, "create_intelligence_agency": 6,
}
ONCE = {"initialize", "create_preset_designs", "reorganize_army",
        "evolve_special_project_forces", "create_intelligence_agency"}
SPEEDS = ("rail_way", "radar_station", "rocket_site", "bunker", "coastal_bunker",
          "infrastructure", "air_base", "naval_base", "arms_factory", "industrial_complex",
          "dockyard", "supply_node", "energy_infrastructure", "industrial_infrastructure",
          "nuclear_reactor", "fuel_silo", "synthetic_refinery")
NATIVE = {"boost_construction": 7, "boost_supply_construction": 7, "unlock_all_agency_upgrades": 6}


def decision(key, icon, visible, available, days=1, repeat=True, modifier="", effect=""):
    return block("PRC_OCS_" + key, "icon = generic_" + icon, "cost = 0",
                 "days_remove = " + str(days), "days_re_enable = 1" if repeat else "",
                 "fire_only_once = no", block("visible", HUMAN, visible),
                 block("available", HUMAN, available), block("modifier", modifier) if modifier else "",
                 block("complete_effect", effect), "ai_will_do = { factor = 0 }")


def decisions():
    # Let the engine display, persist and expire the original modifiers.
    built = []
    for name, boost, targets in [("boost_construction", 50, SPEEDS),
                                  ("boost_supply_construction", 10, ("supply_node",))]:
        body = seq(*(f"production_speed_{k}_factor = {boost}" for k in targets))
        active = check("page", NATIVE[name])
        built.append(decision(name, "construction", active, active, days=365, modifier=body))
    steps = []
    for k, levels in UPGRADES.items():
        steps.extend([scope(neg("has_done_agency_upgrade = upgrade_" + k),
                            "upgrade_intelligence_agency = upgrade_" + k)] * levels)
    valid = allof(check("page", 6), LAR, AGENCY, neg(ref("agency_full")))
    benefit = seq("custom_effect_tooltip = PRC_OCS_unlock_all_agency_upgrades_effect",
                  block("hidden_effect", scope(allof(HUMAN, valid), seq(mark("intel_upgrades_done", 1), *steps))))
    built.append(decision("unlock_all_agency_upgrades", "operation", valid, valid, repeat=False,
                          modifier=block("hidden_modifier", "agency_upgrade_time = -1.0"), effect=benefit))
    built.append("# v2.x save IDs. Both gates closed. No legacy execution path.")
    for key in MOVED:
        repeat = key not in ONCE and not key.startswith(("complete_", "choose_"))
        built.append(decision(key, "research", NO, NO, repeat=repeat))
    return HEAD + block("PRC_OCS_category", "\n\n".join(built)) + "\n"


# Old notifications were already harmless. Give the remaining menus a neutral
# first option so bot choices and timeout defaults cannot change game state.
REDIRECT = {
    77: 60, 86: 102, 87: 102, 79: 102,
    72: 110, 88: 110, 89: 110, 73: 111, 90: 111, 91: 111, 74: 112, 92: 112, 93: 112,
}
NOTICES = [*range(1, 14), 53, 71, 75, 94]
CHOICE_IDS = {
    "choice_events": [14, 15], "choice_events_air2": [16, 17],
    "choice_events_naval": [18, 19, 20, 21],
    "choice_events_more": sorted({k for k in REWARDS if k >= 22} | set(range(48, 53))),
}


def redirect(eid, page):
    return block("country_event", "id = PRC_OCS." + str(eid),
                 "title = PRC_OCS_ui_legacy_title", "desc = PRC_OCS_ui_legacy_desc",
                 "picture = GFX_report_event_generic_research_lab", "is_triggered_only = yes",
                 block("trigger", HUMAN),
                 block("option", "name = PRC_OCS_ui_cancel", "ai_chance = { factor = 1 }"),
                 block("option", "name = PRC_OCS_ui_legacy_jump", block("trigger", HUMAN),
                       "ai_chance = { factor = 0 }", block("hidden_effect", scope(HUMAN, go(page)))))


def legacy(u):
    for page in {*MOVED.values(), *NATIVE.values(), *REDIRECT.values()}:
        if page not in u.pages or u.pages[page].ok:
            raise ValueError(f"Legacy redirect must open a non-executing menu: {page}")
    u.language("legacy_title", "开局一键爽玩　旧版入口|One-Click Sandbox Start   Legacy menu")
    u.language("legacy_desc", "本功能已移到决议栏。关闭本事件不会执行操作。转到新面板后，请打开决议栏查看。|This control moved to the Decisions panel. Closing does nothing. After switching pages, open Decisions to review.")
    u.language("legacy_jump", "转到对应页面|Switch to the new page")
    files = {"common/decisions/PRC_OCS_decisions.txt": decisions()}
    prefix = HEAD + "add_namespace = PRC_OCS\n\n"
    for suffix, ids in CHOICE_IDS.items():
        files[f"events/PRC_OCS_{suffix}.txt"] = prefix + "\n\n".join(redirect(k, 4) for k in ids) + "\n"
    events = []
    for eid in NOTICES:
        key = f"PRC_OCS.{eid}"
        events.append(block("country_event", "id = " + key, "title = " + key + ".t",
                            "desc = " + key + ".d", "picture = GFX_report_event_generic_research_lab",
                            "is_triggered_only = yes", block("trigger", HUMAN),
                            block("option", "name = " + key + ".a")))
    events.extend(redirect(k, page) for k, page in REDIRECT.items())
    files["events/PRC_OCS_events.txt"] = prefix + "\n\n".join(events) + "\n"
    return files
