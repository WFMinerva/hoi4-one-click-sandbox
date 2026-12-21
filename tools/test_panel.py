"""Independent checks of generation, event defaults and the shipping tree.

Run with python -m unittest tools.test_panel. Uses no Steam installation,
publishing credentials, network services or real player profiles.
"""
from __future__ import annotations

import itertools
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_release as release
from tools import generate_panel, generate_selftest_effects as suite, publish_workshop
from tools import validate_mod as check
from tools.ocs import panel as ui, projects as sp
from tools.ocs.legacy import CHOICE_IDS, MOVED, NATIVE, NOTICES, REDIRECT


class PanelCompilerTests(unittest.TestCase):
    def test_manifest_matches_checked_in_game_files(self):
        compiled = {**generate_panel.build(), **sp.Compiler().compile(), suite.TARGET: suite.render()}
        # Compilers never write to the working tree during tests. The check
        # includes BOM bytes, so losing a language marker fails as well.
        for name, data in compiled.items():
            with self.subTest(path=name):
                path = ui.ROOT / name
                self.assertTrue(path.read_text(encoding="utf-8") == data, name)
                self.assertEqual(data.startswith("\ufeff"), path.suffix == ".yml")
                self.assertIn(path.relative_to(ui.ROOT).parts[0], release.MOD_ITEMS)

    def test_compiler_rejects_duplicate_and_dangling_pages(self):
        panel = ui.Panel()
        panel.page(0, 0, "A|B", 1)
        with self.assertRaisesRegex(ValueError, "Duplicate page"):
            panel.page(0, 0, "C|D")
        with self.assertRaisesRegex(ValueError, "Missing page"):
            panel.compile_views()

    def test_widgets_fit_inside_category(self):
        button = ui.Row("选择|Choose", "", 0)
        for kwargs in (
            {"rows": [button] * 8}, {"grid": [button] * 13},
            {"pager": [button] * 4}, {"rows": [button] * 6, "pager": [button]},
            {"grid": [button], "rows": [button]}, {"rows": [button], "ok": button},
        ):
            panel = ui.Panel()
            panel.page(0, 0, "a", **kwargs)
            with self.subTest(layout=tuple(kwargs)), self.assertRaises(ValueError):
                panel.compile_views()

    def test_dynamic_text_and_receipt_collisions(self):
        panel = ui.Panel()
        panel.switch("current", [(ui.YES, "开|Open")])
        with self.assertRaises(ValueError):
            panel.switch("current", [])
        panel.note(1, "完成|Done")
        with self.assertRaises(ValueError):
            panel.note(1, "取消|Cancel")
        self.assertEqual(ui.pair("可用 [?a|0] 项|[?a|0] ready"), ("可用 [?a|0] 项", "[?a|0] ready"))

    def test_logical_groups_cannot_leak_into_surrounding_or(self):
        a = ui.allof(ui.HUMAN, ui.PRC)
        self.assertIn("AND = {", ui.either(a, "tag = ENG"))
        compound = "AND = {\n\tis_ai = no\n}\ntag = GER"
        self.assertEqual(ui.unwrap(compound, "AND"), compound)
        self.assertEqual(ui.either(), ui.NO)
        self.assertIn("AND = {", ui.neg(a))

    def test_all_stored_ids_and_legacy_menus_are_retained(self):
        self.assertEqual(len(MOVED), 53)
        self.assertEqual(set(NATIVE.values()), {6, 7})
        data = generate_panel.build()
        legacy = "\n".join(text for name, text in data.items()
                           if name.startswith("events/") and "confirm" not in name)
        existing = list(map(int, re.findall(r"id = PRC_OCS\.(\d+)", legacy)))
        self.assertEqual(sorted(existing), sorted([*NOTICES, *REDIRECT, *itertools.chain(*CHOICE_IDS.values())]))
        self.assertEqual(len(set(existing)), 86)
        self.assertNotRegex(legacy, r"award_|claim_|set_technology|set_country_flag|set_global_flag|give_market_access")
        self.assertIn("id = PRC_OCS.70", legacy)

    def test_no_free_grants_in_old_decisions(self):
        decisions, errors = check.parse_script(generate_panel.build()["common/decisions/PRC_OCS_decisions.txt"])
        self.assertFalse(errors)
        category, = check.direct_blocks(decisions, "PRC_OCS_category")
        for name in MOVED:
            row, = check.direct_blocks(category, "PRC_OCS_" + name)
            for guard in ("visible", "available"):
                block, = check.direct_blocks(row, guard)
                self.assertTrue(check.has_direct_scalar(block, "always", "no"), name)
                self.assertTrue(check.has_direct_scalar(block, "is_ai", "no"), name)
            self.assertFalse(check.direct_blocks(row, "complete_effect")[0].assignments)

    def test_only_human_navigations_can_dispatch_and_clear_previews(self):
        text = generate_panel.build()["common/scripted_effects/PRC_OCS_panel_effects.txt"]
        views = re.findall(r"(?ms)^PRC_OCS_view_\d+_effect = \{.*?^\}", text)
        self.assertGreater(len(views), 70)
        for v in views:
            self.assertIn("is_ai = no", v)
            self.assertIn("clr_country_flag = PRC_OCS_preview", v)
            self.assertIn("clr_country_flag = PRC_OCS_dialog_live", v)
            self.assertNotIn("give_market_access", v)
            self.assertNotIn("country_event =", v)
        self.assertEqual(text.count("give_market_access = "), 1)
        self.assertNotIn("save_event_target_as", text)
        self.assertIn("PRC_OCS_market_target = PRC_OCS_market_preview", text)
        self.assertIn("PRC_OCS_units_preview = num_divisions", text)

    def test_refresh_only_reopens_a_construction_list(self):
        for args in ({"enter": ""}, {"enter": "a", "caption": "t"},
                     {"enter": "a", "ok": ui.Row("OK", "", 0)},
                     {"enter": "a", "rows": [ui.Row("Test", "", 0)] * 7}):
            panel = ui.Panel()
            panel.page(0, 0, "X", refresh=True, **args)
            with self.assertRaisesRegex(ValueError, "Refresh"):
                panel.compile_views()
        text = (ui.ROOT / "common/scripted_effects/PRC_OCS_panel_effects.txt").read_text(encoding="utf-8")
        command = text.split("PRC_OCS_click_ocs_refresh_effect = {", 1)[1].split("\n}", 1)[0]
        self.assertIn("is_ai = no", command)
        self.assertEqual(re.findall(r"PRC_OCS_(\w+)_effect = yes", command),
                         ["view_3", "view_60", "view_61", "view_62"])
        self.assertEqual(re.findall(r"PRC_OCS_page = (\d+)", command), ["3", "60", "61", "62"])

    def test_construction_rechecks_real_queue_after_cancellation(self):
        # Province filters exclude queued levels. Comparing last versus
        # current finished totals would prevent same-day cancellation repair.
        root = ui.ROOT / "common"
        actions = (root / "scripted_effects/PRC_OCS_construction_effects.txt").read_text(encoding="utf-8")
        scans = (root / "scripted_triggers/PRC_OCS_panel_triggers.txt").read_text(encoding="utf-8")

        def test(key):
            return scans.split(f"PRC_OCS_state_queue_{key} = {{", 1)[1].split("\n}", 1)[0]

        for kind in ("bunker", "coastal_bunker"):
            for text in (scans, actions):
                self.assertIn("building = " + kind, text)
                self.assertNotIn("PRC_OCS_last_" + kind, text)
        for work, kind in [("strongholds", "stronghold_network"), ("power_grids", "industrial_infrastructure"),
                           ("national_defenses", "anti_air_building"), ("transport_and_bases", "air_base"),
                           ("transport_and_bases", "infrastructure")]:
            self.assertIn(f"building = {kind} size > 0 include_constructions = yes", test(work))
        self.assertIn("is_demilitarized_zone = no", test("arms_factories"))
        for work in ("civilian_industry", "coastal_dockyards", "arms_factories"):
            for kind, tech in (("synthetic_refinery", "synth_oil_experiments"), ("fuel_silo", "fuel_silos")):
                self.assertIn(f"has_tech = {tech}", test(work))
                self.assertIn(f"building = {kind} size > 0 include_constructions = yes", test(work))
        self.assertNotIn("include_locked", actions)

    def test_new_terrain_modifiers_require_synchronized_tokens(self):
        root = ui.ROOT / "common"
        needed = set()
        for folder in ["scripted_effects", "scripted_triggers"]:
            for path in (root / folder).glob("*.txt"):
                needed.update(re.findall(r"modifier@(\w+_max_level_terrain_limit)", path.read_text(encoding="utf-8")))
        tokens = set()
        for path in (root / "synchronized_dynamic_tokens").glob("*.txt"):
            tokens.update(path.read_text(encoding="utf-8").split())
        self.assertLessEqual(needed, tokens)


class ProjectGraphTests(unittest.TestCase):
    def test_extra_fuel_tank_requires_a_real_vanilla_unlock(self):
        from tools import analyze_mio_archetypes as ar
        hull = "enable_equipments = { ship_hull_cruiser_submarine }"
        tank = "enable_equipment_modules = { ship_extra_fuel_tank }"
        self.assertIn("cruiser_submarines = 1", sp.PAYLOADS["reward_19a"])
        for body in (hull, tank, hull + " " + tank.replace("fuel_tank", "gun")):
            with self.assertRaisesRegex(ValueError, "19A"):
                sp.verify_cruiser_unlocks(ar, ar.parse_block(ar.tokenize(body))[0])
        sp.verify_cruiser_unlocks(ar, ar.parse_block(ar.tokenize(hull + " " + tank))[0])

    def test_each_branch_order_can_be_completed_without_missing_parents(self):
        sp.verify_data()
        full = set(sp.PROJECTS)
        orders = 0
        for order in itertools.permutations(sp.GROUPS[1:]):
            done = set()
            for branch in (*order, "all"):
                for key, project in sp.PROJECTS.items():
                    if branch in ("all", project["group"]) and set(project["parents"]) <= done:
                        done.add(key)
            self.assertEqual(done, full, order)
            orders += 1
        self.assertEqual(orders, 120)

    def test_content_pack_combinations(self):
        packs = sorted({k for p in sp.PROJECTS.values() for k in p["requires"]})
        for mask in range(1 << len(packs)):
            enabled = {k for i, k in enumerate(packs) if mask & (1 << i)}
            active = {k for k, p in sp.PROJECTS.items() if set(p["requires"]) <= enabled}
            for k in active:
                self.assertTrue(set(sp.PROJECTS[k]["parents"]) <= active, (enabled, k))
            rewards = [r for r in sp.REWARDS.values() if r["project"] in active]
            if enabled == {"Man the Guns"}:
                self.assertEqual((len(active), len(rewards), sum(bool(x["choice"]) for x in rewards)), (43, 44, 30))
            if enabled == set(packs):
                self.assertEqual((len(active), len(rewards)), (49, 49))

    def test_protected_and_penalty_routes(self):
        self.assertEqual({k for k, r in sp.REWARDS.items() if not r["choice"]},
                         {56, 57, 61, 62, 63, 19, 37, 38, 45, 64, 46, 47, 70, 68})
        self.assertEqual(sp.REWARDS[23]["choice"], "b")
        self.assertEqual(sp.REWARDS[31]["choice"], "a")
        self.assertIn("nuclear_reactor_tested_flag", sp.PAYLOADS["reward_47b"])
        self.assertNotIn("nuclear_reactor_tested_flag", sp.PAYLOADS["reward_47a"])

    def test_unique_payload_and_receipt_for_every_option(self):
        source = sp.Compiler().compile()["common/scripted_effects/PRC_OCS_reward_effects.txt"]
        for group, choice in sp.REWARDS.items():
            for letter in sp.letters(group):
                key = f"{group}{letter}"
                match = re.search(r"(?ms)^PRC_OCS_award_" + key + r"_effect = \{.*?^\}", source)
                self.assertIsNotNone(match, key)
                part = match[0]
                self.assertIn("is_ai = no", part)
                self.assertIn("has_country_flag = PRC_OCS_awarding", part)
                self.assertIn("PRC_OCS_may_" + key + " = yes", part)
                self.assertIn("set_country_flag = PRC_OCS_" + choice["done"], part)
                self.assertEqual(re.findall(r"set_country_flag = PRC_OCS_picked_(\d+_[abc])", part),
                                 [f"{group}_{letter}"])
                self.assertNotIn("country_event = ", part)
        self.assertEqual(source.count("set_country_flag = PRC_OCS_picked_"), 132)
        self.assertEqual(source.count("PRC_OCS_award_47b_effect = yes"), 1)

    def test_graph_data_fail_closed(self):
        first = next(iter(sp.PROJECTS))
        with patch.dict(sp.PROJECTS[first], parents=[first]):
            with self.assertRaises(ValueError):
                sp.verify_data()
        with patch.dict(sp.REWARDS[15], done=sp.REWARDS[16]["done"]):
            with self.assertRaises(ValueError):
                sp.verify_data()
        with patch.dict(sp.REWARDS[16], choice="z"):
            with self.assertRaises(ValueError):
                sp.verify_data()
        with patch.dict(sp.PAYLOADS, fake="always = yes"):
            with self.assertRaises(ValueError):
                sp.verify_data()


class NegativeContractTests(unittest.TestCase):
    """Mutate a copy of the compiled input, not the expected helper output."""

    @classmethod
    def setUpClass(cls):
        cls.scripts = {}
        for path in check.collect_script_files():
            cls.scripts[path], errors = check.parse_script(check.read_utf8(path))
            if errors:
                raise ValueError((path, errors))
        cls.keys = set()
        for path in (ui.ROOT / "localisation/english").glob("*.yml"):
            cls.keys.update(check.localisation_keys(path)[0])
        errors = []
        check.check_panel_bindings(cls.scripts, cls.keys, errors)
        if errors:
            raise ValueError(errors)

    def rejects(self, path, before, after, expected):
        path = ui.ROOT / path
        original = check.read_utf8(path)
        self.assertIn(before, original)
        altered, errors = check.parse_script(original.replace(before, after, 1))
        self.assertFalse(errors)
        check.check_panel_bindings({**self.scripts, path: altered}, self.keys, errors)
        self.assertTrue(any(expected in e for e in errors), errors[:3])

    def test_disabled_human_guards_are_detected(self):
        self.rejects("common/scripted_guis/PRC_OCS_panel.txt",
                     "ai_enabled = { always = no }", "ai_enabled = { always = yes }", "always = no")
        self.rejects("common/scripted_guis/PRC_OCS_panel.txt", "ocs_tab0_click_enabled = { is_ai = no }",
                     "ocs_tab0_click_enabled = { is_ai = yes }", "is_ai = no")

    def test_unbound_or_opaque_widgets_are_detected(self):
        name = "interface/PRC_OCS_panel.gui"
        self.rejects(name, 'name = "ocs_tab1"', 'name = "ocs_tab0"', "重名")
        self.rejects(name, "alwaystransparent = yes", "alwaystransparent = no", "alwaystransparent")
        self.rejects("common/decisions/categories/PRC_OCS_categories.txt",
                     "visible_when_empty = yes", "visible_when_empty = no", "visible_when_empty")

    def test_dangling_localisation_reference(self):
        errors = []
        check.check_panel_bindings(self.scripts, self.keys - {"PRC_OCS_ui_dialog_142_desc"}, errors)
        self.assertTrue(any("PRC_OCS_ui_dialog_142_desc" in e for e in errors))

    def test_dialogs_cannot_default_to_approve(self):
        path = "events/PRC_OCS_confirm.txt"
        self.rejects(path, "name = PRC_OCS_ui_cancel", "name = PRC_OCS_ui_dialog_54_ok", "PRC_OCS_ui_cancel")
        self.rejects(path, "timeout_days = 1", "timeout_days = 20", "timeout_days")
        self.rejects(path, "factor = 0", "factor = 1", "factor = 0")
        self.rejects(path, "PRC_OCS_decline_54_effect = yes",
                     "PRC_OCS_decline_54_effect = yes add_political_power = 10", "绕过确认")
        self.rejects(path, "PRC_OCS_accept_54_effect = yes", "PRC_OCS_missing_effect = yes", "未定义的效果")
        self.rejects(path, "id = PRC_OCS_confirm.54", "id = PRC_OCS_confirm.132", "未定义的事件")

    def test_reject_world_sweeps_on_daily(self):
        self.rejects("common/on_actions/PRC_OCS_on_actions.txt",
                     "PRC_OCS_watch_native_effect = yes",
                     "every_country = { PRC_OCS_watch_native_effect = yes }", "重复遍历")


class ShippingTreeTests(unittest.TestCase):
    def test_stage_replaces_stale_files_and_matches_release_bytes(self):
        # Exercise just the file copier in a temporary directory. This never
        # invokes SteamCMD, resolves a subscription or touches a real stage.
        self.assertEqual(publish_workshop.CONTENT_FOLDER_NAME, release.MOD_DIR_NAME)
        self.assertIn("interface", release.MOD_ITEMS)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "release"
            source.mkdir()
            staging = root / release.MOD_DIR_NAME
            stale = staging / "common/stale.txt"
            stale.parent.mkdir(parents=True)
            stale.write_text("old", encoding="utf-8")
            for name in release.MOD_ITEMS:
                release.copy_item(release.ROOT / name, source / name)
            release.normalize_release_tree(source)
            publish_workshop.replace_staging_content(staging)
            self.assertFalse(stale.exists())
            self.assertTrue((staging / "interface/PRC_OCS_panel.gui").is_file())

            def inventory(folder):
                return {p.relative_to(folder): release.sha256(p)
                        for p in folder.rglob("*") if p.is_file()}

            self.assertEqual(inventory(source), inventory(staging))
            for path in staging.rglob("*"):
                if not path.is_file() or path.suffix == ".png":
                    continue
                data = path.read_bytes()
                self.assertNotIn(b"\r", data, path)
                self.assertEqual(data.startswith(b"\xef\xbb\xbf"), path.suffix == ".yml", path)
                self.assertFalse(re.search(rb"(?i)\b[a-z]:[\\/]((users|steam(library)?|workspaces)[\\/])", data), path)

    def test_title_will_not_break_continue_on_each_build(self):
        title = publish_workshop.mod_title()
        self.assertEqual(title, "开局一键爽玩 / One-Click Sandbox Start")
        self.assertEqual(check.descriptor_value(check.read_utf8(check.OUTER_MOD), "name"), title)
        self.assertNotIn(release.mod_version(), title)


if __name__ == "__main__":
    unittest.main()
