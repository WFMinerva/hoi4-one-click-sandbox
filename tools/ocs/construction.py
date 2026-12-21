"""Building plans for the current owner and controller.

On 1.20.2.1, scalar building counts exclude orders, and omitting instant_build
finishes construction immediately. Check free slots with orders included.
Province filters see built levels. The engine clips new orders against its
current queue per province, including terrain, technology and existing ports.
"""
from .core import DRAFT, GOT
from .panel import (HEAD, HUMAN, NORMAL, PRC, YES, Row, allof, block, check, either,
                    flag, fx, go, mark, neg, ref, require, scope, seq, setv, unmark)

CONTROL = "is_controlled_by = ROOT"
OCCUPIED = neg("is_owned_by = ROOT")
PEACE = "is_demilitarized_zone = no"
LOT5 = either(flag("build_lot_5"), neg(flag("build_lot_1")))
ARMOR = "has_tech = stronghold_network_tech"
NO_REACTOR = allof(*(neg(k + " > 0") for k in (
    "commercial_nuclear_reactor", "nuclear_reactor", "nuclear_reactor_heavy_water")))
NO_GRID = allof(neg("energy_infrastructure > 0"), neg("industrial_infrastructure > 0"))
# All are on the current 1.20 map. The state pair and province controller are
# also checked at runtime. Adding the same depot twice must remain impossible.
SUPPLY = {
    325: [4501], 594: [4121], 601: [8041], 612: [4555], 617: [1703, 12601],
    618: [1708, 4849, 7693], 714: [7832, 7848, 10698], 717: [4551, 9798],
    747: [10413, 10863, 12789], 756: [1778], 757: [1991], 758: [1961],
    760: [10839], 1033: [10105], 1040: [7803],
}
TYPES = {"civilian_industry": "industrial_complex", "arms_factories": "arms_factory",
         "coastal_dockyards": "dockyard"}


def free(kind, province=None):
    target = f" province = {province}" if province else ""
    return f"free_building_slots = {{ building = {kind} size > 0 include_constructions = yes{target} }}"


def province_test(kind, level, where=""):
    return block("any_province_building_level",
                 block("province", "all_provinces = yes" + (" " + where if where else "")),
                 "building = " + kind, f"level < {level}")


def build(kind, n=1, instant=False, where=""):
    command = f"type = {kind} level = {n}"
    command += " instant_build = " + ("yes" if instant else "no")
    if where:
        command += " province = " + str(where)
    return block("add_building_construction", command)


def root(body):
    return block("ROOT", body)


def scan(test, body, occupied=False):
    return scope(allof(OCCUPIED if occupied else CONTROL, test), body,
                 "every_controlled_state" if occupied else "every_owned_state")


def inventory(key):
    # Only three simultaneous state lists are ever needed (basic construction).
    slot = {"queue_power_grids": 1, "queue_national_defenses": 2}.get(key, 0)
    return f"PRC_OCS_states_{slot}"


def previewed(key):
    return "is_in_array = { ROOT." + inventory(key) + " = THIS }"


def add(key, n=1):
    return f"add_to_variable = {{ PRC_OCS_{key} = {n} }}"


def tally(key, n=1):
    return root(add(key, n))


def named(name):
    return "PRC_OCS_" + name + "_effect"


def trigger_flags():
    # Compatibility hints for old saves. The active UI uses actual levels.
    names = (("synthetic_refinery", 2, "refinery_target_complete"),
             ("fuel_silo", 2, "fuel_silo_target_complete"),
             ("dockyard", 19, "coastal_dockyards_queued"),
             ("industrial_complex", 19, "civilian_industry_queued"),
             ("arms_factory", 19, "arms_factories_queued"))
    return seq(*(seq(scope(f"{kind} > {n}", "set_state_flag = PRC_OCS_" + key),
                     block("else", "clr_state_flag = PRC_OCS_" + key)) for kind, n, key in names))


def fort_order(kind, where):
    """Keep the rescan available after cancellation, even while paused.

    There is no queue-aware province iterator. A cached count of built forts
    cannot tell an active order from a cancelled one. The engine accepts only
    missing levels up to each province's current cap. Rechecking is idempotent.
    """
    filters = "limit_to_coastal = yes" if kind == "coastal_bunker" else ""
    eligible = allof(PEACE, "is_coastal = yes" if filters else "",
                     province_test(kind, 10, filters))
    return eligible, build(kind, 10, where=where)


def works():
    """Return eligible state predicates and the corresponding construction effects."""
    available = {}
    effects = {}

    def put(key, body):
        effects[key] = body

    def program(key, condition, body, *, prefix="", suffix="", occupied=False):
        available[key] = condition
        # Only enter from a live player command. Revalidate the scope even if
        # territory changed between preview and release.
        active = allof(previewed(key), condition)
        target = block("any_controlled_state" if occupied else "any_owned_state",
                       OCCUPIED if occupied else CONTROL, active)
        put(key, scope(allof(HUMAN, target),
                       seq(prefix, scan(active, seq(body, tally("affected")), occupied), suffix)))

    needs_slots = neg("has_state_flag = PRC_OCS_all_shared_slots_unlocked")
    put("unlock_current_state_shared_slots", scope(
        allof("is_owned_by = ROOT", CONTROL, root(HUMAN), needs_slots),
        seq("add_extra_state_shared_building_slots = 100",
            "set_state_flag = PRC_OCS_all_shared_slots_unlocked")))
    put("refresh_industrial_priority_flags", trigger_flags())
    unlock, refresh = fx("unlock_current_state_shared_slots"), fx("refresh_industrial_priority_flags")
    program("unlock_all_shared_slots", needs_slots, unlock)
    # Each type tops out at three. Absence of a free slot proves this only
    # if the specific technology is unlocked AND the shared pool has space.
    # The two factory types each cap at 20, in a shared pool of at most 25.
    pool = either(free("industrial_complex"), free("arms_factory"))
    finished = allof("synthetic_refinery > 2", "fuel_silo > 2")
    fuels = (("synthetic_refinery", "synth_oil_experiments"), ("fuel_silo", "fuel_silos"))
    covered = allof(*(either(f"{kind} > 2", allof(root("has_tech = " + tech), neg(free(kind))))
                      for kind, tech in fuels))
    priority = either(finished, allof(pool, covered))
    petro = []
    for kind, _ in fuels:
        petro.extend([scope(allof(f"{kind} < 3", free(kind)),
                            seq(build(kind, instant=True), tally("orders")))] * 3)
    program("queue_petrochemical_program", allof(neg(priority), either(needs_slots, pool)),
            seq(unlock, *petro, refresh),
            prefix="set_technology = { synth_oil_experiments = 1 fuel_silos = 1 popup = no }")
    for name, kind in TYPES.items():
        region = {"dockyard": "is_coastal = yes", "arms_factory": PEACE}.get(kind, "")
        allowed = allof(region, kind + " < 20", priority, either(needs_slots, free(kind)))
        orders = [scope(allof(root(LOT5) if i else "", kind + " < 20", free(kind)),
                        seq(build(kind), tally("orders"))) for i in range(5)]
        program("queue_" + name, allowed, seq(unlock, *orders, refresh))

    port_filter = "limit_to_naval_base = yes"
    coast_filter = "limit_to_coastal = yes"
    all_provinces = "{ all_provinces = yes }"
    ports = "{ all_provinces = yes " + port_filter + " }"
    coast = "{ all_provinces = yes " + coast_filter + " }"
    road_test = allof("infrastructure < 5", free("infrastructure"))
    air_test = allof(PEACE, "air_base < 10", free("air_base"))
    port_test = allof(PEACE, "is_coastal = yes", "naval_base > 0",
                      province_test("naval_base", 10, port_filter))
    aa_test = allof(PEACE, "anti_air_building < 5",
                    either(free("anti_air_building"), root(neg("has_tech = interwar_antiair"))))
    coastal, coastal_order = fort_order("coastal_bunker", coast)
    land, land_order = fort_order("bunker", all_provinces)
    road = either(require(road_test), require(air_test), require(port_test))
    aa = "set_technology = { interwar_antiair = 1 popup = no }"

    def transport(now):
        return seq(scope(road_test, build("infrastructure", 5, now)),
                   scope(air_test, build("air_base", 10, now)),
                   scope(port_test, build("naval_base", 10, now, ports)))

    supply = []
    supply_tests = []
    for state, provinces in SUPPLY.items():
        def missing(pid):
            return allof(root("controls_province = " + str(pid)), free("supply_node", pid))
        missing_any = either(*(require(missing(pid)) for pid in provinces))
        supply.append(block(str(state), scope(allof("is_owned_by = ROOT", CONTROL, PEACE, previewed("queue_transport_and_bases")),
            seq(*(scope(missing(pid), seq(build("supply_node", instant=True, where=pid),
                                         tally("depots"))) for pid in provinces)))))
        supply_tests.append(require(f"state = {state}", missing_any))
    put("build_target_supply_nodes", scope(allof(HUMAN, PRC), seq(*supply)))
    supply_test = require(root(PRC), PEACE, either(*supply_tests))
    program("queue_transport_and_bases", either(road, supply_test), transport(False),
            suffix=scope(PRC, fx("build_target_supply_nodes")))
    program("queue_power_grids", allof(NO_GRID, free("industrial_infrastructure")),
            build("industrial_infrastructure"))
    program("queue_national_defenses", either(require(aa_test), require(coastal)),
            seq(scope(aa_test, build("anti_air_building", 5)),
                scope(coastal, coastal_order)), prefix=aa)
    program("develop_occupied_territory", either(road, require(aa_test)),
            seq(transport(True), scope(aa_test, build("anti_air_building", 5, True))),
            prefix=aa, occupied=True)
    program("queue_fortresses", land, land_order)
    program("queue_strongholds", allof(PEACE, root(allof(GOT, ARMOR)), "stronghold_network < 1",
                                        free("stronghold_network")), build("stronghold_network"))

    # Require ALL existing ports in the state to satisfy the level-8 condition
    # before asking the engine to place one hub at each eligible port.
    hub = allof(PEACE, "is_coastal = yes", "naval_base > 0",
                neg(province_test("naval_base", 8, port_filter)),
                province_test("naval_supply_hub", 1, port_filter))
    # The build menu may grant the commercial technology with Götterdämmerung.
    # A nuclear project or a reward must never grant that tech by calling here.
    commercial = allof(root(GOT), NO_REACTOR, free("commercial_nuclear_reactor"))
    normal = allof(NO_REACTOR, free("nuclear_reactor"))
    # With the project locked, 1.20.2.1 reports zero free reactor slots.
    # Only this command can grant the missing technology. For its preview
    # test the same shared pool through both factory types. Each type caps
    # at 20 and the pool caps at 25, so they cannot both be capped with a
    # spare slot. Retest the real reactor after granting the technology.
    future = allof(root(allof(GOT, neg("has_tech = commercial_nuclear_reactor_tech"))),
                   NO_REACTOR, pool,
                   either(root(neg("has_tech = nuclear_reactor")), free("nuclear_reactor")),
                   either(root(neg("has_tech = nuclear_reactor_heavy_water")),
                          free("nuclear_reactor_heavy_water")))
    major = either(require(hub), require(commercial), require(normal), require(future))
    program("queue_major_structures", major,
            seq(scope(hub, seq(build("naval_supply_hub", where=ports), tally("hub_states"))),
                scope(commercial, seq(build("commercial_nuclear_reactor"), tally("reactors"))),
                scope(normal, seq(build("nuclear_reactor"), tally("reactors")), "else_if")),
            prefix=scope(GOT, "set_technology = { commercial_nuclear_reactor_tech = 1 popup = no }"))
    return available, effects


def construction(u):
    predicates, orders = works()
    tests = {k: u.trigger("state_" + k, v) for k, v in predicates.items()}
    rows = {}
    tally_on_page = {3: [], 60: [], 61: [], 62: []}
    lot = u.switch("lot", [(LOT5, "每州 5 座|5 per state")], "每州 1 座|1 per state")
    default_reason = "无合格州或已安排，变动后请点刷新|No eligible state. Use Refresh after changes."
    default_note = "仅限自有且受控的州  ·  队列变动后点刷新|Owned and controlled states. Refresh after changes."

    def reset():
        return seq(*(setv(key, 0) for key in ("affected", "orders", "reactors", "hub_states", "depots")))

    def scan_targets(k, freeze=False):
        start = "clear_array = " + inventory(k) if freeze else ""
        remember = ("add_to_array = { ROOT." + inventory(k) + " = THIS }") if freeze else ""
        return seq(start, setv(k + "_n", 0), scan(tests[k], seq(remember, tally(k + "_n")),
                                                k == "develop_occupied_territory"))

    def plan(page, num, key, title, detail, icon, help_text, *, label="确认安排|Queue orders",
             tag=DRAFT, receipt="", reason=default_reason, extra=YES, accent=False):
        # Page-local candidate counts keep GUI hover and normal ticks O(1).
        # A fresh scan on preview allows cancellation and reconquest recovery.
        count = f"[?PRC_OCS_{key}_n|0]"
        ready = allof(extra, check(key + "_n", 0, ">"))
        recheck = block("any_controlled_state" if key == "develop_occupied_territory" else "any_owned_state",
                        OCCUPIED if key == "develop_occupied_territory" else CONTROL, previewed(key), tests[key])
        tally_on_page[page].append(scan_targets(key))
        rows[key] = Row(title, detail, num, tag, icon, ready, reason, accent=accent)
        provincial = key in ("queue_transport_and_bases", "queue_national_defenses",
                             "queue_fortresses", "queue_major_structures")
        summary = receipt or ("已核查 [?PRC_OCS_affected|0] 州  ·  只补缺额，请查看队列|"
                              "Checked [?PRC_OCS_affected|0] states. See Construction.")
        u.confirm(num, 3, page, title, help_text,
                  seq(reset(), fx(key), page, u.note(num, summary)),
                  allof(ready, recheck), label, enter=scan_targets(key, freeze=True),
                  caption=(f"核查 {count} 州|Check {count}" if provincial
                           else f"候选 {count} 州|{count} eligible"))

    plan(60, 71, "unlock_all_shared_slots", "增加共享槽位|Expand building slots",
         "每州仅一次，申请额外 100 个共享槽|Request 100 extra shared slots per state once",
         "construction",
         "每个未处理的自有受控州申请增加 100 个共享槽位。实际开放数由游戏上限决定。\n\n石化和工厂操作也会在需要时执行此步骤，不会重复增加。|Request 100 extra shared slots in each new owned and controlled state. The game caps usable slots.\n\nRefineries and factories also request this once when needed.",
         label="增加槽位|Expand slots", receipt="已请求增槽  ·  [?PRC_OCS_affected|0] 州|Slot expansion requested in [?PRC_OCS_affected|0] states.")
    plan(60, 72, "queue_petrochemical_program", "石化与储油|Refineries and silos",
         "补足合成炼油厂与储油罐各 3 座|Top up to 3 refineries and 3 silos per state", "industry",
         "§Y即时建设§!\n\n先研究合成油实验和储油罐科技，再为目标州补开共享槽位。优先炼油厂，其次储油罐，每州各 3 座，保留已排队部分。\n\n槽位不足时只补能容纳的部分。|§YInstant construction§!\n\nResearch oil experiments and fuel silos, then unlock slots where needed. Top up to 3 refineries, then 3 silos per state. Existing orders count toward the goal.\n\nLimited by available slots.",
         label="确认补建|Build now", tag="即时|Instant",
         receipt="即时补建请求 [?PRC_OCS_orders|0] 座  ·  槽位不足时可重试|[?PRC_OCS_orders|0] instant orders. Retry when space is free.", accent=True)
    titles = {"civilian_industry": ("民用工厂|Civilian factories", "factory"),
              "arms_factories": ("军用工厂|Military factories", "merge_plant_materiel"),
              "coastal_dockyards": ("海军船坞|Dockyards", "naval")}
    for i, (name, kind) in enumerate(TYPES.items()):
        title, icon = titles[name]
        ship = kind == "dockyard"
        area = ("自有受控沿海州" if ship else "自有受控州", "owned coastal states" if ship else "owned states")
        if kind == "arms_factory":
            area = ("自有受控州，跳过非军事区", "owned states outside demilitarized zones")
        plan(60, 73 + i, "queue_" + name, title,
             ("合格沿海州排队，每州目标上限 20 座|Coastal states only. Up to 20 per state." if ship else
              "合格州排队，每州目标上限 20 座|Queue up to 20 per eligible state"), icon,
             (f"§Y{lot}§!\n\n范围　{area[0]}。石化和储油均须达到 3 座，含在建。\n\n每州上限 20 座，受共享槽位限制。\n每次排一批，槽位不足时只补可容纳的数量。\n\n可在工业页调整批量。",
              f"§Y{lot}§!\n\nTargets controlled {area[1]} with at least 3 refineries and 3 silos, including orders.\n\nQueue one batch, up to 20 of this type per state and subject to available slots. Completion takes time.\n\nChange the batch size in Industry."),
             tag=lot, receipt="已请求排队 [?PRC_OCS_orders|0] 座  ·  涉及 [?PRC_OCS_affected|0] 州|[?PRC_OCS_orders|0] orders across [?PRC_OCS_affected|0] states.",
             reason=("需要沿海州、石化储油各 3 座和空槽|Needs coast, 3 refineries, 3 silos and free slots" if ship else
                     "需石化储油各 3 座和空槽，跳过非军事区|Needs 3 of each and space outside a DMZ" if kind == "arms_factory" else
                     "需石化储油各 3 座和空槽，变动后点刷新|Needs 3 of each and space. Refresh after changes."))
    plan(61, 76, "queue_transport_and_bases", "交通与基地|Transport and bases",
         "基建、机场与现有港口，中共另补指定补给站|Infrastructure, airfields and existing ports", "train",
         "自有受控州排队建设基础设施至 5、机场至 10，已有港口逐个补至 10。\n\n中共另检查 23 个指定地点，仅在自有、受控且有空位时即时补建补给站。\n\n不会铺设铁路或新开港口。|Queue infrastructure to 5, air bases to 10 and existing ports to 10.\n\nPRC also checks 23 fixed sites and builds missing supply hubs immediately where owned, controlled and eligible.\n\nNo railways or new ports.",
         receipt="已核查 [?PRC_OCS_affected|0] 州  ·  即时补给站请求 [?PRC_OCS_depots|0] 座|Checked [?PRC_OCS_affected|0] states. [?PRC_OCS_depots|0] instant hub orders.")
    plan(61, 77, "queue_power_grids", "大容量电网|High-capacity grids",
         "每州最多一座，保留已有两种电网|Skip either existing grid, including orders", "electricity",
         "为没有任一电网且有可用共享槽位的州安排大容量电网。\n\n每州最多一座，不拆除已有的强化电网。|Queue one high-capacity grid in each eligible state with a free shared slot.\n\nSkips either existing or queued grid. Never replaces a reinforced grid.")
    plan(62, 78, "queue_national_defenses", "防空与海防|Air and coastal defenses",
         "防空炮至 5，沿海省份海岸要塞至 10|Anti-air to 5 and coastal forts up to 10", "coastal_fortification",
         "先补防空科技，再安排防空炮至 5 级、沿海省份的海岸要塞至 10 级。\n\n非军事区跳过。实际等级受科技和地形限制。|Grant basic anti-air technology and queue anti-air to level 5 and coastal forts up to level 10.\n\nSkips demilitarized zones. Terrain and technology caps apply.")
    plan(62, 79, "queue_fortresses", "陆上要塞|Land forts",
         "按省排队，科技和地形允许时最高 10 级|Per province. Terrain and technology caps apply.", "fortification",
         "§Y逐省安排陆上要塞§!\n\n跳过非军事区。目标 10 级，科技与地形可能使实际可建等级更低。\n\n大国会产生较长的队列。可重复核查，已有和在建部分不追加。不建设州级要塞群。|§YQueue land forts in every eligible province.§!\n\nSkips demilitarized zones. The target is 10 but terrain and technology may impose a lower cap.\n\nLarge countries can generate long queues. Rechecking skips existing orders. No stronghold networks.")
    plan(62, 80, "queue_strongholds", "州级要塞群|Stronghold networks",
         "每州 1 座，占共享槽，跳过非军事区|One shared slot per state. No demilitarized zones.", "mountain_fortification",
         "§Y每州至多一座§!\n\n必须拥有并控制该州、非军事区以外、有空余共享槽位、已解锁要塞群科技。\n\n已建和在建都会跳过，不另建陆上要塞。|§YAt most one per state.§!\n\nRequires ownership, control, a free shared slot, stronghold technology and a non-demilitarized state.\n\nSkips existing and queued networks. No land forts.",
         reason=u.switch("stronghold_reason", [(neg(GOT), "需要 Götterdämmerung|Requires Götterdämmerung"),
                      (neg(ARMOR), "缺要塞群科技，可在下方前往陆军特研|Missing tech. See land projects below.")], default_reason),
         extra=allof(GOT, ARMOR))
    plan(62, 81, "queue_major_structures", "大型设施|Major structures",
         "海军补给中心与反应堆，保护共用槽|Naval supply hubs and reactors", "industry",
         "在现有港口均达 8 级的合格沿海州安排海军补给中心。\n\n有 Götterdämmerung 时授予民用堆科技，优先排民用堆。否则仅在普通堆可建时安排。\n\n三类反应堆共用一槽。已建或在建均保留，缺空槽跳过。|Queue naval supply hubs in coastal states where all existing ports reach level 8.\n\nWith Götterdämmerung, grant commercial reactor technology and prefer it. Otherwise queue a normal reactor where available.\n\nAll three reactors share a slot. Skip existing or queued reactors and full states.",
         receipt="补给中心核查 [?PRC_OCS_hub_states|0] 州  ·  反应堆请求 [?PRC_OCS_reactors|0] 座|Hub checks in [?PRC_OCS_hub_states|0] states. [?PRC_OCS_reactors|0] reactor orders.")
    plan(3, 82, "develop_occupied_territory", "开发占领区|Develop occupied territory",
         "仅对控制且不拥有的州补建基础设施|Instant works in controlled foreign states only", "colonial_administration",
         "§Y仅控制但未拥有的州，即时补建。§!\n\n补基础防空科技。基础设施与防空炮至 5，机场和已有港口至 10，受当地条件限制。\n\n不改共享槽位、工厂、顺从度或抵抗度。|§YInstant construction only in controlled foreign states.§!\n\nGrant basic anti-air tech. Infrastructure and anti-air to 5, airfields and existing ports to 10 where permitted.\n\nNo factories, extra slots, compliance or resistance changes.",
         label="确认补建|Build now", tag="即时|Instant",
         receipt="占领区补建请求 [?PRC_OCS_affected|0] 州|Instant development requested in [?PRC_OCS_affected|0] occupied states.")

    combo = ("queue_transport_and_bases", "queue_power_grids", "queue_national_defenses")
    counts = seq(*(scan_targets(k, freeze=True) for k in combo))
    possible = either(*(check(k + "_n", 0, ">") for k in combo))
    eligible = block("any_owned_state", CONTROL, either(*(require(previewed(k), tests[k]) for k in combo)))
    tally_on_page[3].append(counts)
    c1, c2, c3 = (f"[?PRC_OCS_{k}_n|0]" for k in combo)
    u.confirm(70, 3, 3, "基础建设组合|Basic construction", (
        f"§Y交通与基地§!　{c1} 州　基建、机场与现有港口\n§Y大容量电网§!　{c2} 州　跳过已有电网\n§Y防空与海防§!　{c3} 州　补防空科技及海岸要塞\n\n同一州可核查多项，仅补缺额。中共另即时补指定补给站。\n\n不含工厂、陆上要塞、州级要塞群、反应堆与占领区。",
        f"§YTransport and bases§!   {c1} states\n§YHigh-capacity grids§!   {c2} states\n§YAnti-air and coasts§!   {c3} states\n\nChecks can overlap. Skips queued levels. Includes basic anti-air tech. PRC also receives missing fixed supply hubs instantly.\n\nNo factories, land forts, stronghold networks, reactors or occupied territory."),
        seq(reset(), *(fx(k) for k in combo), 3,
            u.note(70, "已核查 [?PRC_OCS_affected|0] 州次  ·  即时补给站 [?PRC_OCS_depots|0] 座|[?PRC_OCS_affected|0] state checks. [?PRC_OCS_depots|0] instant hub requests.")),
        allof(possible, eligible), "确认安排|Queue orders", enter=counts)
    u.page(3, 3, "建设|Construction", rows=[
        Row("基础建设组合|Basic construction", "交通与基地、大容量电网、防空与海防|Transport, bases, grids, anti-air and coastal forts",
            70, DRAFT, "construction", possible, default_reason, accent=True),
        Row("工业生产|Industry", "共享槽位、石化储油、工厂与船坞|Slots, refineries, silos, factories and dockyards",
            60, lot, "factory"),
        Row("交通与电网|Transport and power", "基建、机场、港口与大容量电网|Infrastructure, airfields, ports and power grids",
            61, NORMAL, "train"),
        Row("防御与大型设施|Defenses and structures", "防空海防、两类要塞、海军补给中心与反应堆|Forts, air defense, naval supply hubs and reactors",
            62, NORMAL, "fortification"),
        Row("建设加速|Construction speed", "全国与补给站分开计时|Separate national and supply hub timers",
            7, "365 天|365 days", "construction"), rows["develop_occupied_territory"]],
        refresh=True, enter=seq(*tally_on_page[3]), note="撤销施工后点右上方刷新，再选要补的工程|After canceling orders, refresh to check for gaps.")
    u.page(60, 3, "工业生产|Industry", 3, [
        Row("调整每州批量|Batch size", "切换 1 或 5 座，仅影响工厂与船坞|Toggle 1 or 5. Applies to factories and dockyards.",
            seq(scope(LOT5, seq(mark("build_lot_1"), unmark("build_lot_5"))),
                block("else", seq(mark("build_lot_5"), unmark("build_lot_1"))),
                u.note(60, "已切换为 " + lot + "|Batch set to " + lot)), lot, "construction"),
        rows["unlock_all_shared_slots"], rows["queue_petrochemical_program"],
        *(rows["queue_" + n] for n in TYPES)],
        refresh=True, enter=seq(*tally_on_page[60]), note="石化与储油各 3 座后可造厂，撤销施工后点刷新|3 of each first. Refresh after canceling orders.")
    u.page(61, 3, "交通与电网|Transport and power", 3, [
        rows["queue_transport_and_bases"], rows["queue_power_grids"]], refresh=True, enter=seq(*tally_on_page[61]),
        info="排队后可在原版建设界面调整顺序，或从建设页开启加速。\n\n按省核查已有港口，已排队部分不重复添加。|Change priorities in the construction queue or activate a boost from Build.\n\nOnly existing ports are checked. Queued levels are skipped.",
        note=default_note)
    u.page(62, 3, "防御与大型设施|Defenses and structures", 3, [
        rows["queue_national_defenses"], rows["queue_fortresses"], rows["queue_strongholds"],
        rows["queue_major_structures"],
        Row("前往陆军特研|Land projects", "查看整组陆军项目，包含州级要塞群|Review the land group, including strongholds",
            207, DRAFT, "research", show=allof(GOT, neg(ARMOR)))],
        refresh=True, enter=seq(*tally_on_page[62]), note="按省可重复核查，已排队和达到上限的部分不追加|Recheck provinces. Queued and capped levels are skipped.")
    u.page(7, 3, "建设加速|Construction speed", 3,
           info="§Y点击下方相应决议最右侧的勾选按钮§!\n\n全国建设　17 类工程 +5000%，含补给站。\n补给站专项　仅补给站 +1000%。\n\n两项各持续365天，分别计时。\n不会自动铺设铁路。民用核反应堆、海军补给中心和州级要塞群不享受加速。\n\n§g生效中的决议会保留在面板下方。§!|§YClick the check mark on a decision below.§!\n\nNationwide   +5000% for 17 types, including supply hubs.\nSupply hubs   +1000% for supply hubs only.\n\nEach lasts 365 days on its own timer. No automatic railways. Commercial reactors, naval supply hubs and stronghold networks are excluded.\n\n§gActive decisions stay below the panel.§!",
           note="计时与再次启用以原版决议为准|The game manages both timers and cooldowns.")
    return {"common/scripted_effects/PRC_OCS_construction_effects.txt":
            HEAD + "\n\n".join(block(named(k), v) for k, v in orders.items()) + "\n"}
