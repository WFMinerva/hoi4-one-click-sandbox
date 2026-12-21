"""Military and intelligence pages. The native upgrade decision owns its timer."""
from .core import ACT, AAT, DRAFT, GOT, MADE, READY, stock_row
from .panel import (HUMAN, NORMAL, Row, allof, block, check, dlc, either, flag, fx,
                    mark, neg, ref, scope, seq, setv)

TRAINING = "has_idea = PRC_OCS_skull_divisions"
LAR = dlc("La Resistance")
AGENCY = "has_intelligence_agency = yes"
UPGRADES = {
    "economy_civilian": 1, "army_department": 1, "naval_department": 1, "airforce_department": 1,
    "passive_defense": 4, "anti_partisan": 2, "blueprint_stealing": 1, "portable_radios": 1,
    "invisible_ink": 1, "plastic_explosives": 1, "suicide_pills": 1, "training_centers": 1,
    "commando_training": 1, "interrogation_techniques": 1, "diplo_training": 1, "psycho_warfare": 1,
    "form_department": 1, "decryption_boost": 2, "decryption_boost_2": 3,
    "crypto_strength": 2, "crypto_strength_2": 3,
}
EVOLVE = ("land_flamethrower_tank", "land_military_engineering_vehicles", "air_helicopter",
          "air_intercontinental_bomber", "air_mothership_aircraft", "air_axial_jet_engine")
EVOLVE_TECH = ("tech_trucks", "amphibious_mechanized_infantry_2", "sp_armored_advanced_flamethrower_tech",
               "sp_armored_engineer_tech", "sp_armored_maintenance_tech", "sp_armored_signal_tech",
               "sp_helicopter_transport_pods_tech")


def forces(u, stock, reason):
    may_raise = u.trigger("can_raise", allof(READY, 'has_template = "主力纯步师"',
                          "any_owned_state = { is_controlled_by = ROOT }", neg(flag("raise_cd"))))
    may_convert = u.trigger("can_convert", allof(READY, 'has_template = "卫戍部队"',
                            "num_divisions > 0", neg(flag("army_reorganized"))))
    may_evolve = u.trigger("can_evolve", allof(
        READY, GOT, dlc("No Step Back"), dlc("Thunder at Our Gates"),
        neg(flag("special_project_forces_evolved")),
        *["is_special_project_completed = sp:sp_" + name for name in EVOLVE],
        *["has_tech = " + name for name in EVOLVE_TECH],
        either(dlc("By Blood Alone"), block("AND", "has_tech = jet_strategic_bomber1",
               "has_tech = jet_tactical_bomber2"))))
    threshold = u.switch("evolve_reason", [
        (flag("special_project_forces_evolved"), "已进化，可以另行补库|Already evolved. Refill stock separately."),
        (neg(READY), "请先完成一键开局或快速整备|Finish standard or quick start first"),
        (neg(GOT), "需要 Götterdämmerung|Requires Götterdämmerung"),
        (neg(dlc("No Step Back")), "需要 No Step Back|Requires No Step Back"),
        (neg(dlc("Thunder at Our Gates")), "需要 Thunder at Our Gates|Requires Thunder at Our Gates")],
        "需要陆空特研与对应科技，点击查看|Open to check required projects and technology")
    u.page(2, 2, "军事整备|Military preparations", rows=[
        Row("预设装备与编制|Designs and templates", "预设设计与八套编制，保留已有同名模板|Designs and 8 templates. Keep matching names.",
            12, DRAFT, "tank", ref("needs_designs"), "八套预设编制就绪|All eight templates are present", locked_tag="已完成|Done"),
        stock_row(stock, reason),
        Row("军工机构|Military manufacturers", "配置路线或增加资金与规模|Set traits or increase funds and size",
            50, NORMAL, "factory", AAT, "需要 Arms Against Tyranny|Requires Arms Against Tyranny"),
        Row("组建 24 个步兵师|Raise 24 infantry divisions", "在一个自有受控州生成主力纯步师|Deploy in a random owned and controlled state",
            51, DRAFT, "army_support", may_raise,
            u.switch("raise_reason", [(flag("raise_cd"), "组建冷却两天|Two-day cooldown"),
                     (neg(READY), "请先完成一键开局或快速整备|Finish standard or quick start first"),
                     (neg('has_template = "主力纯步师"'), "请先补齐「主力纯步师」编制|Create or repair the infantry template")],
                     "没有自有且受控的州|No owned and controlled state")),
        Row("一键骷髅师|Veteran training", "陆军被动获取经验 7 天，需推进时间|Rapid passive XP for 7 days. Unpause to train.",
            seq("add_timed_idea = { idea = PRC_OCS_skull_divisions days = 7 }",
                u.note(50, "§G已开启 7 天训练§!  推进时间后生效|§GTraining active for 7 days.§! Unpause to train.")),
            ACT, "military", neg(TRAINING), "训练进行中，结束后可以再次开启|In training. Available again after it ends.",
            locked_tag="进行中|Active"),
        Row("进化特研编制|Evolve special designs",
            u.switch("evolve_status", [(may_evolve, "新建 4 套编制，相关旧设计将退役|4 templates. Retires older designs.")], threshold),
            52, u.switch("evolve_tag", [(may_evolve, DRAFT)], "条件|Details"), "tank"),
        # A safe review step prevents a double-click on row 7 from reaching Confirm.
        Row("改编现役陆军|Convert all field divisions", "所有现役陆军改用「卫戍部队」编制|All divisions will use the garrison template",
            53, "慎用|Caution", "reorganize_irregulars", may_convert,
            u.switch("convert_reason", [(flag("army_reorganized"), "已经改编过现役陆军|Field divisions already converted"),
                (neg(READY), "请先完成开局|Complete setup first"),
                (neg('has_template = "卫戍部队"'), "请先补齐「卫戍部队」编制|Create or repair the garrison template")],
                "没有可改编的陆军师|No field divisions"), danger=True)
    ])
    u.confirm(51, 2, 2, "组建 24 个步兵师|Raise infantry",
              "按当前「主力纯步师」编制，在随机一个自有且受控的州部署 24 个师。请求满经验、满人力、满装备。\n\n§Y若你改过同名编制，部队也会按改后的编制组建。§!\n\n不改编其他部队。两天后可再次组建。|Deploy 24 divisions in a random owned and controlled state. Requests full experience, manpower and equipment.\n\n§YUses the current 主力纯步师 template, including any edits you made.§!\n\nDoes not convert existing units. Two-day cooldown.",
              seq(fx("raise_24_infantry_divisions"),
                  mark("raise_cd", 2), 2, u.note(51, "已请求组建 24 师  ·  请查看部署地|24 divisions requested. Check deployment.")),
              may_raise, "组建 24 师|Raise 24 divisions")
    evolve_info = u.switch("evolve_info", [(may_evolve, "§G已满足进化条件§!|§GReady to evolve§!")], threshold)
    u.confirm(52, 2, 2, "进化特研编制|Evolve special designs", (
        f"{evolve_info}\n\n需要喷火坦克、装甲工程车、直升机、洲际轰炸机、空天母舰、轴流喷气发动机。\n\n另需卡车、两栖机械化 II、先进喷火器、装甲工程维修通信和直升机吊舱科技。无 BBA 时还需两种喷气轰炸机。\n\n§Y新增 4 套编制，相关旧设计退役。库存另补。§!",
        f"{evolve_info}\n\nRequires flame tanks, engineering vehicles, helicopters, intercontinental bombers, motherships and axial jet engines.\n\nNeeds trucks, amphibious mechanized II, advanced flame, engineer, maintenance and signal tanks, transport pods and two jet bombers without BBA.\n\n§Y4 templates. Older designs retired. Stock separate.§!"),
        seq(fx("evolve_special_project_forces"), 2, u.note(52, "进化已执行，请另行补库|Evolution applied. Refill stock separately.")),
        may_evolve, "确认进化|Evolve")
    u.page(53, 2, "改编现役陆军|Convert field divisions", 2, [
        Row("检查改编范围|Review scope", "执行前请另存游戏，改编无法撤回|Save first. This conversion is irreversible.",
            54, DRAFT, "reorganize_irregulars", may_convert, danger=True)],
        info="§R全部现役陆军§!都会尝试换成「卫戍部队」。\n\n进攻师、装甲师与特种部队也在范围内。人力、装备和战斗力可能大幅变化。\n\n不想动现有军队，请直接返回。|§REvery field division§! is a target, including armored units and special forces.\n\nManpower, equipment and combat strength may change substantially.\n\nGo back to keep your existing army.")
    u.confirm(54, 2, 53, "改编现役陆军|Convert field divisions",
        "§R目标为本国全部现役陆军。§!\n\n当前控制的师数　[?num_divisions|0]\n目标编制　卫戍部队\n\n锁定或特殊单位可能无法转编。改编会影响装备、人力与战斗力，无法在本 MOD 内撤销。|§RTargets all field divisions in your army.§!\n\nDivisions under control   [?num_divisions|0]\nTarget template   卫戍部队 (Garrison)\n\nSome locked units may be exempt. Manpower, equipment and combat strength will change. Cannot be undone.",
        seq(fx("reorganize_all_divisions"), 2, u.note(53, "已请求改编现役陆军|Field conversion requested.")),
        allof(may_convert, check("units_preview", "num_divisions")), "改编全部现役陆军|Convert all divisions",
        enter=setv("units_preview", "num_divisions"),
        final="§R将尝试改编全部现役陆军§!\n\n当前控制 [?PRC_OCS_units_preview|0] 个师。目标为卫戍部队，装甲与特种部队也在范围内。锁定单位可能保留原编制。\n\n装备、人力与战斗力可能剧变，无法撤销。|§RConvert your entire field army§!\n\n[?PRC_OCS_units_preview|0] divisions under control. Armor and special forces are included. Locked units may keep their template.\n\nGarrison conversion is irreversible. Manpower, equipment and combat power can change drastically.")
    manufacturers(u)


def manufacturers(u):
    route = allof(AAT, neg(READY), neg(flag("routes_done")))
    funds = allof(AAT, READY, neg(flag("mio_cd")))
    u.page(50, 2, "军工机构|Manufacturers", 2, [
        Row("预设军工路线|Preset traits", "为适用机构设置预设路线|Configure eligible manufacturers",
            55, DRAFT, "factory", route, "开局或军工预设已执行|Already covered by setup or preset"),
        Row("资金与规模|Funds and size", "每个机构资金 +100 000，规模 +20|Funds +100,000 and size +20 per organization",
            56, DRAFT, "fundraising", funds, u.switch("mio_reason", [
                (neg(READY), "请先完成一键开局或快速整备|Finish standard or quick start first")],
                "两天后可再次追加|Two-day cooldown"))],
        info="军工路线可单独配置。开局会跳过已配置的路线。追加资金和规模不会重新选路线。|Setup skips traits already applied here. Increasing funds and size does not reapply traits.")
    u.confirm(55, 2, 50, "预设军工路线|Preset traits",
              "为当前适用的军工机构配置特质路线，优先采用已有的人工选择。\n\n§Y可能影响你原先的选择，且不会重复执行。§!|Set traits on eligible manufacturers. Hand-picked routes take priority.\n\n§YMay affect your existing choices. Runs once.§!",
              seq(fx("apply_routes"), 50, u.note(55, "已配置适用的军工路线|Eligible manufacturers configured.")), route)
    u.confirm(56, 2, 50, "资金与规模|Funds and size",
              "为本国军工机构分别请求资金 +100 000、规模 +20。\n\n受游戏上限影响。两天后可再次追加。|Request +100,000 funds and +20 size for each manufacturer.\n\nGame caps apply. Two-day cooldown.",
              seq(fx("maximize_mios"), mark("mio_cd", 2), 50, u.note(56, "资金与规模已追加|Funds and size requested.")), funds)


def agency(u):
    full = u.trigger("agency_full", allof(*["has_done_agency_upgrade = upgrade_" + k for k in UPGRADES]))
    ready = allof(LAR, neg(AGENCY))
    need = "需要 La Résistance|Requires La Résistance"
    summary = u.switch("intel", [
        (neg(LAR), need),
        (neg(AGENCY), "先组建机构，随后在下方的原版决议行升级。|Create the agency to reveal the upgrade decision below."),
        (full, "§G全部五个分支已升满。§!\n\n机构与部门按游戏实际状态判断。|§GAll five branches fully upgraded.§!\n\nThe panel reads the agency's actual status."),
        (flag("intel_upgrades_done"), "升级指令已发出。推进一天后检查部门状态。|Upgrades requested. Advance one day to check status.")],
        "§Y下一步　升满机构部门§!\n\n点击面板下方的决议，升级情报、防御、行动、特工训练和密码部门。已升满的部门会跳过。\n\n原版会逐项弹出完成通知，可按回车关闭。|§YNext step   Upgrade all departments§!\n\nUse the decision below this panel to upgrade intelligence, defense, operations, training and cryptology. Finished upgrades are skipped.\n\nThe game displays upgrade notifications. Press Enter to dismiss.")
    u.page(6, 6, "情报机构|Intelligence agency", rows=[
        Row("组建情报机构|Create agency", "建立机构，不替你招募特工|Create the agency without recruiting operatives",
            57, DRAFT, "intelligence_operation", ready,
            u.switch("intel_reason", [(neg(LAR), need)], "情报机构已建立|Agency already exists"))],
        info=summary)
    u.confirm(57, 6, 6, "组建情报机构|Create agency",
              "立即组建情报机构。机构存在后才可升级五个部门。\n\n不会招募特工、开始行动或更改密码目标。|Create an agency now. Department upgrades become available once it exists.\n\nNo operatives are recruited and no operations are started.",
              seq("create_intelligence_agency = yes", 6,
                  scope(AGENCY, seq(mark("intel_agency_created"), u.note(57, "§G已建立情报机构§!|§GAgency created.§!"))),
                  block("else", u.note(58, "未检测到机构，请推进时间后复查|Agency not detected. Check after unpausing."))), ready)
