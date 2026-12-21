"""Technology, doctrines and specializations. Years are mutually independent."""
from .core import ACT, DRAFT, GOT, READY
from .panel import NORMAL, Row, allof, either, flag, fx, mark, neg, seq

TRACKS = {
    "land": ("陆军|Army", "infantry combat_support armor operations", "army_support"),
    "naval": ("海军|Navy", "capital_ships carriers screens submarines", "naval"),
    "air": ("空军|Air force", "fighter_aircraft strike_aircraft medium_aircraft heavy_aircraft", "air"),
    "special_forces": ("特种部队|Special forces", "special_forces_first special_forces_second", "military"),
}
SPECIALIZATIONS = ("land", "naval", "air", "nuclear")


def technology(u):
    preset = neg(either(READY, flag("tech_done")))
    doctrine = neg(either(READY, flag("doctrine_done")))
    spirits = neg(either(READY, flag("spirits_done")))
    year = lambda y: allof(preset, neg(flag(f"year_{y}")))
    years = range(1936, 1946)
    some_year = u.trigger("year_available", allof(preset, either(*(neg(flag(f"year_{y}")) for y in years))))
    done = "已应用预设，不再重复覆盖|Preset already applied"
    u.page(1, 1, "科技与学说|Research and doctrines", rows=[
        Row("全套预设科技|Research presets", "应用本 MOD 的完整科技清单|Research the full mod selection",
            20, DRAFT, "research", preset, done, accent=True),
        Row("按年份研究|Research by year", "1936 至 1945，每次只研究所选年份|1936 to 1945, one group at a time",
            21, NORMAL, "research", some_year, "已应用全部年度预设|Year groups already covered"),
        Row("预设学说|Doctrine presets", "替换四类学说和对应次级路线|Replace grand doctrines and subdoctrines",
            22, DRAFT, "military", doctrine, done),
        Row("军种精神|Service spirits", "应用陆海空三军的预设精神|Set army, navy and air force spirits",
            23, DRAFT, "army_support", spirits, done),
        Row("学说精通|Doctrine mastery", "为已激活的学说路线增加 100 精通|Add 100 mastery per active track",
            24, NORMAL, "political_address"),
        Row("科研突破点|Breakthroughs", "为一种专精或四种专精各加 1 点|Add one point to one or all specializations",
            25, NORMAL, "operation", GOT, "需要 Götterdämmerung|Requires Götterdämmerung"),
    ], note="分项应用过的预设，开局时将跳过|Standard and quick start skip completed presets.")
    u.confirm(20, 1, 1, "全套预设科技|Research presets",
              "一次应用完整科技清单，包括年度分组未列出的旧式装备科技。\n\n仅处理预设科技，按本体和内容包实际可用情况生效。不会更改学说、军种精神、顾问或特殊科研项目。\n\n§Y本次研究不可撤销。§!|Research the full mod list, including legacy equipment outside the year groups.\n\nAvailability depends on the game and DLC. Doctrines, spirits, advisors and special projects stay unchanged.\n\n§YResearch cannot be undone.§!",
              seq(fx("research_all"), mark("tech_done"), 1, u.note(20, "§G已应用全套预设科技§!|§GResearch presets applied.§!")),
              preset, "确认研究|Research")
    grid = []
    for i, y in enumerate(years):
        title = {1936: "1936 及以前|1936 and earlier", 1945: "1945 及以后|1945 and later"}.get(y, str(y))
        num = 30 + i
        caption = u.switch(f"year_{y}", [(flag(f"year_{y}"), f"§g{y}  已研究§!|§g{y}  Done§!")], title)
        grid.append(Row(caption, "", num, enabled=year(y)))
        u.confirm(num, 1, 21, title,
                  f"研究 §Y{y}§! 年度组的科技，其他年份保持原状。\n\n1936 收录更早的项目，1945 收录更晚的项目。年度分组不含全套预设里的部分旧式装备科技。\n\n§Y研究不可撤销。§!|Research only the §Y{y}§! group. Other years are unchanged.\n\n1936 includes earlier years and 1945 includes later ones. Year groups omit some legacy equipment from the full preset.\n\n§YResearch cannot be undone.§!",
                  seq(fx(f"research_year_{y}"), mark(f"year_{y}"), 21,
                      u.note(30 + i, f"§G已应用 {y} 年度组§!|§G{y} group applied.§!")),
                  year(y), "确认研究|Research")
    u.page(21, 1, "按年份研究|Research by year", 1, grid=grid,
           note="一次只研究一组，其他年份不变|Each selection covers just one group.")
    u.confirm(22, 1, 1, "预设学说|Doctrine presets",
              "§Y将替换已有的学说和次级路线。§!\n\n陆军　优势火力\n海军　基地打击\n空军　战场支援\n特种部队　质量优先\n\n次级路线按游戏可用槽位生效，不额外给予精通。|§YReplaces current doctrines and subdoctrines.§!\n\nArmy   Superior Firepower\nNavy   Base Strike\nAir force   Battlefield Support\nSpecial forces   Quality\n\nSubdoctrines use available slots. No extra mastery.",
              seq(fx("configure_doctrines"), mark("doctrine_done"), 1,
                  u.note(22, "§G预设学说已应用§!  可单独追加精通|§GDoctrines applied.§! Mastery is separate.")), doctrine)
    u.confirm(23, 1, 1, "军种精神|Service spirits",
              "§Y将替换现有的对应军种精神。§!\n\n陆军与海军各 3 项，空军 2 项。\n配置包含陆军直接火力支援和海军舰队防御。\n\n本操作不会替你选择学说。|§YReplaces existing spirits in the affected slots.§!\n\nThree army and three navy spirits plus two air force spirits. Includes Direct Fire Support and Fleet Defense.\n\nDoes not choose doctrines for you.",
              seq(fx("configure_spirits"), mark("spirits_done"), 1,
                  u.note(23, "§G已应用军种精神§!|§GSpirits applied.§!")), spirits)
    mastery(u)
    breakthroughs(u)


def mastery(u):
    tracks = {name: u.trigger(f"active_{name}", either(*(
        "has_subdoctrine_in_track = " + track for track in words.split())))
        for name, (_, words, _) in TRACKS.items()}
    no_track = "请先选择对应的次级学说|Choose a subdoctrine in this branch first"
    rows = []
    for i, name in enumerate(["all", *TRACKS]):
        title, _, icon = TRACKS.get(name, ("全部激活路线|All active tracks", "", "political_address"))
        active = tracks[name] if name in tracks else either(*tracks.values())
        target = " folder = " + name if name != "all" else ""
        rows.append(Row(title, "每条已激活路线 +100 精通|+100 mastery per active track",
                        seq("add_mastery = { amount = 100" + target + " }",
                            u.note(40 + i, (
                                f"§G{title.split('|')[0]}§!  已请求增加精通，受本体上限约束",
                                f"§G{title.split('|')[-1]}§!  Mastery requested. Game caps apply."))),
                        ACT, icon, active, no_track, accent=not i))
    u.page(24, 1, "学说精通|Doctrine mastery", 1, rows,
           note="可重复追加，只影响已激活的次级学说|Repeatable. Only active subdoctrines gain mastery.")


def breakthroughs(u):
    rows = []
    for i, name in enumerate(["all", *SPECIALIZATIONS]):
        if name in TRACKS:
            title, _, icon = TRACKS[name]
        elif name == "all":
            title, icon = "四类专精|All four specializations", "research"
        else:
            title, icon = "核能|Nuclear", "operation"
        spec = "specialization_" + name if i else "all"
        rows.append(Row(title, "陆、海、空、核各 +1|+1 to land, naval, air and nuclear" if not i else
                        "当前专精 +1 突破点|+1 breakthrough point",
                        seq(f"add_breakthrough_points = {{ specialization = {spec} value = 1 }}",
                            u.note(45 + i, (
                                f"§G{title.split('|')[0]}§!  已请求增加突破点",
                                f"§G{title.split('|')[-1]}§!  Breakthrough points requested."))),
                        ACT, icon, GOT, "需要 Götterdämmerung|Requires Götterdämmerung", accent=not i))
    u.page(25, 1, "科研突破点|Breakthroughs", 1, rows,
           note="火箭项目使用空军专精，突破点可以重复追加|Rockets use air points. You can add more at any time.")
