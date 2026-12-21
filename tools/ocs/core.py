"""Opening, initial designs and repeated stock. Page IDs are stored in saves."""
from .panel import (HUMAN, NORMAL, PRC, YES, Row, allof, block, check, dlc, either,
                    flag, fx, go, mark, neg, ref, require, scope, seq, setv)

GOT = dlc("Gotterdammerung")
AAT = dlc("Arms Against Tyranny")
READY = flag("initialized")
MADE = flag("preset_designs_created")
STOCKED = flag("stock_issued")
DRAFT = "预览|Review"
ACT = "执行|Apply"


PLATFORMS = (
    "advanced_light_tank_chassis", "advanced_medium_tank_chassis", "advanced_heavy_tank_chassis",
    "amphibious_tank_chassis", "amphibious_drive", "main_battle_tank_chassis",
    "advanced_small_airframe", "advanced_medium_airframe", "advanced_large_airframe",
    "advanced_ship_hull_light", "advanced_ship_hull_cruiser", "advanced_ship_hull_heavy",
    "advanced_ship_hull_carrier", "advanced_ship_hull_submarine",
)


def opening(u):
    u.trigger("platforms_ready", seq(*("has_tech = " + key for key in PLATFORMS)))
    # The localized vanilla infantry HQ is called "集团军总部" in Chinese.
    # Only accept that legacy name when an airborne HQ is actually present.
    airborne_hq = u.trigger("airborne_hq_exists", either(
        'has_template = "空降集团军总部"',
        allof('has_template = "集团军总部"', "has_template_containing_unit = hq_paratrooper")))
    templates = u.trigger("templates_exist", seq(
        airborne_hq,
        *[f'has_template = "{name}"' for name in (
            "主力伞兵师", "主力纯步师", "装甲师", "海军陆战队装甲师", "卫戍部队", "主力步坦师")],
        either(require(PRC, 'has_template = "守家小马"'),
               require(neg(PRC), 'has_template = "轻型卫戍骑兵"'))))
    needs = u.trigger("needs_designs", neg(seq(MADE, templates)))
    first = u.trigger("first_stock", seq(ref("tracking"), neg(STOCKED)))
    auto = u.trigger("needs_quick", either(neg(READY), needs, first))
    stock = u.trigger("can_stock", seq(MADE, templates, neg(flag("stock_cd"))))
    points = u.trigger("can_points", seq(READY, neg(flag("points_cd"))))
    stock_reason = u.switch("stock_reason", [
        (needs, "请先创建或补齐预设装备与编制|Create or repair the preset designs and templates")],
        "次日刷新后勤。补库间隔两天|Logistics updates next day. Two-day cooldown.")
    unknown = allof(neg(ref("tracking")), neg(STOCKED))
    state = u.switch("start_state", [(neg(READY), "开局前|Fresh start"),
                                     (needs, "开局已完成|Setup complete"),
                                     (STOCKED, "整备已完成|Ready"),
                                     (unknown, "旧档 · 库存待核|Legacy save")],
                     "待补库|Supply pending")
    u.page(0, 0, "常用操作|Quick actions", caption="§g" + state + "§!", rows=[
        Row(u.switch("primary", [(auto, "快速整备|Quick start")], "内政与外交|Government & diplomacy"),
            u.switch("primary_help", [(auto, "补齐开局、预设编制与首批库存|Setup, designs, templates and initial stock")],
                     "民意、法案、占领区与外交|Support, laws, occupation and diplomacy"),
            seq(scope(auto, go(10)), block("else", go(5))),
            u.switch("primary_tag", [(auto, DRAFT)], NORMAL), "army_support", accent=True),
        Row(u.switch("basic", [(READY, "军事整备|Military preparations")], "一键开局|Standard start"),
            u.switch("basic_help", [(READY, "编制、军工机构与陆军增援|Templates, manufacturers and reinforcements")],
                     "预设科技、学说、军种精神与军工|Technology, doctrines, spirits and designers"),
            seq(scope(READY, go(2)), block("else", go(11))),
            u.switch("basic_tag", [(READY, NORMAL)], DRAFT), "research"),
        stock_row(stock, stock_reason),
        Row("补充点数|Refill points", "政治点、指挥点与三军经验各 +99 999|Political and command power, all XP +99,999",
            seq(fx("add_points"), mark("points_cd", 2),
                u.note(1, "§G点数已补充§!  各项受本体上限约束|§GPoints added.§! Game caps still apply.")),
            ACT, "fundraising", points,
            u.switch("point_reason", [(neg(READY), "请先完成一键开局或快速整备|Complete standard or quick start first")],
                     "点数恢复中，两天后可再次补充|Two-day cooldown")),
        Row("建设加速|Construction speed", "全国建设与补给站可分别开启 365 天|Two separate 365-day construction boosts",
            7, "2 项|2 boosts", "construction"),
        Row("特殊科研|Special projects", "按项目组完成研究，原型奖励另选|Complete projects and choose rewards separately",
            4, NORMAL, "operation", show=GOT)
    ], note="点击操作查看详情，或在上方切换分类|Choose an action or switch tabs above.")
    applied = "§g已完成 · 跳过§!|§gComplete · skip§!"
    init_line = u.switch("init_line", [(READY, applied)], "§G应用开局预设§!|§GApply presets§!")
    design_line = u.switch("design_line", [(neg(needs), applied),
                          (either(MADE, flag("variants_created")), "§G补建缺失编制§!|§GRepair missing templates§!")],
                          "§G创建设计与 8 套编制§!|§GCreate designs and 8 templates§!")
    stock_line = u.switch("stock_line", [(STOCKED, "§g已领取 · 跳过§!|§gIssued · skip§!"),
                          (unknown, "§Y旧档不明 · 请手动补库§!|§YLegacy save · refill manually§!")],
                          "§G每种适用装备 100 万§!|§G1M per supported type§!")
    advisory = u.switch("prc_preview", [(READY, "不会再次应用顾问、学说与军工路线。|Advisor, doctrine and MIO steps will be skipped."), (PRC, "中共尝试任命最多 10 名顾问，可能替换现任。|Up to 10 PRC advisors may replace current appointees.")],
                        "保留本国现任顾问。|Your current advisors stay in office.")
    roster = u.switch("roster", [(allof(PRC, "has_variable = PRC_OCS_advisors"),
                      "  顾问 [?PRC_OCS_advisors|0]/10|  Advisors [?PRC_OCS_advisors|0]/10")], "")
    done = u.switch("quick_done", [(needs, "§Y设计或编制未齐，请继续整备§!|§YDesigns or templates incomplete. Retry setup.§!"),
                        (unknown, "§Y旧档请手动确认补库§!|§YLegacy save. Refill manually.§!"),
                        (neg(STOCKED), "§Y库存未发，待补给§!|§YStock pending§!")],
                    "§G整备完成§! · 次日查后勤|§GReady§! · Check Logistics next day")
    u.confirm(10, 0, 0, "快速整备|Quick start", (
        f"§Y01   基础开局§!      {init_line}\n\n§Y02   预设设计§!      {design_line}\n\n§Y03   首批库存§!      {stock_line}\n\n"
        f"开局预设可能更换学说、军种精神与军工路线。\n{advisory}\n不会改编现役部队、调整国体或赠送点数。",
        f"§Y01   Setup§!        {init_line}\n\n§Y02   Designs§!     {design_line}\n\n§Y03   Stock§!        {stock_line}\n\n"
        f"Setup may change doctrines, spirits and industry routes.\n{advisory}\nNo field conversions, government changes or points."),
        seq(fx("quick"), 0, u.note(2, done + roster)), auto,
        label="确认整备|Confirm setup", caption="仅补缺项|Missing steps only")
    u.confirm(11, 0, 0, "一键开局|Standard start", (
        f"§Y应用基础开局预设§!\n\n研究预设科技，跳过已完成的步骤。\n可能更换学说、军种精神和可用的军工路线。\n{advisory}\n\n科技可能解锁原版编制。预设设计、八套编制和\n装备库存可在「军事」中另行添加。\n\n§g不改编现役部队，不改变国体或赠送点数。§!",
        f"§YApply the standard preset§!\n\nResearch preset techs and skip completed steps.\nDoctrines, spirits and industry routes may change.\n{advisory}\n\nTechs can unlock base game templates. Use Forces\nfor preset designs, the eight templates and stock.\n\n§gNo field conversions, government changes or points.§!"),
        seq(fx("initialize"), 0, u.note(3, "§G开局预设已应用§!" + roster + "|§GPreset applied§!" + roster)),
        neg(READY), "确认开局|Apply preset")
    u.confirm(12, 2, 2, "预设装备与编制|Designs and templates",
              "首次创建陆海空设计和 8 套编制，同时补齐所需的\n§Y底盘、机身和舰体科技§!，不应用整套科技预设。\n\n保留同名编制。修复时只补缺失编制，不重建设计。\n\n§Y不改编现役部队，不发放库存。§!|Create designs and eight templates. First use unlocks\n§Yrequired chassis, airframes and hulls§! only.\n\nKeep existing templates with the same names. Repairs\nonly restore missing templates.\n\n§YNo field conversions or stock delivery.§!",
              seq(fx("designs"), 2, scope(needs, u.note(4, "§Y设计或编制未齐，请重试§!|§YDesigns or templates incomplete.§!")),
                  block("else", u.note(5, "§G八套编制就绪，可补充装备§!|§GAll eight templates ready. Stock is available.§!"))), needs)
    alert = u.switch("stock_alert", [(unknown, "§Y旧档无法确认领用记录，本次将追加库存。§!|§YLegacy stock is unknown. This adds another batch.§!"),
        (STOCKED, "§Y已领取过，本次是追加库存。§!|§YThis is an additional batch.§!")], "首次补充装备|Initial stock")
    u.confirm(13, 2, 2, "补充装备|Supply equipment", (
        f"{alert}\n\n每种适用陆空装备与预设变体请求 100 万件，已进化的编制另补对应装备。舰船不入库。\n\n若你删除或改名了预设设计，请先核对。\n\n与快速整备共用补给记录，手动补给间隔两天。",
        f"{alert}\n\nRequest one million of each supported land and air item, including evolved equipment when available. No ships.\n\nCheck any designs you have deleted or renamed.\n\nShares quick-start stock history. Two-day cooldown."),
        seq(fx("resupply"), 0, u.note(6, "§G已请求补给§!  次日查看后勤实存|§GRequested.§! Check Logistics the next day.")),
        stock, "确认补库|Add stock")
    return stock, stock_reason


def stock_row(stock, reason):
    return Row("补充装备|Supply equipment", "适用陆空装备与变体，每种 100 万件|1M per supported land and air item",
               13, DRAFT, "tank", stock, reason)
