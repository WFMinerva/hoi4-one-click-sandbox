#!/usr/bin/env python3
"""Regression tests for project-specific static validation rules."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from tools import build_release
from tools import generate_universal_mio_effect
from tools import hoi4_paths
from tools import publish_github_release
from tools import publish_workshop
from tools import validate_mod as validator
from tools.ocs import projects
from tools.ocs.legacy import MOVED, NATIVE


def generated(name="panel", folder="scripted_effects") -> str:
    suffix = "_effects" if folder == "scripted_effects" else ""
    return validator.read_utf8(validator.ROOT / "common" / folder / f"PRC_OCS_{name}{suffix}.txt")


def section(text, key) -> str:
    """Extract one generated top-level block, including single-line triggers."""
    match = re.search(r"(?ms)^PRC_OCS_" + re.escape(key) + r" = \{.*?(?=\nPRC_OCS_|\Z)", text)
    if not match:
        raise AssertionError(f"Missing generated block {key}")
    return match[0]

def parsed_repository() -> dict:
    return {
        path: validator.parse_script(validator.read_utf8(path))[0]
        for path in validator.collect_script_files()
    }


class ValidatorRegressionTests(unittest.TestCase):
    def run_structure_check(self, scripts: dict) -> list[str]:
        errors: list[str] = []
        validator.check_script_structure(scripts, errors)
        return errors

    def test_parser_ignores_comments_and_braces_in_strings(self) -> None:
        parsed, errors = validator.parse_script(
            'effect = { value = "{not_a_block}" # limit = { }\n real = yes }'
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(parsed.assignments), 1)
        effect = parsed.assignments[0].value
        self.assertIsInstance(effect, validator.Block)
        self.assertEqual(validator.direct_scalars(effect, "real"), ["yes"])

    def test_multiline_localisation_entry_is_rejected(self) -> None:
        errors = validator.localisation_line_errors(
            'l_english:\n KEY:0 "first line\nsecond line"\n'
        )
        self.assertEqual(len(errors), 2)

    def test_unclosed_string_is_rejected(self) -> None:
        _, errors = validator.parse_script('effect = { name = "unfinished }')
        self.assertTrue(any("字符串未闭合" in error for error in errors))

    def test_duplicate_limit_is_rejected(self) -> None:
        scripts = parsed_repository()
        target = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        ]
        target.assignments.append(
            validator.Assignment(
                "TEST_duplicate_limit",
                validator.Block(
                    [
                        validator.Assignment("limit", validator.Block(), 9001),
                        validator.Assignment("limit", validator.Block(), 9002),
                    ]
                ),
                9000,
            )
        )
        self.assertTrue(
            any("同一作用域存在多个 limit" in error for error in self.run_structure_check(scripts))
        )

    def test_unpaired_prc_condition_is_rejected(self) -> None:
        scripts = parsed_repository()
        target = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_effects.txt"
        ]
        target.assignments.append(
            validator.Assignment(
                "TEST_unpaired_prc",
                validator.Block(
                    [validator.Assignment("original_tag", "PRC", 9001)]
                ),
                9000,
            )
        )
        self.assertTrue(
            any("PRC 判断未同时包含" in error for error in self.run_structure_check(scripts))
        )

    def test_uncontrolled_owned_state_is_rejected(self) -> None:
        scripts = parsed_repository()
        target = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        ]
        target.assignments.append(
            validator.Assignment(
                "TEST_uncontrolled_state",
                validator.Block(
                    [
                        validator.Assignment(
                            "every_owned_state", validator.Block(), 9001
                        )
                    ]
                ),
                9000,
            )
        )
        self.assertTrue(
            any("缺少 is_controlled_by = ROOT" in error for error in self.run_structure_check(scripts))
        )

    def test_decision_without_ai_guard_is_rejected(self) -> None:
        scripts = parsed_repository()
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        decision = category.assignments[0].value
        self.assertIsInstance(decision, validator.Block)
        decision.assignments = [
            assignment
            for assignment in decision.assignments
            if assignment.key != "ai_will_do"
        ]
        self.assertTrue(
            any("缺少 ai_will_do" in error for error in self.run_structure_check(scripts))
        )

    def test_repeatable_24_division_contract(self) -> None:
        scripts = parsed_repository()
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        decision = next(
            assignment.value
            for assignment in category.assignments
            if assignment.key == "PRC_OCS_raise_24_infantry_divisions"
        )
        self.assertIsInstance(decision, validator.Block)
        self.assertEqual(validator.direct_scalars(decision, "days_re_enable"), ["1"])
        self.assertEqual(validator.direct_scalars(decision, "fire_only_once"), ["no"])

        military_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_military_effects.txt"
        )
        self.assertNotIn("PRC_OCS_24_infantry_divisions_raised", military_text)

    def test_decision_visibility_contract(self) -> None:
        scripts = parsed_repository()
        category_root = scripts[
            validator.ROOT
            / "common"
            / "decisions"
            / "categories"
            / "PRC_OCS_categories.txt"
        ]
        category_definition = category_root.assignments[0].value
        self.assertIsInstance(category_definition, validator.Block)
        category_allowed = validator.direct_blocks(
            category_definition, "allowed"
        )[0]
        category_visible = validator.direct_blocks(
            category_definition, "visible"
        )[0]
        self.assertEqual(
            validator.direct_scalars(category_allowed, "always"), ["yes"]
        )
        self.assertEqual(
            validator.direct_scalars(category_allowed, "is_ai"), []
        )
        self.assertEqual(
            validator.direct_scalars(category_visible, "is_ai"), ["no"]
        )
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        decisions = {
            assignment.key: assignment.value
            for assignment in category.assignments
        }
        one_time_flags = {
            "PRC_OCS_initialize": "PRC_OCS_initialized",
            "PRC_OCS_reorganize_army": "PRC_OCS_army_reorganized",
            "PRC_OCS_evolve_special_project_forces":
                "PRC_OCS_special_project_forces_evolved",
            "PRC_OCS_complete_air_special_projects":
                "PRC_OCS_air_special_projects_completed",
            "PRC_OCS_complete_land_special_projects":
                "PRC_OCS_land_special_projects_completed",
            "PRC_OCS_complete_naval_special_projects":
                "PRC_OCS_naval_special_projects_completed",
            "PRC_OCS_complete_nuclear_special_projects":
                "PRC_OCS_nuclear_special_projects_completed",
            "PRC_OCS_complete_rocket_special_projects":
                "PRC_OCS_rocket_special_projects_completed",
            "PRC_OCS_create_intelligence_agency":
                "PRC_OCS_intel_agency_created",
             "PRC_OCS_choose_air_special_project_bonuses":
                 "PRC_OCS_air_special_project_choices_done",
             "PRC_OCS_choose_land_special_project_bonuses":
                 "PRC_OCS_land_special_project_choices_done",
             "PRC_OCS_choose_naval_special_project_bonuses":
                 "PRC_OCS_naval_special_project_choices_done",
             "PRC_OCS_choose_nuclear_special_project_bonuses":
                 "PRC_OCS_nuclear_special_project_choices_done",
             "PRC_OCS_choose_rocket_special_project_bonuses":
                 "PRC_OCS_rocket_special_project_choices_done",
             "PRC_OCS_create_preset_designs":
                 "PRC_OCS_preset_designs_created",
         }
        self.assertEqual(set(decisions), {"PRC_OCS_" + k for k in {*MOVED, *NATIVE}})
        self.assertEqual(len(MOVED), 53)
        self.assertEqual(len(NATIVE), 3)
        self.assertEqual(validator.direct_scalars(category_definition, "scripted_gui"), ["PRC_OCS_panel"])
        self.assertEqual(validator.direct_scalars(category_definition, "visible_when_empty"), ["yes"])
        for key, decision in decisions.items():
            name = key.removeprefix("PRC_OCS_")
            for guard in ("visible", "available"):
                gate = validator.direct_blocks(decision, guard)[0]
                self.assertEqual(validator.direct_scalars(gate, "is_ai"), ["no"])
                if name in MOVED:
                    self.assertEqual(validator.direct_scalars(gate, "always"), ["no"])
                    self.assertFalse(validator.direct_blocks(decision, "complete_effect")[0].assignments)
                    self.assertFalse(validator.direct_blocks(decision, "modifier"))
                else:
                    self.assertEqual(len(validator.direct_blocks(gate, "check_variable")), 1)
                    self.assertEqual(len(validator.direct_blocks(decision, "modifier")), 1)
            self.assertEqual(validator.direct_scalars(
                validator.direct_blocks(decision, "ai_will_do")[0], "factor"), ["0"])
        all_effects = "\n".join(validator.read_utf8(p) for p in
                                (validator.ROOT / "common/scripted_effects").glob("*.txt"))
        for name, flag in one_time_flags.items():
            self.assertIn(name, decisions)
            self.assertIn(f"set_country_flag = {flag}", all_effects)
            self.assertFalse(validator.direct_scalars(decisions[name], "days_re_enable"))
        live = generated("panel_triggers", "scripted_triggers")
        for name in ("can_raise", "can_convert", "can_evolve"):
            self.assertIn("has_country_flag = PRC_OCS_initialized", section(live, name))
        self.assertIn('has_template = "主力纯步师"', section(live, "can_raise"))
        self.assertIn('has_template = "卫戍部队"', section(live, "can_convert"))
        for target in ("queue_coastal_dockyards", "queue_civilian_industry"):
            body = section(generated("construction"), target + "_effect")
            for required in ("every_owned_state", "is_controlled_by = ROOT", "include_constructions = yes"):
                self.assertIn(required, body)
        for pid in projects.PROJECTS:
            self.assertIn('has_dlc = "Gotterdammerung"', section(generated(
                "projects", "scripted_triggers"), "allowed_" + pid))

    def test_airborne_hq_distinguishes_the_localized_infantry_hq(self):
        gate = generated("panel_triggers", "scripted_triggers")
        complete = section(gate, "templates_exist")
        self.assertIn("PRC_OCS_airborne_hq_exists = yes", complete)
        self.assertNotIn('has_template = "集团军总部"', complete)
        tree, errors = validator.parse_script(section(gate, "airborne_hq_exists"))
        self.assertFalse(errors)
        exists, = validator.direct_blocks(tree, "PRC_OCS_airborne_hq_exists")
        match, = validator.direct_blocks(exists, "OR")
        old, = validator.direct_blocks(match, "AND")
        self.assertEqual(validator.direct_scalars(match, "has_template"), ["空降集团军总部"])
        self.assertEqual(validator.direct_scalars(old, "has_template"), ["集团军总部"])
        self.assertEqual(validator.direct_scalars(old, "has_template_containing_unit"),
                         ["hq_paratrooper"])
        for branch in ("create_templates", "create_generic_templates"):
            templates = section(generated("template"), branch + "_effect")
            self.assertEqual(templates.count("NOT = { PRC_OCS_airborne_hq_exists = yes }"), 1)
            self.assertEqual(templates.count('name = "空降集团军总部"'), 1)
            self.assertEqual(templates.count("hq_paratrooper ="), 4)

    def test_basic_armor_template_contract(self) -> None:
        scripts = parsed_repository()
        template_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_template_effects.txt"
        ]
        for effect_name in (
            "PRC_OCS_create_templates_effect",
            "PRC_OCS_create_generic_templates_effect",
        ):
            effect = next(
                assignment.value
                for assignment in template_root.assignments
                if assignment.key == effect_name
            )
            self.assertIsInstance(effect, validator.Block)
            armor = next(
                template
                for node, _ in validator.walk_blocks(effect)
                for template in validator.direct_blocks(node, "division_template")
                if validator.direct_scalars(template, "name") == ["装甲师"]
            )
            regiments = validator.direct_blocks(armor, "regiments")[0]
            regiment_layout = {
                (
                    assignment.key,
                    validator.direct_scalars(assignment.value, "x")[0],
                    validator.direct_scalars(assignment.value, "y")[0],
                )
                for assignment in regiments.assignments
            }
            self.assertEqual(
                regiment_layout,
                {
                    *{
                        ("mechanized", str(x), str(y))
                        for x in range(3)
                        for y in range(4)
                    },
                    *{
                        ("medium_sp_artillery_brigade", str(x), str(y))
                        for x in range(3, 5)
                        for y in range(3)
                    },
                },
            )
            regimental_support = validator.direct_blocks(
                armor, "regimental_support"
            )[0]
            self.assertEqual(
                [assignment.key for assignment in regimental_support.assignments],
                [
                    "mot_fire_support",
                    "mot_fire_support",
                    "mot_fire_support",
                    "medium_tank_destroyer_support",
                    "medium_tank_destroyer_support",
                ],
            )
            support = validator.direct_blocks(armor, "support")[0]
            self.assertEqual(
                [assignment.key for assignment in support.assignments],
                [
                    "artillery",
                    "engineer",
                    "light_tank_recon",
                    "logistics_company",
                    "field_hospital",
                ],
            )

    def test_basic_main_infantry_tank_template_contract(self) -> None:
        scripts = parsed_repository()
        template_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_template_effects.txt"
        ]
        for effect_name, infantry_type in (
            ("PRC_OCS_create_templates_effect", "militia"),
            ("PRC_OCS_create_generic_templates_effect", "infantry"),
        ):
            effect = next(
                assignment.value
                for assignment in template_root.assignments
                if assignment.key == effect_name
            )
            self.assertIsInstance(effect, validator.Block)
            main_infantry_tank = next(
                template
                for node, _ in validator.walk_blocks(effect)
                for template in validator.direct_blocks(node, "division_template")
                if validator.direct_scalars(template, "name") == ["主力步坦师"]
            )
            regiments = validator.direct_blocks(
                main_infantry_tank, "regiments"
            )[0]
            regiment_keys = [
                assignment.key for assignment in regiments.assignments
            ]
            self.assertEqual(regiment_keys.count(infantry_type), 15)
            self.assertEqual(
                regiment_keys.count(
                    "infantry" if infantry_type == "militia" else "militia"
                ),
                0,
            )
            self.assertEqual(
                regiment_keys.count("medium_sp_artillery_brigade"), 3
            )
            self.assertEqual(
                regiment_keys.count("light_sp_artillery_brigade"), 0
            )

    def test_shared_mio_company_routes_contract(self) -> None:
        scripts = parsed_repository()
        shared_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_shared_mio_effects.txt"
        ]
        shared_effect = next(
            assignment.value
            for assignment in shared_root.assignments
            if assignment.key == "PRC_OCS_configure_shared_mios_effect"
        )
        self.assertIsInstance(shared_effect, validator.Block)
        dlc_branch = validator.direct_blocks(shared_effect, "if")[0]
        self.assertEqual(
            validator.direct_blocks(
                dlc_branch, "every_military_industrial_organization"
            ),
            [],
        )
        company_branches = validator.direct_blocks(dlc_branch, "if")
        expected_company_counts = {
            "GER": 25,
            "ENG": 16,
            "JAP": 23,
            "SOV": 17,
            "AST": 13,
            "CZE": 17,
            "ITA": 18,
            "USA": 17,
            "PRC": 10,
        }
        expected_trait_counts = {
            "GER": 312,
            "ENG": 177,
            "JAP": 258,
            "SOV": 191,
            "AST": 164,
            "CZE": 176,
            "ITA": 197,
            "USA": 192,
            "PRC": 117,
        }
        observed_companies = set()
        completed_trait_count = 0
        company_counts_by_prefix = {}
        trait_counts_by_prefix = {}
        for branch in company_branches:
            country_limit = validator.direct_blocks(branch, "limit")[0]
            company = validator.direct_scalars(
                country_limit, "has_military_industrial_organization"
            )
            self.assertEqual(len(company), 1)
            observed_companies.add(company[0])
            mio_blocks = [
                assignment.value
                for assignment in branch.assignments
                if assignment.key == f"mio:{company[0]}"
            ]
            self.assertEqual(len(mio_blocks), 1)
            route = validator.direct_blocks(mio_blocks[0], "if")[0]
            traits = validator.direct_scalars(route, "complete_mio_trait")
            self.assertGreater(len(traits), 0)
            completed_trait_count += len(traits)
            prefix = company[0].split("_", 1)[0]
            company_counts_by_prefix[prefix] = (
                company_counts_by_prefix.get(prefix, 0) + 1
            )
            trait_counts_by_prefix[prefix] = (
                trait_counts_by_prefix.get(prefix, 0) + len(traits)
            )
            route_limit = validator.direct_blocks(route, "limit")[0]
            not_block = validator.direct_blocks(route_limit, "NOT")[0]
            self.assertEqual(
                validator.direct_scalars(
                    not_block, "is_mio_trait_completed"
                ),
                [traits[-1]],
            )
        self.assertEqual(len(observed_companies), 470)
        self.assertEqual(completed_trait_count, 5180)
        for prefix, expected in expected_company_counts.items():
            self.assertEqual(company_counts_by_prefix.get(prefix), expected)
        for prefix, expected in expected_trait_counts.items():
            self.assertEqual(trait_counts_by_prefix.get(prefix), expected)
        self.assertTrue(
            {
                "JAP_kure_naval_arsenal_organization",
                "ITA_officine_meccaniche_organization",
                "USA_detroit_arsenal_organization",
                "USA_tank_destroyer_board_organization",
            }.isdisjoint(observed_companies)
        )

        main_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_effects.txt"
        ]
        initialize = next(
            assignment.value
            for assignment in main_root.assignments
            if assignment.key == "PRC_OCS_initialize_effect"
        )
        routes = validator.direct_blocks(main_root, "PRC_OCS_apply_routes_effect")[0]
        for node, name in ((initialize, "PRC_OCS_apply_routes_effect"),
                           (routes, "PRC_OCS_configure_shared_mios_effect")):
            self.assertEqual([v for b, _ in validator.walk_blocks(node)
                              for v in validator.direct_scalars(b, name)], ["yes"])
            self.assertEqual([v for b, _ in validator.walk_blocks(node)
                              for v in validator.direct_scalars(b, "is_ai")], ["no"])

        mio_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_mio_effects.txt"
        ]
        self.assertNotIn(
            "PRC_OCS_boost_all_mios_effect",
            [assignment.key for assignment in mio_root.assignments],
        )
        self.assertEqual(
            validator.direct_scalars(
                initialize, "PRC_OCS_boost_all_mios_effect"
            ),
            [],
        )
        mio_effect_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_mio_effects.txt"
        )
        shared_mio_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_shared_mio_effects.txt"
        )
        # F7: the generated shared route table never touches funds or size.
        self.assertNotIn("add_mio_size", shared_mio_text)
        self.assertNotIn("add_mio_funds", shared_mio_text)
        # F6: the generic funds+size maximizer lives in the PRC MIO effects file.
        self.assertIn("add_mio_size", mio_effect_text)
        self.assertIn("add_mio_funds", mio_effect_text)

        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        self.assertNotIn(
            "PRC_OCS_complete_shared_mio_traits",
            [assignment.key for assignment in category.assignments],
        )

    def test_v29_batch1_contracts(self) -> None:
        """v2.9 批次 1：B7 沿海民用按钮去掉船厂前置；T1 学说/精神预设换
        决战计划-优势火力系；T2 共享 MIO 按组织类型偏好（support 研究线
        移除、突击炮人员弹药、长程飞机补两项）。"""
        # B7: the civilian-industry decision no longer requires the coastal
        # dockyard flag anywhere (decision available + scripted effect).
        decision_text = validator.read_utf8(
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        )
        effect_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        )

        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        civilian_decision = block_text(
            decision_text, "PRC_OCS_queue_civilian_industry = {"
        )
        civilian_effect = block_text(
            effect_text, "PRC_OCS_queue_civilian_industry_effect = {"
        )
        transport_effect = block_text(
            effect_text, "PRC_OCS_queue_transport_and_bases_effect = {"
        )
        for text in (civilian_decision, civilian_effect, transport_effect):
            self.assertNotIn("PRC_OCS_coastal_dockyards_queued", text)

        # T1: doctrine/spirit preset keys.
        doctrine_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_research_effects.txt"
        )
        for present in (
            # v2.9-test5: exactly one land grand doctrine (superior_firepower
            # wins; grand_battleplan would be overwritten by the engine).
            "set_grand_doctrine = superior_firepower",
            "set_sub_doctrine = commandos",
            "set_sub_doctrine = infiltration_tactics",
            "set_sub_doctrine = air_subdoctrine_fighter_bombers",
            "set_sub_doctrine = air_subdoctrine_flying_artillery",
            "set_sub_doctrine = air_subdoctrine_heavy_aircraft_focus",
        ):
            self.assertIn(present, doctrine_text)
        for absent in (
            "set_grand_doctrine = mass_assault",
            "set_grand_doctrine = grand_battleplan",
            "set_sub_doctrine = peoples_war",
            "set_sub_doctrine = guerilla_war",
            "set_sub_doctrine = air_subdoctrine_fighter_central_field",
            "set_sub_doctrine = air_subdoctrine_naval_strike_tactics",
            "set_sub_doctrine = air_subdoctrine_open_ocean_air_patrol",
        ):
            self.assertNotIn(absent, doctrine_text)
        for present in (
            "add_ideas = superior_firepower_academy_spirit",
            "add_ideas = superior_firepower_army_spirit",
            "add_ideas = direct_fire_support_army_spirit",
        ):
            self.assertIn(present, doctrine_text)
        for absent in (
            "add_ideas = mass_assault_academy_spirit",
            "add_ideas = living_off_the_land_army_spirit",
            "add_ideas = grand_battleplan_army_spirit",
            "add_ideas = smoke_and_fire_spirit",
            "add_ideas = reserve_officers_spirit",
        ):
            self.assertNotIn(absent, doctrine_text)

        # T2: typed route preferences in the generated shared table.
        shared_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_shared_mio_effects.txt"
        )
        self.assertNotIn(
            "complete_mio_trait = generic_mio_trait_research_program",
            shared_text,
        )

        def route_traits(company: str) -> list[str]:
            branch = re.search(
                rf"(?s)limit\s*=\s*\{{[^}}]*"
                rf"has_military_industrial_organization = {re.escape(company)}"
                rf"[^}}]*\}}.*?mio:{re.escape(company)}\s*=\s*\{{"
                rf"(?P<body>.*?)\n\t\t\t\t\}}",
                shared_text,
            )
            self.assertIsNotNone(branch, f"company branch not found: {company}")
            return re.findall(
                r"complete_mio_trait = ([A-Za-z0-9_-]+)",
                branch.group("body"),
            )

        irq_support = route_traits("IRQ_support_organization")
        self.assertIn("generic_mio_trait_efficient_scale_up", irq_support)
        self.assertNotIn("generic_mio_trait_research_program", irq_support)
        self.assertNotIn(
            "generic_mio_trait_private_scientists_program", irq_support
        )
        hun_mavag = route_traits("HUN_mavag_assault_guns_organization")
        self.assertIn(
            "generic_mio_trait_light_assault_gun_improved_cannon_stabilization",
            hun_mavag,
        )
        self.assertNotIn(
            "generic_mio_trait_light_assault_gun_anti_tank_combo", hun_mavag
        )
        # Long-range aircraft manufacturers keep both improvements
        # (sample-based routes like GER_focke_wulf are covered too).
        focke_wulf = route_traits("GER_focke_wulf_organization")
        self.assertIn(
            "generic_mio_trait_advanced_production_techniques", focke_wulf
        )
        self.assertIn("generic_mio_trait_long_range_fighters", focke_wulf)

    def test_v29_batch2_contracts(self) -> None:
        """v2.9 批次 2：S1 从初始化拆出独立按钮（库存/预设装备设计）、F1
        稳定度战争支援决议、D12 潜艇 MIO 隐蔽侧路线（互斥根全链扩散）。"""

        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        decision_text = validator.read_utf8(
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        )
        for name in (
            "PRC_OCS_add_stockpile",
            "PRC_OCS_create_preset_designs",
            "PRC_OCS_max_stability",
        ):
            self.assertIn(f"{name} = {{", decision_text)
            block = block_text(decision_text, f"{name} = {{")
            # human-only guard on every new decision
            self.assertIn("is_ai = no", block)
            self.assertIn("ai_will_do = { factor = 0 }", block)
        # S1-a stockpile button: v2.9-test6 (F1) requires the preset designs
        # first (player feedback 2026-08-23 A2), but stays independent of the
        # initialized flag.
        stockpile = section(generated("panel_triggers", "scripted_triggers"), "can_stock")
        self.assertIn("has_country_flag = PRC_OCS_preset_designs_created", stockpile)
        self.assertIn("PRC_OCS_templates_exist = yes", stockpile)
        self.assertNotIn("PRC_OCS_initialized", stockpile)
        stability = section(generated(), "click_ocs_confirm_effect")
        self.assertIn("add_stability = 5", stability)
        self.assertIn("add_war_support = 5", stability)
        self.assertIn("add_stability = -0.10", stability)
        self.assertIn("add_war_support = -0.10", stability)

        # S1 split: initialize no longer creates designs/templates/stockpile.
        effect_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_effects.txt"
        )
        initialize = block_text(effect_text, "PRC_OCS_initialize_effect = {")
        for absent in (
            "PRC_OCS_create_variants_effect",
            "PRC_OCS_create_templates_effect",
            "PRC_OCS_add_stockpile_effect",
            "PRC_OCS_create_generic_variants_effect",
            "PRC_OCS_create_generic_templates_effect",
            "PRC_OCS_add_generic_stockpile_effect",
        ):
            self.assertNotIn(absent, initialize)
        for present in (
            "PRC_OCS_research_all_effect",
            "PRC_OCS_configure_doctrines_effect",
            "PRC_OCS_configure_spirits_effect",
            "PRC_OCS_apply_routes_effect",
        ):
            self.assertIn(present, initialize)
        self.assertIn("PRC_OCS_configure_shared_mios_effect", block_text(
            effect_text, "PRC_OCS_apply_routes_effect = {"))

        # D12: submarine manufacturers take the stealth side. v2.9-test6
        # (D10): improved_torpedo_detonators and simplified_pressure_hull_design
        # are reachable from the stealth chain and stay on it.
        shared_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_shared_mio_effects.txt"
        )

        def route_traits(company: str) -> list[str]:
            # From the has_military_industrial_organization line, non-greedy
            # until the mio: block; tolerates nested DLC-guard limits.
            branch = re.search(
                rf"(?s)has_military_industrial_organization = {re.escape(company)}"
                rf".*?mio:{re.escape(company)}\s*=\s*\{{"
                rf"(?P<body>.*?)\n\t\t\t\t\}}",
                shared_text,
            )
            self.assertIsNotNone(branch, f"company branch not found: {company}")
            return re.findall(
                r"complete_mio_trait = ([A-Za-z0-9_-]+)",
                branch.group("body"),
            )

        stealth_side = {
            "generic_mio_trait_long_range_raiding",
            "generic_mio_trait_efficient_fuel_engines",
            "generic_mio_trait_highly_efficient_diesel_electric_propulsion_systems",
            "generic_mio_trait_experimental_anechoic_tiles",
            "generic_mio_trait_advanced_periscope",
            "generic_mio_trait_emergency_main_ballast_tank_blow",
            "generic_mio_trait_radar_warning_receiver",
            "generic_mio_trait_crash_dive_flood_tanks",
            "generic_mio_trait_improved_torpedo_detonators",
            "generic_mio_trait_simplified_pressure_hull_design",
        }
        torpedo_side = {
            "generic_mio_trait_decalin_fueled_torpedo",
            "generic_mio_trait_high_powered_engines",
            "generic_mio_trait_open_cycle_propulsion",
            "generic_mio_trait_submarine_mass_production",
            "generic_mio_trait_advanced_sonar",
            "generic_mio_trait_deck_guns",
            "generic_mio_trait_large_torpedo_banks",
            "generic_mio_trait_high_capacity_mine_storage",
        }
        for company in (
            "AUS_ELIN_organization",
            "GER_hdw_organization",
            "IRQ_submarine_organization",
            "ITA_cantieri_navali_tosi_organization",
            "JAP_mitsubishi_kobe_shipyard_organization",
            "USA_electric_boat_company_organization",
        ):
            traits = set(route_traits(company))
            self.assertTrue(
                stealth_side.issubset(traits),
                f"{company}: missing stealth traits "
                f"{sorted(stealth_side - traits)}",
            )
            self.assertTrue(
                torpedo_side.isdisjoint(traits),
                f"{company}: torpedo traits still present "
                f"{sorted(torpedo_side & traits)}",
            )

    def test_v29_batch3_contracts(self) -> None:
        """v2.9 批次 3：F12 全国军工厂、F5 加速建设、F4 主要建筑＋电网
        通用化（D2）、F3 法案菜单（事件 72–74）、F2 意识形态（支持度＋
        set_ideology 尝试，事件 76）。"""

        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        decision_text = validator.read_utf8(
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        )
        new_decisions = (
            "PRC_OCS_queue_arms_factories",
            "PRC_OCS_boost_construction",
            "PRC_OCS_queue_major_structures",
            "PRC_OCS_queue_fortresses",
            "PRC_OCS_set_economy_law",
            "PRC_OCS_set_trade_law",
            "PRC_OCS_set_conscription_law",
            "PRC_OCS_max_ideology_support",
        )
        for name in new_decisions:
            block = block_text(decision_text, f"{name} = {{")
            self.assertIn("is_ai = no", block)
            self.assertIn("ai_will_do = { factor = 0 }", block)

        # F5: decision-level construction-speed modifier.
        # v2.9-test6 (F3): factor 10 -> 50; nuclear reactor / fuel silo /
        # synthetic refinery keys added (vanilla keys exist).
        boost = block_text(decision_text, "PRC_OCS_boost_construction = {")
        self.assertIn("days_remove = 365", boost)
        for key in (
            "production_speed_rail_way_factor = 50",
            "production_speed_radar_station_factor = 50",
            "production_speed_rocket_site_factor = 50",
            "production_speed_bunker_factor = 50",
            "production_speed_coastal_bunker_factor = 50",
            "production_speed_infrastructure_factor = 50",
            "production_speed_air_base_factor = 50",
            "production_speed_naval_base_factor = 50",
            "production_speed_arms_factory_factor = 50",
            "production_speed_industrial_complex_factor = 50",
            "production_speed_dockyard_factor = 50",
            "production_speed_supply_node_factor = 50",
            "production_speed_energy_infrastructure_factor = 50",
            "production_speed_industrial_infrastructure_factor = 50",
            "production_speed_nuclear_reactor_factor = 50",
            "production_speed_fuel_silo_factor = 50",
            "production_speed_synthetic_refinery_factor = 50",
        ):
            self.assertIn(key, boost)

        # Laws and party switches now share the in-panel confirmation router.
        self.assertNotIn("country_event", decision_text)
        panel = generated()
        for menu_id in (102, 110, 111, 112):
            self.assertIn(f"PRC_OCS_view_{menu_id}_effect = yes", panel)
        self.assertNotIn("set_ideology", panel)
        # Construction effects: arms factories + major structures.
        effect_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        )
        arms = block_text(
            effect_text, "PRC_OCS_queue_arms_factories_effect = {"
        )
        self.assertIn("add_building_construction = { type = arms_factory level = 1 instant_build = no }", arms)
        self.assertIn("synthetic_refinery > 2", arms)
        self.assertIn("fuel_silo > 2", arms)
        self.assertIn("include_constructions = yes", arms)
        self.assertNotIn("country_event", arms)
        major = block_text(
            effect_text, "PRC_OCS_queue_major_structures_effect = {"
        )
        # v2.9-test6 (F4): bunker moved to the dedicated fortresses effect.
        self.assertNotIn("type = bunker", major)
        for present in (
            "type = naval_supply_hub",
            "type = nuclear_reactor",
            "type = commercial_nuclear_reactor",
            "building = naval_base",
        ):
            self.assertIn(present, major)
        fortresses = block_text(
            effect_text, "PRC_OCS_queue_fortresses_effect = {"
        )
        self.assertIn("type = bunker", fortresses)
        self.assertIn("level = 10", fortresses)
        self.assertIn("any_province_building_level", fortresses)
        self.assertIn("is_demilitarized_zone = no", fortresses)

        # v2.9-test6 (D11): the power-grid chain moved out of transport/bases
        # into the dedicated queue_power_grids effect; the transport effect
        # keeps only bases/infrastructure and the PRC supply hubs.
        transport = block_text(
            effect_text, "PRC_OCS_queue_transport_and_bases_effect = {"
        )
        self.assertNotIn("energy_infrastructure", transport)
        self.assertNotIn("industrial_infrastructure", transport)
        self.assertIn("OR = { tag = PRC original_tag = PRC }", transport)
        self.assertIn("PRC_OCS_build_target_supply_nodes_effect", transport)
        grids = block_text(effect_text, "PRC_OCS_queue_power_grids_effect = {")
        # v2.9-test7 (F1): high-capacity grid (大容量电网) everywhere; the
        # two vanilla grids are mutually exclusive (infrastructure_keystone).
        self.assertIn("type = industrial_infrastructure", grids)
        self.assertNotIn("type = energy_infrastructure", grids)
        # Live levels including orders determine both eligibility and retries.
        self.assertIn("energy_infrastructure > 0", grids)
        self.assertIn("industrial_infrastructure > 0", grids)
        self.assertIn("include_constructions = yes", grids)
        grid_decision = block_text(decision_text, "PRC_OCS_queue_power_grids = {")
        self.assertIn("is_ai = no", grid_decision)
        self.assertIn("ai_will_do = { factor = 0 }", grid_decision)

        # Keep save IDs. Active commands belong exclusively to the GUI.
        events_text = validator.read_utf8(
            validator.ROOT / "events" / "PRC_OCS_events.txt"
        )
        for event_id in ("PRC_OCS.71", "PRC_OCS.72", "PRC_OCS.73", "PRC_OCS.74", "PRC_OCS.75"):
            self.assertIn(f"id = {event_id}", events_text)
        for present in (
            "add_ideas = war_economy",
            "add_ideas = free_trade",
            "add_ideas = extensive_conscription",
        ):
            self.assertIn(present, panel)
            self.assertNotIn(present, events_text)
        self.assertNotIn("set_ideology", events_text)
        self.assertNotIn("add_popularity", events_text)
        self.assertNotIn("set_politics", events_text)
        for suffix, eid in (("", 14), ("_naval", 18)):
            old = validator.read_utf8(validator.ROOT / "events" / f"PRC_OCS_choice_events{suffix}.txt")
            self.assertIn(f"id = PRC_OCS.{eid}", old)
            self.assertIn("PRC_OCS_view_4_effect = yes", old)
        # Legacy localization identifiers remain stable.
        for language in ("english", "simp_chinese"):
            loc = validator.read_utf8(
                validator.ROOT
                / "localisation"
                / language
                / "PRC_OCS_l_english.yml"
                if language == "english"
                else validator.ROOT
                / "localisation"
                / "simp_chinese"
                / "PRC_OCS_l_simp_chinese.yml"
            )
            for key in (
                "PRC_OCS.71.t", "PRC_OCS.71.d", "PRC_OCS.71.a",
                "PRC_OCS.72.t", "PRC_OCS.72.desc", "PRC_OCS.72.a",
                "PRC_OCS.73.t", "PRC_OCS.73.desc", "PRC_OCS.73.a",
                "PRC_OCS.74.t", "PRC_OCS.74.desc", "PRC_OCS.74.a",
                "PRC_OCS.75.t", "PRC_OCS.75.d", "PRC_OCS.75.a",
            ):
                self.assertIn(key + ":0", loc, f"{language}: {key}")
            # v2.9-test6 (K3): event 76 was removed in v2.9-test5; its loc
            # keys must stay gone (orphan cleanup).
            self.assertNotIn("PRC_OCS.76.", loc, f"{language}: 76 orphan")

    def test_v29_batch4_contracts(self) -> None:
        """v2.9 批次 4：F14 特种部队分支、F13 建设档位 1/5（事件 77）、
        F8 PRC 全量顾问（65）、F17 按年份科技（10 组 effect＋10 决议）。"""

        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        # F14: special-forces branches.
        doctrine_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_research_effects.txt"
        )
        for present in (
            "set_sub_doctrine = marines_2",
            "set_sub_doctrine = mountaineers_2",
            "set_sub_doctrine = paratroopers_2",
        ):
            self.assertIn(present, doctrine_text)

        # F13: build-lot decision + event 77 + lot condition in effects.
        decision_text = validator.read_utf8(
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        )
        lot = block_text(decision_text, "PRC_OCS_set_build_lot = {")
        self.assertIn("is_ai = no", lot)
        self.assertIn("ai_will_do = { factor = 0 }", lot)
        self.assertNotIn("country_event", lot)
        effect_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        )
        for effect_name in (
            "PRC_OCS_queue_civilian_industry_effect",
            "PRC_OCS_queue_arms_factories_effect",
            "PRC_OCS_queue_coastal_dockyards_effect",
        ):
            block = block_text(effect_text, f"{effect_name} = {{")
            self.assertGreaterEqual(block.count("has_country_flag = PRC_OCS_build_lot_5"), 4)
        events_text = validator.read_utf8(
            validator.ROOT / "events" / "PRC_OCS_events.txt"
        )
        self.assertIn("id = PRC_OCS.77", events_text)
        self.assertIn("PRC_OCS_view_60_effect = yes", events_text)
        for n in (1, 5):
            self.assertIn(f"set_country_flag = PRC_OCS_build_lot_{n}", generated())
            self.assertIn(f"clr_country_flag = PRC_OCS_build_lot_{n}", generated())

        # F8: slot-fitted PRC advisor roster (10 = political 3 + theorist 1
        # + chiefs 3 + high command 3; engine slots are hard-coded).
        mio_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_mio_effects.txt"
        )
        advisors = block_text(mio_text, "PRC_OCS_appoint_advisors_effect = {")
        self.assertEqual(advisors.count("add_ideas = PRC_"), 10)
        for present in (
            "add_ideas = PRC_mao_zedong",
            "add_ideas = PRC_zhou_enlai",
            "add_ideas = PRC_deng_xiaoping",
            "add_ideas = PRC_liu_bocheng",
            "add_ideas = PRC_zhu_de",
            "add_ideas = PRC_luo_shunchu",
            "add_ideas = PRC_liu_yalou",
            "add_ideas = PRC_xu_xiangqian",
            "add_ideas = PRC_chen_yi",
            "add_ideas = PRC_li_xiannian",
        ):
            self.assertIn(present, advisors)

        # F17: 10 year buckets + 10 decisions.
        year_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_year_tech_effects.txt"
        )
        for year in ("1936", "1937", "1938", "1939", "1940", "1941", "1942", "1943", "1944", "1945"):
            self.assertIn(f"PRC_OCS_research_year_{year}_effect = {{", year_text)
            self.assertIn(
                f"PRC_OCS_research_year_{year} = {{", decision_text
            )
            self.assertIn(
                f"PRC_OCS_research_year_{year}_effect = yes", generated()
            )
        # spot-check a known 1936 tech and a known 1945+ tech are bucketed
        self.assertIn("basic_heavy_battery = 1", year_text)

    def test_construction_explicit_timing(self) -> None:
        """In 1.20.2.1 omission acts like yes even for a player GUI click."""
        delayed = {
            "queue_civilian_industry": 5, "queue_arms_factories": 5, "queue_coastal_dockyards": 5,
            "queue_transport_and_bases": 3, "queue_power_grids": 1, "queue_national_defenses": 2,
            "queue_fortresses": 1, "queue_strongholds": 1, "queue_major_structures": 3,
        }
        immediate = {
            "build_target_supply_nodes": 23, "queue_petrochemical_program": 6,
            "develop_occupied_territory": 4, "place_normal": 1, "place_heavy_water": 1,
        }
        counts = {}
        for path, root in parsed_repository().items():
            for block, context in validator.walk_blocks(root):
                if not context or not context[-1].startswith("add_building_construction@"):
                    continue
                key = context[0].split("@")[0].removeprefix("PRC_OCS_").removesuffix("_effect")
                counts[key] = counts.get(key, 0) + 1
                with self.subTest(file=path.name, effect=context):
                    self.assertEqual(validator.direct_scalars(block, "instant_build"),
                                     ["yes" if key in immediate else "no"])
        self.assertEqual(counts, {**delayed, **immediate})

    def test_batched_technology_grants_suppress_individual_popups(self) -> None:
        """Use the panel receipt even for focus-only techs without a display name."""
        year_grants = []
        for path, root in parsed_repository().items():
            for block, context in validator.walk_blocks(root):
                if not context or not context[-1].startswith("set_technology@"):
                    continue
                with self.subTest(file=path.name, effect=context):
                    self.assertEqual(validator.direct_scalars(block, "popup"), ["no"])
                if path.name == "PRC_OCS_year_tech_effects.txt":
                    year_grants.append(context[0].split("@")[0])
        self.assertCountEqual(
            year_grants,
            [f"PRC_OCS_research_year_{year}_effect" for year in range(1936, 1946)],
        )

    def test_v29_batch5_contracts(self) -> None:
        """v2.9 批次 5：C8 科技补齐（≥369 键）、C1 自治度、C2 关系、
        C3 顺从度、C4–C7 特殊规则（set_rule 八条＋战争借口）。"""

        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        # C8: research_all extended with the national-focus granted techs.
        # v2.9-test6 (D7): hidden legacy techs removed again (336 keys).
        research_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_research_effects.txt"
        )
        research_all = block_text(research_text, "PRC_OCS_research_all_effect = {")
        self.assertGreaterEqual(research_all.count(" = 1"), 336)
        for present in (
            "HUN_light_infantry_tech = 1",
            "mountain_defensive_training = 1",
        ):
            self.assertIn(present, research_all)
        for gone in (
            "early_fighter = 1",
            "basic_submarine = 1",
            "gwtank = 1",
            "fighter1 = 1",
        ):
            self.assertNotIn(gone, research_all)

        # C1-C7 effects file.
        political_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_political_effects.txt"
        )
        autonomy = block_text(
            political_text, "PRC_OCS_adjust_subject_autonomy_effect = {"
        )
        self.assertIn("set_autonomy = {", autonomy)
        self.assertIn("autonomy_integrated_puppet", autonomy)
        # v2.9-test6 (D1): `overlord` is not a valid scripted-effect event
        # target (player error.log ×3); the subject-side path walks
        # every_other_country and matches ROOT's overlord via is_subject_of.
        self.assertNotIn("overlord = {", autonomy)
        self.assertIn("is_subject_of = PREV", autonomy)
        self.assertIn("freedom_level = 0", autonomy)
        self.assertNotIn("autonomy_collaboration_government", autonomy)
        for required in ("end_wars = no", "end_civil_wars = no", "PRC_OCS_delta = 0.9",
                         "PRC_OCS_ordinary_subject", "ROOT.PRC_OCS_subjects", "ROOT.PRC_OCS_overlords",
                         "add_autonomy_ratio", "compare_autonomy_progress_ratio < 0.9",
                         "subtract_from_temp_variable", "PRC_OCS_autonomy_count"):
            self.assertIn(required, autonomy)
        relations = block_text(
            political_text, "PRC_OCS_improve_relations_effect = {"
        )
        self.assertIn("every_other_country = {", relations)
        # v2.9-test6 (D12): custom permanent opinion modifier.
        # v2.9-test7 (F4): raised to 5000 per player point-check.
        self.assertIn("PRC_OCS_opinion_good", relations)
        self.assertNotIn("cheat_opinion_modifier_good", relations)
        opinion_file = validator.read_utf8(
            validator.ROOT
            / "common"
            / "opinion_modifiers"
            / "PRC_OCS_opinion_modifiers.txt"
        )
        self.assertIn("PRC_OCS_opinion_good = {", opinion_file)
        self.assertIn("value = 5000", opinion_file)
        compliance = block_text(
            political_text, "PRC_OCS_max_compliance_effect = {"
        )
        self.assertIn("every_controlled_state = {", compliance)
        # v2.9-test6 (D2): occupied states only (controlled but not owned);
        # add_compliance elsewhere spams "does not have resistance".
        self.assertIn("NOT = { is_owned_by = ROOT }", compliance)
        self.assertIn("has_resistance = yes", compliance)
        self.assertIn("set_compliance = 100", compliance)
        self.assertIn("is_ai = no", compliance)
        self.assertIn("set_resistance = 0", compliance)
        rules = block_text(
            political_text, "PRC_OCS_unlock_special_rules_effect = {"
        )
        for rule in (
            "can_send_volunteers",
            "can_create_factions",
            "can_join_factions",
            "can_boost_other_ideologies",
            "can_generate_female_aces",
            "can_generate_female_unit_leaders",
            "can_generate_female_country_leaders",
            "can_use_kamikaze_pilots",
        ):
            self.assertIn(f"set_rule = {{ {rule} = yes }}", rules)
        # v2.9-test6 (F2): the annex wargoal moved to the dedicated
        # PRC_OCS_create_wargoals decision.
        self.assertNotIn("create_wargoal = {", rules)
        # v2.9-test7 (F2): the justify-unlock rule belongs to the
        # special-rules button, not the wargoal button.
        self.assertIn(
            "set_rule = { can_only_justify_war_on_threat_country = no }", rules
        )

        # Decisions + guards.
        decision_text = validator.read_utf8(
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        )
        for name in (
            "PRC_OCS_adjust_subject_autonomy",
            "PRC_OCS_improve_relations",
            "PRC_OCS_max_compliance",
            "PRC_OCS_unlock_special_rules",
            "PRC_OCS_create_wargoals",
        ):
            block = block_text(decision_text, f"{name} = {{")
            self.assertIn("is_ai = no", block)
            self.assertIn("ai_will_do = { factor = 0 }", block)
        wargoals = section(generated("political"), "wargoals_effect")
        self.assertIn("PRC_OCS_wargoals_effect = yes", generated())
        self.assertIn("has_wargoal_against", wargoals)
        self.assertNotIn("can_only_justify_war_on_threat_country", wargoals)
        self.assertIn("create_wargoal = {", wargoals)
        self.assertIn("type = annex_everything", wargoals)

        # Bilingual loc for the four decisions.
        for language, path in (
            ("en", validator.ROOT / "localisation" / "english" / "PRC_OCS_l_english.yml"),
            ("zh", validator.ROOT / "localisation" / "simp_chinese" / "PRC_OCS_l_simp_chinese.yml"),
        ):
            loc = validator.read_utf8(path)
            for key in (
                "PRC_OCS_adjust_subject_autonomy",
                "PRC_OCS_adjust_subject_autonomy_desc",
                "PRC_OCS_improve_relations",
                "PRC_OCS_improve_relations_desc",
                "PRC_OCS_max_compliance",
                "PRC_OCS_max_compliance_desc",
                "PRC_OCS_unlock_special_rules",
                "PRC_OCS_unlock_special_rules_desc",
                "PRC_OCS_create_wargoals",
                "PRC_OCS_create_wargoals_desc",
            ):
                self.assertIn(key + ":0", loc, f"{language}: {key}")

    def test_v29_test6_d3_flag_clearing_contract(self) -> None:
        """v2.9-test6 (D3): refresh clears every completion flag when the
        state drops back below the threshold, so the repeatable factory
        decisions re-arm after manual demolition."""
        text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        )
        start = text.index("PRC_OCS_refresh_industrial_priority_flags_effect = {")
        depth = 0
        brace = text.index("{", start)
        end = None
        for index in range(brace, len(text)):
            if text[index] == "{":
                depth += 1
            elif text[index] == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        block = text[start:end]
        # Every set_state_flag has a matching clr_state_flag in the same
        # block (refinery/fuel_silo/dockyard/industrial_complex/arms_factory).
        for flag in (
            "PRC_OCS_refinery_target_complete",
            "PRC_OCS_fuel_silo_target_complete",
            "PRC_OCS_coastal_dockyards_queued",
            "PRC_OCS_civilian_industry_queued",
            "PRC_OCS_arms_factories_queued",
        ):
            self.assertIn(f"set_state_flag = {flag}", block)
            self.assertIn(f"clr_state_flag = {flag}", block)
        self.assertEqual(block.count("clr_state_flag ="), 5)

    def test_v29_test6_f5_law_labels_contract(self) -> None:
        """v2.9-test6 (F5): law-menu option labels match the official Chinese
        localisation; special-law source annotation present in the desc."""
        zh = validator.read_utf8(
            validator.ROOT
            / "localisation"
            / "simp_chinese"
            / "PRC_OCS_l_simp_chinese.yml"
        )
        for label in (
            "与世隔绝", "孤立主义", "前期动员", "部分动员", "总动员",
            "总体战", "国家防卫体制", "重视出口", "非军事化国家",
            "志愿兵役制", "按要求服兵役", "所有成人服兵役", "榨干他们",
        ):
            self.assertIn(f'"{label}"', zh, label)
        self.assertIn("自给自足来自德国国策", zh)
        self.assertIn("拉满支持度", zh)
        self.assertIn("切换国体", zh)
        en = validator.read_utf8(
            validator.ROOT / "localisation" / "english" / "PRC_OCS_l_english.yml"
        )
        for label in (
            '"Undisturbed Isolation"', '"Isolation"', '"Early Mobilisation"',
            '"Partial Mobilisation"', '"Total Mobilisation"',
            '"Totaler Krieg"', '"Export Focus"', '"Volunteer Only"',
            '"Scraping the Barrel"',
        ):
            self.assertIn(label, en, label)
        self.assertIn("Autarky from Germany", en)

    def test_v29_test6_d5_ideology_contract(self) -> None:
        """Four governments have separate confirmed support and party actions."""
        events_text = section(generated(), "click_ocs_confirm_effect")
        self.assertEqual(events_text.count("set_politics ="), 4)
        self.assertEqual(events_text.count("add_popularity ="), 4)
        for party in ("democratic", "fascism", "communism", "neutrality"):
            self.assertIn(f"set_politics = {{ ruling_party = {party} }}", events_text)
        for ideology in ("democratic", "fascism", "communism", "neutrality"):
            self.assertIn(
                f"add_popularity = {{ ideology = {ideology} popularity = 1.0 }}",
                events_text,
            )
        self.assertIn("id = PRC_OCS.79", validator.read_utf8(validator.ROOT / "events/PRC_OCS_events.txt"))
        self.assertNotIn("set_ideology", events_text)
        for language, path in (
            ("en", validator.ROOT / "localisation" / "english" / "PRC_OCS_l_english.yml"),
            ("zh", validator.ROOT / "localisation" / "simp_chinese" / "PRC_OCS_l_simp_chinese.yml"),
        ):
            loc = validator.read_utf8(path)
            self.assertNotIn("PRC_OCS.86.e", loc, f"{language}: orphan 86.e")
            for key in (
                "PRC_OCS.86.t",
                "PRC_OCS.86.a",
                "PRC_OCS.86.b",
                "PRC_OCS.87.a",
                "PRC_OCS.87.c",
                "PRC_OCS.79.t",
                "PRC_OCS.79.a",
                "PRC_OCS.79.b",
                "PRC_OCS.79.f",
            ):
                self.assertIn(key + ":0", loc, f"{language}: {key}")

    def test_v29_test6_d6_reactor_contract(self) -> None:
        """v2.9-test6 (D6): nuclear and commercial reactors share the state
        "reactors" slot; the queue picks commercial first with nuclear as
        else_if fallback, and the special-project capital grant skips when a
        commercial reactor already exists."""
        construction_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_construction_effects.txt"
        )
        start = construction_text.index(
            "PRC_OCS_queue_major_structures_effect = {"
        )
        depth = 0
        brace = construction_text.index("{", start)
        end = None
        for index in range(brace, len(construction_text)):
            if construction_text[index] == "{":
                depth += 1
            elif construction_text[index] == "}":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        block = construction_text[start:end]
        commercial_at = block.index("type = commercial_nuclear_reactor")
        nuclear_at = block.index("type = nuclear_reactor")
        self.assertLess(commercial_at, nuclear_at)
        self.assertIn("else_if = {", block)
        unlock_at = block.index("commercial_nuclear_reactor_tech = 1")
        state_loop_at = block.index("every_owned_state = {")
        self.assertLess(unlock_at, state_loop_at)
        self.assertIn('limit = { has_dlc = "Gotterdammerung" }', block)
        self.assertIn("popup = no", block[unlock_at:state_loop_at])
        preview = section(generated("panel_triggers", "scripted_triggers"), "state_queue_major_structures")
        # Locked reactors return no free slots before the execution-time grant.
        for before in (preview, block[:unlock_at]):
            self.assertIn('has_dlc = "Gotterdammerung"', before)
            self.assertIn("NOT = { has_tech = commercial_nuclear_reactor_tech }", before)
            for factory in ("industrial_complex", "arms_factory"):
                self.assertIn(f"building = {factory} size > 0 include_constructions = yes", before)
        for reactor in ("commercial_nuclear_reactor", "nuclear_reactor"):
            slots = f"building = {reactor} size > 0 include_constructions = yes"
            self.assertIn(slots, preview)
            self.assertIn(slots, block[:unlock_at])
            self.assertIn(slots, block[unlock_at:])
            self.assertIn(f"NOT = {{ {reactor} > 0 }}", block)
        self.assertIn("NOT = { nuclear_reactor_heavy_water > 0 }", block)
        self.assertIn("add_to_variable = { PRC_OCS_reactors = 1 }", block)
        special_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_special_project_effects.txt"
        )
        triggers = validator.read_utf8(
            validator.ROOT / "common" / "scripted_triggers" / "PRC_OCS_projects.txt"
        )
        for name in ("normal", "heavy_water"):
            eligibility = triggers.split("PRC_OCS_can_place_" + name + " = {", 1)[1].split("\n}", 1)[0]
            self.assertIn("is_controlled_by = ROOT", eligibility)
            self.assertIn("is_owned_by = ROOT", eligibility)
            self.assertIn("include_constructions = yes", eligibility)
            for reactor in ("nuclear_reactor", "commercial_nuclear_reactor", "nuclear_reactor_heavy_water"):
                self.assertIn("NOT = { " + reactor + " > 0 }", eligibility)
            self.assertIn("PRC_OCS_can_place_" + name + " = yes", special_text)

    def test_v29_test6_d7_d8_tech_contract(self) -> None:
        """v2.9-test6 (D7/D8): hidden legacy technologies are excluded from
        research_all and every year bucket; player point-checked no-start_year
        technologies land in the expected year buckets."""
        research_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_research_effects.txt"
        )
        year_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_year_tech_effects.txt"
        )
        legacy = (
            "gwtank", "basic_light_tank", "improved_light_tank",
            "advanced_light_tank", "basic_medium_tank", "basic_heavy_tank",
            "improved_heavy_tank", "amphibious_tank", "amphibious_tank_2",
            "improved_light_spaa", "early_fighter", "fighter1", "cv_fighter2",
            "naval_bomber1", "naval_bomber2", "naval_bomber3", "suicide_craft",
            "suicide_charge", "transport", "early_carrier", "basic_carrier",
            "early_battleship", "early_light_cruiser", "basic_light_cruiser",
            "basic_heavy_cruiser", "improved_destroyer", "coastal_defense_ships",
            "panzerschiffe", "ship_hull_super_heavy", "basic_submarine",
            "improved_submarine", "advanced_submarine", "pre_dreadnoughts",
        )
        for key in legacy:
            self.assertIsNone(
                re.search(rf"^\s*{key}\s*=\s*1\s*$", research_text, re.M),
                f"legacy key still in research_all: {key}",
            )
            self.assertIsNone(
                re.search(rf"^\s*{key}\s*=\s*1\s*$", year_text, re.M),
                f"legacy key still in year buckets: {key}",
            )
        # Player point-checked no-start_year techs in the year buckets.
        def bucket(name: str) -> str:
            start = year_text.index(f"PRC_OCS_research_year_{name}_effect = {{")
            depth = 0
            brace = year_text.index("{", start)
            end = None
            for index in range(brace, len(year_text)):
                if year_text[index] == "{":
                    depth += 1
                elif year_text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        end = index + 1
                        break
            return year_text[start:end]

        for key in (
            "radio", "mechanical_computing", "basic_fire_control_system",
            "damage_control_1", "damage_control_2", "damage_control_3",
            "excavation1", "concentrated_industry", "dispersed_industry",
            "fire_control_methods_1", "fire_control_methods_2",
            "fire_control_methods_3", "improved_heavy_armor_scheme",
        ):
            self.assertIn(f"{key} = 1", bucket("1936"), key)
        # Operation Postern 1.20.2.1 changed the fire control modules.
        self.assertNotIn("improved_fire_control_system = 1", bucket("1938"))
        self.assertIn("improved_fire_control_system = 1", bucket("1939"))
        self.assertNotIn("advanced_fire_control_system = 1", bucket("1939"))
        self.assertIn("advanced_fire_control_system = 1", bucket("1941"))
        # NSB-era current chassis keys must survive (not legacy).
        self.assertIn("gwtank_chassis = 1", research_text)

    def test_v29_test6_d9_variant_contract(self) -> None:
        """v2.9-test6 (D9): preset designs cover carrier fighters, carrier
        support, tactical bombers and all five top ship hulls in BOTH the PRC
        and the generic branches; the stockpile effects grant the new
        aircraft variants (ships stay out of stockpiles, engine limitation)."""
        equipment_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_equipment_effects.txt"
        )
        new_types = (
            "cv_small_plane_airframe_3",
            "cv_small_plane_cas_airframe_3",
            "medium_plane_airframe_3",
            "ship_hull_light_4",
            "ship_hull_cruiser_4",
            "ship_hull_heavy_4",
            "ship_hull_carrier_3",
            "ship_hull_submarine_4",
        )
        for tech in new_types:
            # PRC aircraft have a matching fallback for a missing design team.
            prc, generic = equipment_text.split("PRC_OCS_create_generic_variants_effect = {")
            self.assertEqual(prc.count(f"type = {tech}"), 2 if "airframe" in tech else 1, tech)
            self.assertEqual(generic.count(f"type = {tech}"), 1, tech)
        # PRC branch uses the PRC aviation MIO as design team; generic does not.
        prc_aviation = "mio:PRC_peoples_aviation_company_of_china_organization"
        self.assertGreaterEqual(equipment_text.count(prc_aviation), 3)
        stockpile_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_stockpile_effects.txt"
        )
        for tech in ("cv_small_plane_airframe_3", "cv_small_plane_cas_airframe_3",
                     "medium_plane_airframe_3"):
            self.assertEqual(
                stockpile_text.count(f"type = {tech}"), 2, tech
            )
        # Ships cannot be stockpiled (hulls are not equipment).
        self.assertNotIn("ship_hull_", stockpile_text)

    def test_one_delivery_per_supported_equipment_type(self):
        # A bare AT car or mechanized III request can select the same model
        # as an explicit variant_name. Count the resolved type only once.
        src, errors = validator.parse_script(generated("stockpile"))
        self.assertFalse(errors)
        for effect, expected in (("add_stockpile", 37), ("add_generic_stockpile", 38)):
            branch, = validator.direct_blocks(src, "PRC_OCS_" + effect + "_effect")
            regular = validator.direct_blocks(branch, "add_equipment_to_stockpile")
            evolved, = validator.direct_blocks(branch, "if")
            extra = validator.direct_blocks(evolved, "add_equipment_to_stockpile")
            self.assertEqual((len(regular), len(extra)), (expected, 3))
            seen = set()
            for entry in regular + extra:
                kind, = validator.direct_scalars(entry, "type")
                self.assertNotIn(kind, seen)
                seen.add(kind)
                self.assertEqual(validator.direct_scalars(entry, "amount"), ["1000000"])
                if kind in ("mechanized_equipment_3", "armored_car_at_equipment"):
                    self.assertEqual(len(validator.direct_scalars(entry, "variant_name")), 1)
            self.assertTrue({"mechanized_equipment_3", "armored_car_at_equipment"} <= seen)

    def test_first_design_unlocks_only_the_required_platforms(self):
        """The stand-alone button must also work in a fresh 1936 campaign."""
        prepare = section(generated("equipment"), "prepare_platforms_effect")
        ready = section(generated("panel_triggers", "scripted_triggers"), "platforms_ready")
        preset = section(generated("research"), "research_all_effect")
        allowed = set("""
            advanced_light_tank_chassis advanced_medium_tank_chassis advanced_heavy_tank_chassis
            amphibious_tank_chassis amphibious_drive main_battle_tank_chassis
            advanced_small_airframe advanced_medium_airframe advanced_large_airframe
            advanced_ship_hull_light advanced_ship_hull_cruiser advanced_ship_hull_heavy
            advanced_ship_hull_carrier advanced_ship_hull_submarine
        """.split())
        self.assertCountEqual(re.findall(r"(?m)^\s*(\w+) = 1$", prepare), allowed)
        self.assertCountEqual(re.findall(r"has_tech = (\w+)", ready), allowed)
        self.assertTrue(allowed <= set(re.findall(r"(?m)^\s*(\w+) = 1$", preset)))
        self.assertNotIn("set_country_flag", prepare)
        actions = validator.read_utf8(validator.ROOT / "common/scripted_effects/PRC_OCS_effects.txt")
        designs = section(actions, "designs_effect")
        before = designs.index("PRC_OCS_prepare_platforms_effect = yes")
        after = designs.index("PRC_OCS_platforms_ready = yes")
        self.assertLess(before, after)
        for branch in ("create_variants", "create_generic_variants"):
            self.assertLess(after, designs.index(f"PRC_OCS_{branch}_effect = yes"))
        self.assertNotRegex(designs, r"research_all|stockpile|initialize_effect")

    def test_prc_design_fallback_keeps_variant_and_stock_names(self):
        """Civil-war PRC tags and owners without the required DLC lack the two MIOs."""
        root, errors = validator.parse_script(generated("equipment"))
        self.assertFalse(errors)
        prc, = validator.direct_blocks(root, "PRC_OCS_create_variants_effect")
        guards = validator.direct_blocks(prc, "if")
        fallback = validator.direct_blocks(prc, "else")
        self.assertEqual((len(guards), len(fallback)), (2, 2))
        stock = section(generated("stockpile"), "add_stockpile_effect")
        for index, (team, expected) in enumerate([
            ("PRC_first_automative_works_organization", 2),
            ("PRC_peoples_aviation_company_of_china_organization", 9),
        ]):
            limit, = validator.direct_blocks(guards[index], "limit")
            self.assertEqual(validator.direct_scalars(limit, "has_dlc"), ["Arms Against Tyranny"])
            self.assertEqual(validator.direct_scalars(limit, "has_military_industrial_organization"), [team])
            def variants(block):
                return validator.direct_blocks(block, "create_equipment_variant")
            equipped, plain = variants(guards[index]), variants(fallback[index])
            self.assertEqual((len(equipped), len(plain)), (expected, expected))
            def signature(block):
                return [(a.key, signature(a.value) if isinstance(a.value, validator.Block) else a.value)
                        for a in block.assignments if a.key != "design_team"]
            for original, alternate in zip(equipped, plain):
                self.assertEqual(validator.direct_scalars(original, "design_team"), ["mio:" + team])
                self.assertFalse(validator.direct_scalars(alternate, "design_team"))
                self.assertEqual(signature(original), signature(alternate))
                name, = validator.direct_scalars(original, "name")
                self.assertIn(f'variant_name = "{name}"', stock)

    def test_v28_shared_mio_dlc_guards_contract(self) -> None:
        """v2.8 #7: 生成器按原版 allowed 生成机构守卫；PRC 引用双覆盖；FROM 豁免。"""
        scripts = parsed_repository()
        shared_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_shared_mio_effects.txt"
        ]
        shared_effect = next(
            assignment.value
            for assignment in shared_root.assignments
            if assignment.key == "PRC_OCS_configure_shared_mios_effect"
        )
        dlc_branch = validator.direct_blocks(shared_effect, "if")[0]

        def scalars(block: validator.Block, key: str) -> list[str]:
            found: list[str] = []
            for assignment in block.assignments:
                if assignment.key == key and isinstance(assignment.value, str):
                    found.append(assignment.value)
                elif isinstance(assignment.value, validator.Block):
                    found.extend(scalars(assignment.value, key))
            return found

        limits: dict[str, validator.Block] = {}
        guards: dict[str, list[str]] = {}
        for branch in validator.direct_blocks(dlc_branch, "if"):
            limit = validator.direct_blocks(branch, "limit")[0]
            company = validator.direct_scalars(
                limit, "has_military_industrial_organization"
            )
            self.assertEqual(len(company), 1)
            limits[company[0]] = limit
            guards[company[0]] = scalars(limit, "has_dlc")
        self.assertEqual(len(limits), 470)
        self.assertEqual(
            sum(1 for dlcs in guards.values() if dlcs), 380
        )
        # 1.20.2.1: allow nonstandard names but never revive a commented token.
        self.assertNotIn("ROM_malaxa_organization", limits)
        for org in ("CHI_shanghai_arsenal", "ROM_malaxa_organization_ba",
                    "ROM_malaxa_organization_2", "ROM_astra_works_organization",
                    "AFG_khyber_pass_rifling_org", "SIA_army_ordnance_department_organzation",
                    "PRC_shenyang_aircraft_corporation_organization_non_bba",
                    "PRC_harbin_aircraft_industry_group_organization_non_gtd",
                    "PRC_first_automative_works_organization_non_lar",
                    "CHI_beining_railway_tangshan_manufacturing_plant_organization"):
            self.assertIn(org, limits)
        # 点验：TfV 门禁机构守卫保真
        self.assertEqual(
            guards["NZL_nz_railways_2_organization"], ["Together for Victory"]
        )
        # 点验：GER_man 的 OR 结构保真（GER 分支无 DLC 要求、GRE 分支需 BfB）
        ger_man = limits["GER_man_organization"]
        self.assertEqual(guards["GER_man_organization"], ["Battle for the Bosporus"])
        self.assertEqual(
            sorted(scalars(ger_man, "original_tag")), ["GER", "GRE"]
        )
        # 点验：无 DLC 门禁的机构守卫只含 tag（USA 军械署）
        self.assertEqual(guards["USA_army_ordnance_department_organization"], [])
        # 点验：FROM 豁免机构（SOV_okmo）维持裸守卫
        sov_okmo = limits["SOV_okmo_organization"]
        self.assertEqual(
            [assignment.key for assignment in sov_okmo.assignments],
            ["has_military_industrial_organization"],
        )
        # 点验：PRC 引用双覆盖（红线 3）——同一 OR 块内同时含两形式
        for token in (
            "PRC_dalian_shipbuilding_company_organization",
            "CHI_camco_bomber_organization",
        ):
            dual = [
                block
                for block, _context in validator.walk_blocks(limits[token])
                if "PRC" in validator.direct_scalars(block, "tag")
                and "PRC" in validator.direct_scalars(block, "original_tag")
            ]
            self.assertGreaterEqual(len(dual), 1, f"{token} 缺 PRC 双覆盖守卫")

    def test_v28_maximize_mios_contract(self) -> None:
        """v2.8 F6: generic funds+size maximizer effect + player-only decision."""
        scripts = parsed_repository()
        mio_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_mio_effects.txt"
        ]
        maximize = next(
            assignment.value
            for assignment in mio_root.assignments
            if assignment.key == "PRC_OCS_maximize_mios_effect"
        )
        self.assertIsInstance(maximize, validator.Block)
        every = validator.direct_blocks(
            maximize, "every_military_industrial_organization"
        )
        self.assertEqual(len(every), 1)
        self.assertEqual(
            validator.direct_scalars(every[0], "add_mio_funds"), ["100000"]
        )
        self.assertEqual(
            validator.direct_scalars(every[0], "add_mio_size"), ["20"]
        )

        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        decision = next(
            assignment.value
            for assignment in category.assignments
            if assignment.key == "PRC_OCS_maximize_mios"
        )
        self.assertIsInstance(decision, validator.Block)
        available = validator.direct_blocks(decision, "available")[0]
        self.assertEqual(validator.direct_scalars(available, "is_ai"), ["no"])
        self.assertEqual(validator.direct_scalars(available, "always"), ["no"])
        self.assertFalse(validator.direct_blocks(decision, "complete_effect")[0].assignments)
        confirm = section(generated(), "click_ocs_confirm_effect")
        before, after = confirm.split("PRC_OCS_maximize_mios_effect = yes")
        limit = before.rsplit("limit = {", 1)[1]
        for requirement in ('has_dlc = "Arms Against Tyranny"', "has_country_flag = PRC_OCS_initialized",
                            "has_country_flag = PRC_OCS_preview", "NOT = { has_country_flag = PRC_OCS_mio_cd }"):
            self.assertIn(requirement, limit)
        self.assertIn("flag = PRC_OCS_mio_cd value = 1 days = 2", after.split("else_if", 1)[0])

    def test_v28_mio_trait_strength_contract(self) -> None:
        """v2.8 F7: trait_strength sums absolute equipment+production bonus
        magnitude and ignores organization-internal modifiers and non-numerics."""
        data = {
            "equipment_bonus": [("soft_attack", "0.3"), ("reliability", "-0.2")],
            "production_bonus": [("production_cost_factor", "-0.1")],
            "organization_modifier": [
                ("military_industrial_organization_funds_gain", "0.5")
            ],
            "all_parents": [("bare", "parent_a")],
        }
        self.assertAlmostEqual(
            generate_universal_mio_effect.trait_strength(data), 0.6
        )
        self.assertEqual(
            generate_universal_mio_effect.trait_strength(
                {"organization_modifier": [("x", "1.0")]}
            ),
            0.0,
        )
        self.assertEqual(
            generate_universal_mio_effect.trait_strength(
                {"equipment_bonus": [("a", "var:y")]}
            ),
            0.0,
        )

    def test_evolution_dependency_and_variant_contract(self) -> None:
        scripts = parsed_repository()
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        decision = next(
            assignment.value
            for assignment in category.assignments
            if assignment.key == "PRC_OCS_evolve_special_project_forces"
        )
        self.assertIsInstance(decision, validator.Block)
        visible = validator.direct_blocks(decision, "visible")[0]
        triggers = scripts[validator.ROOT / "common/scripted_triggers/PRC_OCS_panel_triggers.txt"]
        available = validator.direct_blocks(triggers, "PRC_OCS_can_evolve")[0]
        self.assertIn("PRC_OCS_can_evolve = yes", section(generated(), "click_ocs_confirm_effect"))
        self.assertEqual(set(validator.direct_scalars(available, "has_dlc")),
                         {"No Step Back", "Thunder at Our Gates", "Gotterdammerung"})
        for block in (visible, available):
            nested_blocks = [
                nested for nested, _ in validator.walk_blocks(block)
            ]
            self.assertEqual(
                [
                    value
                    for nested in nested_blocks
                    for value in validator.direct_scalars(nested, "tag")
                ],
                [],
            )
            self.assertEqual(
                [
                    value
                    for nested in nested_blocks
                    for value in validator.direct_scalars(nested, "original_tag")
                ],
                [],
            )
        self.assertEqual(
            set(validator.direct_scalars(available, "is_special_project_completed")),
            {
                "sp:sp_land_flamethrower_tank",
                "sp:sp_land_military_engineering_vehicles",
                "sp:sp_air_helicopter",
                "sp:sp_air_intercontinental_bomber",
                "sp:sp_air_mothership_aircraft",
                "sp:sp_air_axial_jet_engine",
            },
        )
        self.assertEqual(
            set(validator.direct_scalars(available, "has_tech")),
            {
                "tech_trucks",
                "amphibious_mechanized_infantry_2",
                "sp_armored_advanced_flamethrower_tech",
                "sp_armored_engineer_tech",
                "sp_armored_maintenance_tech",
                "sp_armored_signal_tech",
                "sp_helicopter_transport_pods_tech",
            },
        )
        # v2.8 B3: the legacy jet techs stay required only without the plane
        # designer DLC, so the evolved-forces decision is not permanently
        # greyed out with By Blood Alone (v2.8 K3 rounds 1-2 findings:
        # positive has_dlc branch releases BBA owners; the AND branch keeps
        # the v2.7 tech requirements without BBA).
        or_blocks = validator.direct_blocks(available, "OR")
        self.assertEqual(len(or_blocks), 1)
        self.assertEqual(
            validator.direct_scalars(or_blocks[0], "has_dlc"),
            ["By Blood Alone"],
        )
        self.assertEqual(
            validator.direct_blocks(or_blocks[0], "NOT"),
            [],
        )
        and_blocks = validator.direct_blocks(or_blocks[0], "AND")
        self.assertEqual(len(and_blocks), 1)
        self.assertEqual(
            set(validator.direct_scalars(and_blocks[0], "has_tech")),
            {"jet_strategic_bomber1", "jet_tactical_bomber2"},
        )

        military_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_military_effects.txt"
        ]
        evolution_effect = next(
            assignment.value
            for assignment in military_root.assignments
            if assignment.key == "PRC_OCS_evolve_special_project_forces_effect"
        )
        self.assertIsInstance(evolution_effect, validator.Block)
        prc_branch = validator.direct_blocks(evolution_effect, "if")[0]
        generic_branch = validator.direct_blocks(evolution_effect, "else")[0]
        self.assertEqual(
            validator.direct_scalars(
                prc_branch, "PRC_OCS_create_evolved_templates_effect"
            ),
            ["yes"],
        )
        self.assertEqual(
            validator.direct_scalars(
                generic_branch, "PRC_OCS_create_generic_evolved_templates_effect"
            ),
            ["yes"],
        )
        self.assertEqual(
            validator.direct_scalars(
                evolution_effect, "PRC_OCS_create_evolved_variants_effect"
            ),
            [],
        )
        self.assertEqual(
            validator.direct_scalars(
                prc_branch, "PRC_OCS_create_evolved_variants_effect"
            ),
            ["yes"],
        )
        self.assertEqual(
            validator.direct_scalars(
                generic_branch, "PRC_OCS_create_evolved_variants_effect"
            ),
            ["yes"],
        )
        self.assertEqual(
            validator.direct_scalars(
                evolution_effect, "set_country_flag"
            ),
            ["PRC_OCS_special_project_forces_evolved"],
        )

        equipment_path = (
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_equipment_effects.txt"
        )
        equipment_root = scripts[equipment_path]
        equipment_text = validator.read_utf8(equipment_path)
        evolved_equipment_text = equipment_text.split(
            "PRC_OCS_create_evolved_variants_effect = {", 1
        )[1]
        evolved_effect = next(
            assignment.value
            for assignment in equipment_root.assignments
            if assignment.key == "PRC_OCS_create_evolved_variants_effect"
        )
        self.assertEqual(
            sum(
                1
                for variant in validator.direct_blocks(
                    evolved_effect, "create_equipment_variant"
                )
                if validator.direct_scalars(variant, "name") == ["装甲支援车"]
            ),
            4,
        )
        self.assertEqual(
            evolved_equipment_text.count('name = "改进型履带登陆车"'), 1
        )
        amphibious_variant = next(
            variant
            for variant in validator.direct_blocks(
                next(
                    assignment.value
                    for assignment in equipment_root.assignments
                    if assignment.key == "PRC_OCS_create_evolved_variants_effect"
                ),
                "create_equipment_variant",
            )
            if validator.direct_scalars(variant, "name")
            == ["改进型履带登陆车"]
        )
        amphibious_upgrades = validator.direct_blocks(
            amphibious_variant, "upgrades"
        )[0]
        self.assertEqual(
            {
                assignment.key: assignment.value
                for assignment in amphibious_upgrades.assignments
            },
            {
                "tank_armor_upgrade": "5",
                "tank_engine_upgrade": "5",
                "tank_reliability_upgrade": "5",
                "mech_cost_upgrade": "5",
            },
        )
        for aircraft_name in (
            "喷气式战略轰炸机 I型",
            "喷气式战术轰炸机 II型",
            "空天母舰",
            "洲际轰炸机",
        ):
            self.assertEqual(
                evolved_equipment_text.count(f'name = "{aircraft_name}"'), 2
            )
        self.assertEqual(
            evolved_equipment_text.count(
                "design_team = mio:PRC_peoples_aviation_company_of_china_organization"
            ),
            4,
        )
        self.assertIn(
            "has_military_industrial_organization = "
            "PRC_peoples_aviation_company_of_china_organization",
            evolved_equipment_text,
        )
        self.assertNotIn("43式喷火预备", equipment_text)
        for parent_version in (1, 2, 3, 4):
            self.assertIn(f"parent_version = {parent_version}", equipment_text)

        # v2.9-test7 (F5): evolution equipment (helicopter / armored support
        # vehicles / flame tank) is granted by the stockpile effects behind
        # the evolved flag — never by the variant-creation effect itself.
        def block_text(text: str, header: str) -> str:
            start = text.index(header)
            depth = 0
            brace = text.index("{", start)
            for index in range(brace, len(text)):
                if text[index] == "{":
                    depth += 1
                elif text[index] == "}":
                    depth -= 1
                    if depth == 0:
                        return text[start : index + 1]
            raise AssertionError(f"unterminated block: {header}")

        evolved_block = block_text(
            equipment_text, "PRC_OCS_create_evolved_variants_effect = {"
        )
        self.assertNotIn("add_equipment_to_stockpile", evolved_block)
        stockpile_file = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_stockpile_effects.txt"
        )
        for effect_name in (
            "PRC_OCS_add_stockpile_effect = {",
            "PRC_OCS_add_generic_stockpile_effect = {",
        ):
            branch = block_text(stockpile_file, effect_name)
            self.assertIn(
                "has_country_flag = PRC_OCS_special_project_forces_evolved",
                branch,
            )
            self.assertIn("type = helicopter_equipment_1", branch)
            self.assertIn("type = armored_support_vehicle_1", branch)
            self.assertIn("type = medium_tank_flame_chassis_3", branch)

        template_root = scripts[
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_template_effects.txt"
        ]
        template_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_template_effects.txt"
        )
        self.assertNotIn("delete_unit_template_and_units =", template_text)
        evolved_templates = next(
            assignment.value
            for assignment in template_root.assignments
            if assignment.key == "PRC_OCS_create_evolved_templates_effect"
        )
        self.assertIsInstance(evolved_templates, validator.Block)
        templates = [t for b, _ in validator.walk_blocks(evolved_templates)
                     for t in validator.direct_blocks(b, "division_template")]
        headquarters = next(
            template
            for template in templates
            if validator.direct_scalars(template, "name") == ["司令部"]
        )
        self.assertEqual(validator.direct_scalars(headquarters, "template_counter"), ["0"])
        self.assertEqual(
            validator.direct_scalars(headquarters, "ingame_set_template_counter"),
            ["yes"],
        )
        self.assertEqual(
            validator.direct_scalars(headquarters, "localization_key"),
            ["ARMY_HQ_TEMPLATE_NAME"],
        )
        armor = next(
            template
            for template in templates
            if validator.direct_scalars(template, "name") == ["装甲师·进化型"]
        )
        self.assertEqual(validator.direct_scalars(armor, "template_counter"), [])
        self.assertEqual(
            validator.direct_scalars(armor, "ingame_set_template_counter"), []
        )
        armor_regiments = validator.direct_blocks(armor, "regiments")[0]
        self.assertEqual(
            [assignment.key for assignment in armor_regiments.assignments].count(
                "mechanized"
            ),
            12,
        )
        self.assertEqual(
            [assignment.key for assignment in armor_regiments.assignments].count(
                "medium_sp_artillery_brigade"
            ),
            6,
        )
        armor_regimental_support = validator.direct_blocks(
            armor, "regimental_support"
        )[0]
        support_keys = [
            assignment.key for assignment in armor_regimental_support.assignments
        ]
        self.assertEqual(support_keys.count("mot_fire_support"), 3)
        self.assertEqual(support_keys.count("medium_tank_destroyer_support"), 2)
        armored_marines = next(
            template
            for template in templates
            if validator.direct_scalars(template, "name")
            == ["海军陆战队装甲师·进化型"]
        )
        self.assertEqual(
            validator.direct_scalars(armored_marines, "template_counter"), []
        )
        self.assertEqual(
            validator.direct_scalars(
                armored_marines, "ingame_set_template_counter"
            ),
            [],
        )
        main_infantry_tank = next(
            template
            for template in templates
            if validator.direct_scalars(template, "name") == ["主力步坦师·进化型"]
        )
        self.assertEqual(
            validator.direct_scalars(main_infantry_tank, "template_counter"), ["104"]
        )
        self.assertEqual(
            validator.direct_scalars(
                main_infantry_tank, "ingame_set_template_counter"
            ),
            ["yes"],
        )
        main_regiments = validator.direct_blocks(main_infantry_tank, "regiments")[0]
        main_regiment_keys = [
            assignment.key for assignment in main_regiments.assignments
        ]
        self.assertEqual(main_regiment_keys.count("militia"), 15)
        self.assertEqual(main_regiment_keys.count("infantry"), 0)
        self.assertEqual(
            main_regiment_keys.count("medium_sp_artillery_brigade"), 3
        )
        self.assertEqual(
            main_regiment_keys.count("light_sp_artillery_brigade"), 0
        )

        generic_evolved_templates = next(
            assignment.value
            for assignment in template_root.assignments
            if assignment.key == "PRC_OCS_create_generic_evolved_templates_effect"
        )
        self.assertIsInstance(generic_evolved_templates, validator.Block)
        generic_templates = [t for b, _ in validator.walk_blocks(generic_evolved_templates)
                             for t in validator.direct_blocks(b, "division_template")]
        self.assertEqual(
            {
                validator.direct_scalars(template, "name")[0]
                for template in generic_templates
            },
            {
                "司令部",
                "装甲师·进化型",
                "海军陆战队装甲师·进化型",
                "主力步坦师·进化型",
            },
        )
        generic_main = next(
            template
            for template in generic_templates
            if validator.direct_scalars(template, "name") == ["主力步坦师·进化型"]
        )
        generic_main_regiments = validator.direct_blocks(
            generic_main, "regiments"
        )[0]
        generic_main_keys = [
            assignment.key for assignment in generic_main_regiments.assignments
        ]
        self.assertEqual(generic_main_keys.count("infantry"), 15)
        self.assertEqual(generic_main_keys.count("militia"), 0)
        self.assertEqual(
            generic_main_keys.count("medium_sp_artillery_brigade"), 3
        )
        self.assertEqual(
            generic_main_keys.count("light_sp_artillery_brigade"), 0
        )
        for template in generic_templates:
            self.assertEqual(
                validator.direct_scalars(template, "division_names_group"), []
            )
        self.assertEqual(
            validator.direct_scalars(generic_main, "template_counter"), []
        )
        self.assertEqual(
            validator.direct_scalars(
                generic_main, "ingame_set_template_counter"
            ),
            [],
        )

    def test_v26_choice_group_map_contract(self) -> None:
        """Every generated reward group maps to its own event, flag and menu."""
        mapping_path = (
            validator.ROOT
            / "docs"
            / "analysis"
            / "v2.6_特殊科研组事件映射.json"
        )
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        self.assertEqual(len(mapping), 26)
        flags = [item["flag"] for item in mapping]
        eids = [item["eid"] for item in mapping]
        self.assertEqual(len(set(flags)), len(flags))
        self.assertEqual(len(set(eids)), len(eids))
        self.assertEqual(eids, sorted(eids))
        for item in mapping:
            self.assertIn(item["specialization"], {"air", "land", "naval", "nuclear"})
        menuless = {
            item["reward"]
            for item in mapping
            if item["menu"] not in {48, 49, 50, 51}
        }
        self.assertEqual(menuless, set())
        shared_project = {}
        for item in mapping:
            shared_project.setdefault(item["project"], []).append(item["reward"])
        multi = {
            project: rewards
            for project, rewards in shared_project.items()
            if len(rewards) > 1
        }
        self.assertEqual(
            set(multi),
            {
                "sp_land_stronghold_network",
                "sp_naval_escort_carrier",
                "sp_naval_modern_battleship",
                "sp_naval_modern_carrier",
                "sp_naval_super_heavy_battleship",
                "sp_naval_support_ships",
                "sp_nuclear_reactor",
            },
        )
        flag_by_reward = {item["reward"]: item["flag"] for item in mapping}
        self.assertEqual(
            flag_by_reward["sp_land_reward_stronghold_network_breakthrough_in_concrete_reinforcement_01"],
            "PRC_OCS_sp_land_reward_stronghold_network_breakthrough_in_concrete_reinforcement_01_choice_done",
        )
        self.assertEqual(
            flag_by_reward["sp_naval_escort_carrier_unique_reward_a"],
            "PRC_OCS_sp_naval_escort_carrier_unique_reward_a_choice_done",
        )
        self.assertEqual(
            flag_by_reward["sp_nuclear_isotope_separation_choice_reward"],
            "PRC_OCS_sp_nuclear_isotope_separation_choice_reward_choice_done",
        )

    def test_v28_choice_group_map_contract(self) -> None:
        """v2.8 groups map to events 54-70 (menus 48/49/51/52)."""
        mapping = json.loads(
            (
                validator.ROOT
                / "docs"
                / "analysis"
                / "v2.8_特殊科研组事件映射.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(len(mapping), 17)
        flags = [item["flag"] for item in mapping]
        eids = [item["eid"] for item in mapping]
        self.assertEqual(len(set(flags)), len(flags))
        self.assertEqual(len(set(eids)), len(eids))
        self.assertEqual(eids, list(range(54, 71)))
        for item in mapping:
            self.assertIn(item["specialization"], {"land", "naval", "rocket", "nuclear"})
            self.assertIn(item["menu"], {48, 49, 51, 52})
        rocket_rewards = {
            item["reward"]
            for item in mapping
            if item["specialization"] == "rocket"
        }
        self.assertEqual(
            rocket_rewards,
            {
                "sp_rocket_design_choice_reward",
                "sp_rocket_guidance_system_choice_reward",
            },
        )
        # Every rocket group dispatches to the new menu 52.
        for item in mapping:
            if item["specialization"] == "rocket":
                self.assertEqual(item["menu"], 52)

    def test_v28_nuclear_design_choice_contract(self) -> None:
        """Claim 70B separately grants tech, then a guarded optional building."""
        events = validator.read_utf8(validator.ROOT / "events/PRC_OCS_choice_events_more.txt")
        self.assertIn("id = PRC_OCS.70", events)
        self.assertNotIn("set_technology", events)
        reward = section(generated("reward"), "award_70b_effect")
        self.assertIn("nuclear_reactor_heavy_water_flag", reward)
        self.assertIn("nuclear_reactor_heavy_water = 1", reward)
        self.assertIn("PRC_OCS_sp_nuclear_design_choice_reward_choice_done", reward)
        self.assertIn("PRC_OCS_place_heavy_water_effect = yes", reward)
        place = section(generated("special_project"), "place_heavy_water_effect")
        self.assertIn("PRC_OCS_can_place_heavy_water = yes", place)
        self.assertIn("type = nuclear_reactor_heavy_water", place)
        check = section(generated("projects", "scripted_triggers"), "can_place_heavy_water")
        for requirement in ("capital_scope", "is_controlled_by = ROOT", "is_owned_by = ROOT",
                            "include_constructions = yes", "commercial_nuclear_reactor", "nuclear_reactor"):
            self.assertIn(requirement, check)

    def test_v28_land_generic_bonuses_contract(self) -> None:
        """v2.8 #6: the land special-project completion grants the 9 positive
        generic equipment bonuses (armor/engine/artillery) with exact values."""
        import re

        effects_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_special_project_effects.txt"
        )
        self.assertIn("PRC_OCS_grant_land_generic_bonuses_effect = {", effects_text)
        self.assertIn(
            "PRC_OCS_grant_land_generic_bonuses_effect = yes", effects_text
        )
        expected = {
            "PRC_OCS_generic_armor_bonus_1": ["armor = {", "armor_value = 0.02"],
            "PRC_OCS_generic_armor_bonus_2": ["armor = {", "hardness = 0.02"],
            "PRC_OCS_generic_armor_bonus_3": [
                "armor = {", "armor_value = 0.02", "hardness = 0.02",
            ],
            "PRC_OCS_generic_engine_bonus_1": ["armor = {", "maximum_speed = 0.03"],
            "PRC_OCS_generic_engine_bonus_2": ["armor = {", "reliability = 0.03"],
            "PRC_OCS_generic_engine_bonus_3": [
                "armor = {", "maximum_speed = 0.03", "reliability = 0.03",
            ],
            "PRC_OCS_generic_artillery_bonus_1": ["artillery = {", "soft_attack = 0.02"],
            "PRC_OCS_generic_artillery_bonus_2": [
                "anti_tank = {", "hard_attack = 0.02",
                "anti_air = {", "air_attack = 0.02",
            ],
            "PRC_OCS_generic_artillery_bonus_3": [
                "artillery = {", "soft_attack = 0.02",
                "anti_tank = {", "hard_attack = 0.02",
                "anti_air = {", "air_attack = 0.02",
            ],
        }
        # Isolate each named bonus block and assert its equipment/stat/value
        # fragments, so a value or equipment-key typo fails the contract.
        starts = [
            m.start() for m in re.finditer(r"name = PRC_OCS_generic_", effects_text)
        ]
        starts.append(
            effects_text.index("PRC_OCS_complete_naval_special_projects_effect")
        )
        self.assertEqual(len(starts), len(expected) + 1)
        for name, fragments in expected.items():
            index = starts.index(effects_text.index("name = " + name))
            block = effects_text[starts[index]:starts[index + 1]]
            for frag in fragments:
                self.assertIn(frag, block, f"{name} missing {frag}")

    def test_v28_choice_group_tooltips_contract(self) -> None:
        """The named bonuses keep bilingual labels and unique option ownership."""
        text = generated("reward")
        owners = {}
        for lang in ("simp_chinese", "english"):
            labels = validator.read_utf8(validator.ROOT / "localisation" / lang / f"PRC_OCS_l_{lang}.yml")
            for eid in range(54, 70):
                for letter in projects.letters(eid):
                    option = f"{eid}{letter}"
                    body = section(text, f"award_{option}_effect")
                    # The same name can appear twice in exclusive NSB branches.
                    for name in re.findall(r"name = (PRC_OCS_\w+_bonus)", body):
                        self.assertEqual(owners.setdefault(name, option), option)
                        self.assertIn(f" {name}:0 ", labels)
        self.assertGreater(len(owners), 20)

    def test_v28_cruiser_submarine_mtg_contract(self) -> None:
        """v2.8 N1: event 19 grants the cruiser-submarines technology to unlock
        the extra fuel-tank module under Man the Guns, keeps the range bonus
        without it, and grants the torpedo bonus unconditionally for option b
        (the light-battery module has no grantable technology)."""
        naval_text = section(generated("reward"), "award_19a_effect")
        self.assertNotIn("enable_equipment_modules", naval_text)
        self.assertIn("cruiser_submarines = 1", naval_text)
        self.assertIn('has_dlc = "Man the Guns"', naval_text)
        self.assertIn("sp_cruiser_submarine_eq_bonus_range", naval_text)
        attack = section(generated("reward"), "award_19b_effect")
        self.assertIn("sp_cruiser_submarine_eq_bonus_raiding", attack)
        self.assertIn("ship_hull_cruiser_submarine = {", attack)
        self.assertIn("cruiser_submarine = {", attack)
        self.assertEqual(attack.count("torpedo_attack = 0.1"), 2)

    def test_v28_rocket_decision_contract(self) -> None:
        """Rocket choices require their own actually completed and recorded project."""
        scripts = parsed_repository()
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        decisions = {
            assignment.key: assignment.value
            for assignment in category.assignments
        }
        decision = decisions["PRC_OCS_choose_rocket_special_project_bonuses"]
        self.assertIsInstance(decision, validator.Block)
        available = validator.direct_blocks(decision, "available")[0]
        self.assertEqual(validator.direct_scalars(available, "is_ai"), ["no"])
        self.assertEqual(validator.direct_scalars(available, "always"), ["no"])
        self.assertFalse(validator.direct_blocks(decision, "complete_effect")[0].assignments)
        triggers = generated("projects", "scripted_triggers")
        for eid, pid in [(68, "sp_rockets_flying_bomb"), (69, "sp_rockets_ballistic_missile")]:
            access = section(triggers, f"open_{eid}")
            self.assertIn(f"is_special_project_completed = sp:{pid}", access)
            self.assertIn(f"has_country_flag = PRC_OCS_from_{pid}", access)
            self.assertIn(f"NOT = {{ PRC_OCS_taken_{eid} = yes }}", access)
            self.assertIn("has_country_flag = PRC_OCS_" + projects.REWARDS[eid]["done"],
                          section(triggers, f"taken_{eid}"))

    def test_v26_dispatch_menu_z_contract(self) -> None:
        """Every applicable group (including the six manual groups) gates completion."""
        mapping = json.loads(
            (
                validator.ROOT
                / "docs"
                / "analysis"
                / "v2.6_特殊科研组事件映射.json"
            ).read_text(encoding="utf-8")
        ) + json.loads(
            (
                validator.ROOT
                / "docs"
                / "analysis"
                / "v2.8_特殊科研组事件映射.json"
            ).read_text(encoding="utf-8")
        )
        for item in mapping:
            reward = projects.REWARDS[int(item["eid"])]
            self.assertEqual(item["flag"], "PRC_OCS_" + reward["done"])
            self.assertEqual(item["project"], reward["project"])
        text = section(generated("special_project"), "sp_totals_effect")
        for group in ("air", "land", "naval", "nuclear", "rocket"):
            done = f"set_country_flag = PRC_OCS_{group}_special_project_choices_done"
            self.assertEqual(text.count(done), 1)
            gate = text.split(done)[0].rsplit("limit = {", 1)[1]
            self.assertIn(f"PRC_OCS_done_{group} = PRC_OCS_total_{group}", gate)
            expected = {k for k in projects.REWARDS if projects.group_of(k) == group}
            self.assertEqual({int(eid) for eid in re.findall(r"PRC_OCS_taken_(\d+) = yes", gate)}, expected)
            for eid in expected:
                self.assertIn("PRC_OCS_allowed_" + projects.REWARDS[eid]["project"], gate)

    def test_v27_skull_divisions_contract(self) -> None:
        """v2.7 one-click skull divisions: single player-only decision applying
        the daliwan-proven passive-XP idea (7 days), with the obsolete drill
        variant fully removed."""
        scripts = parsed_repository()
        decision_root = scripts[
            validator.ROOT / "common" / "decisions" / "PRC_OCS_decisions.txt"
        ]
        category = decision_root.assignments[0].value
        self.assertIsInstance(category, validator.Block)
        decisions = {
            assignment.key: assignment.value
            for assignment in category.assignments
        }
        self.assertNotIn("PRC_OCS_full_training", decisions)
        self.assertIn("PRC_OCS_skull_divisions", decisions)
        decision = decisions["PRC_OCS_skull_divisions"]
        self.assertIsInstance(decision, validator.Block)
        self.assertEqual(
            validator.direct_scalars(decision, "days_re_enable"), ["1"]
        )
        self.assertEqual(
            validator.direct_scalars(decision, "fire_only_once"), ["no"]
        )
        available = validator.direct_blocks(decision, "available")[0]
        self.assertEqual(validator.direct_scalars(available, "is_ai"), ["no"])
        self.assertEqual(
            validator.direct_scalars(available, "has_country_flag"), []
        )
        self.assertEqual(validator.direct_scalars(available, "always"), ["no"])
        self.assertFalse(validator.direct_blocks(decision, "complete_effect")[0].assignments)
        panel = generated()
        reward = "add_timed_idea = { idea = PRC_OCS_skull_divisions days = 7 }"
        self.assertEqual(panel.count(reward), 1)
        row = section(panel, "click_ocs_row_5_effect")
        self.assertIn(reward, row)
        self.assertIn("NOT = { has_idea = PRC_OCS_skull_divisions }", row.split(reward)[0].rsplit("limit = {", 1)[1])
        self.assertNotIn("country_event = { id = PRC_OCS.53 }", panel)
        self.assertNotIn("set_training_level", validator.read_utf8(
            validator.ROOT / "common" / "scripted_effects" / "PRC_OCS_military_effects.txt"
        ))

        # Single idea inside the vanilla ideas = { country = { ... } } container.
        ideas_root = scripts[
            validator.ROOT / "common" / "ideas" / "PRC_OCS_military_ideas.txt"
        ]
        ideas_block = next(
            assignment.value
            for assignment in ideas_root.assignments
            if assignment.key == "ideas"
        )
        country = next(
            assignment.value
            for assignment in ideas_block.assignments
            if assignment.key == "country"
        )
        ideas = {
            assignment.key: assignment.value
            for assignment in country.assignments
        }
        self.assertEqual(set(ideas), {"PRC_OCS_skull_divisions"})
        idea = ideas["PRC_OCS_skull_divisions"]
        self.assertIsInstance(idea, validator.Block)
        available_idea = validator.direct_blocks(idea, "available")[0]
        self.assertEqual(
            validator.direct_scalars(available_idea, "is_ai"), ["no"]
        )
        modifier = validator.direct_blocks(idea, "modifier")[0]
        scalar_map = {
            assignment.key: assignment.value
            for assignment in modifier.assignments
        }
        self.assertEqual(scalar_map["experience_gain_army_unit"], "80000")
        self.assertEqual(scalar_map["experience_gain_navy_unit"], "80000")
        self.assertEqual(scalar_map["experience_gain_army_unit_factor"], "80")
        self.assertEqual(scalar_map["experience_gain_navy_unit_factor"], "50")

        events_text = validator.read_utf8(
            validator.ROOT / "events" / "PRC_OCS_events.txt"
        )
        self.assertIn("id = PRC_OCS.53", events_text)
        self.assertNotIn("id = PRC_OCS.52", events_text)
        localisation = (
            validator.read_utf8(validator.ROOT / "localisation" / "english" / "PRC_OCS_l_english.yml")
            + "\n"
            + validator.read_utf8(validator.ROOT / "localisation" / "simp_chinese" / "PRC_OCS_l_simp_chinese.yml")
        )
        for key in (
            "PRC_OCS_skull_divisions",
            "PRC_OCS_skull_divisions_idea",
            "PRC_OCS.53.t",
        ):
            self.assertIn(key, localisation)
        for stale in (
            "PRC_OCS_full_training",
            "PRC_OCS_drill_troops_idea",
        ):
            self.assertNotIn(stale, localisation)

    def test_v27_choice_tooltips_contract(self) -> None:
        """Every choice has a bilingual summary and a matching actual grant."""
        payloads = generated("reward")
        # 45B is the neutral option. 45C deliberately maps to vanilla pick_b.
        naval_picks = {
            43: {
                "a": "sp_naval_support_ships_pick_a",
                "b": "sp_naval_support_ships_pick_b",
                "c": "sp_naval_support_ships_pick_c",
            },
            44: {
                "a": "sp_naval_repair_ships_pick_a",
                "b": "sp_naval_repair_ships_pick_b",
                "c": "sp_naval_repair_ships_pick_c",
            },
            45: {
                "a": "sp_naval_underway_replenishment_pick_a",
                "c": "sp_naval_underway_replenishment_pick_b",
            },
        }
        for eid, item in projects.REWARDS.items():
            for i, letter in enumerate(projects.letters(eid), 1):
                option = section(payloads, f"award_{eid}{letter}_effect")
                self.assertIn(f"PRC_OCS_picked_{eid}_{letter}", option)
                self.assertIn(f"PRC_OCS_may_{eid}{letter} = yes", option)
                for lang in ("zh", "en"):
                    self.assertTrue(all(item[lang][i].split("|")))
                if eid in naval_picks:
                    choices = re.findall(r"(sp_naval_\w+_pick_[abc]) = 1", option)
                    expected = naval_picks[eid].get(letter)
                    self.assertEqual(choices, [expected] if expected else [])
        for lang in ("simp_chinese", "english"):
            text = validator.read_utf8(validator.ROOT / "localisation" / lang /
                                       f"PRC_OCS_panel_l_{lang}.yml")
            for name in ("pick_preview", "read_receipt"):
                full = re.findall(rf" PRC_OCS_ui_{name}_\d+:0 .+", text)
                self.assertGreaterEqual(len(full), 132)

    def test_v28_agency_training_centers_contract(self) -> None:
        """v2.8 feedback B1: the unlock-all-agency-upgrades decision must also
        cover the vanilla 'localized training center' operative-branch
        upgrade."""
        decisions_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "decisions"
            / "PRC_OCS_decisions.txt"
        )
        self.assertIn(
            "upgrade_intelligence_agency = upgrade_training_centers",
            decisions_text,
        )

    def test_v28_legacy_jet_techs_gated_without_bba_contract(self) -> None:
        """v2.8 feedback B3: legacy pre-BBA jet airframe techs and their
        maxed equipment variants are granted only when By Blood Alone is
        absent."""
        special_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_special_project_effects.txt"
        )
        equipment_text = validator.read_utf8(
            validator.ROOT
            / "common"
            / "scripted_effects"
            / "PRC_OCS_equipment_effects.txt"
        )
        guard = 'has_dlc = "By Blood Alone"'
        self.assertIn(guard, special_text)
        for key in (
            "jet_fighter1 = 1",
            "jet_fighter2 = 1",
            "jet_tactical_bomber1 = 1",
            "jet_tactical_bomber2 = 1",
            "jet_strategic_bomber1 = 1",
        ):
            pos = special_text.index(key)
            self.assertIn(guard, special_text[pos - 300:pos])
        for key in (
            "type = jet_strat_bomber_equipment_1",
            "type = jet_tac_bomber_equipment_2",
        ):
            positions = [
                pos
                for pos in range(len(equipment_text))
                if equipment_text.startswith(key, pos)
            ]
            self.assertEqual(len(positions), 2)
            for pos in positions:
                self.assertIn(guard, equipment_text[pos - 1200:pos])
        # The evolved-forces decision must not unconditionally require the
        # legacy jet techs either (v2.8 K3 rounds 1-2): its parsed polarity is
        # asserted by test_evolution_dependency_and_variant_contract, which
        # checks the positive has_dlc release branch and the AND tech branch.

    def test_stable_version_metadata_contract(self) -> None:
        descriptor = validator.read_utf8(validator.ROOT / "descriptor.mod")
        version = validator.descriptor_value(descriptor, "version")
        self.assertIsNotNone(version)
        errors: list[str] = []
        validator.check_version_metadata(version, errors)
        self.assertEqual(errors, [])

        # 新契约（2026-09-05 起）：薄入口 AGENTS.md 与发布细节权威
        # docs/DEVELOPMENT.md 不登记版本号；二者缺失版本标记也必须通过。
        agents_text = validator.read_utf8(validator.ROOT / "AGENTS.md")
        development_text = validator.read_utf8(
            validator.ROOT / "docs" / "DEVELOPMENT.md"
        )
        self.assertNotIn(f"当前稳定基准：**v{version}**", agents_text)
        self.assertNotIn(f"v{version} 是当前稳定基准", development_text)

        # 反向失败保护：承担版本职责的文件（以当前状态权威 README_FIRST
        # 为代表）缺失或过期标记时仍必须失败，不得只删断言。
        stale_errors: list[str] = []
        validator.check_version_metadata("9.9", stale_errors)
        self.assertTrue(any("v9.9" in error for error in stale_errors))
        self.assertTrue(any("README_FIRST" in error for error in stale_errors))

    def test_explicit_vanilla_path_is_machine_independent(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            (root / "common").mkdir()
            self.assertEqual(hoi4_paths.resolve_vanilla_path(root), root)

    def test_tagged_release_payload_is_frozen(self) -> None:
        """The stable-version tag pins the release inputs of the current
        descriptor version (so an already-released version cannot drift),
        while development/test versions are exempt automatically."""
        descriptor = validator.read_utf8(
            build_release.ROOT / "descriptor.mod"
        )
        version = validator.descriptor_value(descriptor, "version")
        self.assertIsNotNone(version)
        if build_release.is_test_version(version):
            return
        paths = build_release.release_payload_paths(version)
        self.assertIn(build_release.ROOT / "descriptor.mod", paths)
        self.assertIn(
            build_release.ROOT
            / "docs"
            / "baseline"
            / f"README_v{version}_正式版.md",
            paths,
        )
        build_release.verify_tagged_release_payload(version)

    def test_release_staging_normalizes_line_endings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            text_path = root / "localisation.yml"
            image_path = root / "thumbnail.png"
            text_path.write_bytes(b"\xef\xbb\xbfline1\r\nline2\rline3\n")
            image_bytes = b"\x89PNG\r\n\x1a\n\r\n"
            image_path.write_bytes(image_bytes)

            build_release.normalize_release_tree(root)

            self.assertEqual(
                text_path.read_bytes(), b"\xef\xbb\xbfline1\nline2\nline3\n"
            )
            self.assertEqual(image_path.read_bytes(), image_bytes)

    def test_test_build_package_routing(self) -> None:
        self.assertTrue(build_release.is_test_version("2.2-test1"))
        self.assertFalse(build_release.is_test_version("2.2"))
        docs = build_release.package_docs("2.2-test1")
        self.assertEqual(len(docs), 2)
        self.assertTrue(all(path.parent.name == "testing" for path in docs))

    def test_versioned_release_helpers(self) -> None:
        self.assertEqual(
            publish_github_release.ascii_asset_name("2.6"),
            "OCS_one_click_sandbox_start_v2.6.zip",
        )
        self.assertEqual(
            publish_workshop.changenote_file("2.6").name,
            "v2.6工坊更新摘要.txt",
        )
        self.assertEqual(
            publish_workshop.vdf_escape('a\\b"c\r\nd'),
            'a\\\\b\\"c\nd',
        )
        self.assertEqual(
            publish_workshop.mod_title(),
            # HOI4 uses this exact name when matching mods in a save.
            "开局一键爽玩 / One-Click Sandbox Start",
        )
        description = publish_workshop.description_file("2.9").read_text(
            encoding="utf-8-sig"
        )
        self.assertIn(
            publish_workshop.ESSENTIAL_DESCRIPTION_OPENING,
            description,
        )

    def test_workshop_vdf_updates_title_description_and_changenote(self) -> None:
        with tempfile.TemporaryDirectory() as temp_name:
            root = Path(temp_name)
            content = root / "content"
            content.mkdir()
            (content / "thumbnail.png").write_bytes(b"preview")
            vdf = publish_workshop.build_vdf(
                content,
                root,
                "开局一键爽玩 / One-Click Sandbox Start v9.9",
                "description",
                "changenote",
            ).read_text(encoding="utf-8")
            self.assertIn(
                '"title"\t\t"开局一键爽玩 / One-Click Sandbox Start v9.9"',
                vdf,
            )
            self.assertIn('"description"\t\t"description"', vdf)
            self.assertIn('"changenote"\t\t"changenote"', vdf)

    # ---- 实机监测机制（A 立项）契约 ----

    def test_selftest_effects_are_generated_and_consistent(self) -> None:
        """自检套件生成产物与生成器一致（防漂移），且含固定用例与映射派生用例。"""
        import os
        import subprocess
        import sys
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        result = subprocess.run(
            [sys.executable, str(validator.ROOT / "tools" / "generate_selftest_effects.py"), "--check"],
            cwd=validator.ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="replace", env=env)
        self.assertEqual(result.returncode, 0, (result.stdout or "") + (result.stderr or ""))
        text = (validator.ROOT / "common" / "scripted_effects" / "PRC_OCS_selftest_effects.txt") \
            .read_text(encoding="utf-8")
        self.assertIn("PRC_OCS_selftest_run_suite = {", text)
        # 8 个固定用例和全部 49 组，含早期 6 组手写事件。
        cases = sorted(set(re.findall(r"\bOCS_TEST\s+(?:PASS|FAIL)\s+([A-Za-z0-9_.\-]+)", text)))
        self.assertEqual(len(cases), 57)
        self.assertNotIn("PRC_OCS_configure_shared_mios_effect = yes", text)
        self.assertIn("has_mio_number_of_completed_traits > 0", text)
        for eid in projects.REWARDS:
            self.assertIn(f"choice_group_{eid}", cases)
            for letter in projects.letters(eid):
                self.assertIn(f"PRC_OCS_picked_{eid}_{letter}", text)
        for name in ("init_flag", "skull_idea", "mio_exists", "mio_size_max",
                     "mio_shared_chain", "jet_polarity", "n1_cruiser_submarine",
                     "b6_heavy_water"):
            self.assertIn(name, cases)
        self.assertIn("choice_group_22", cases)
        self.assertIn("choice_group_70", cases)

    def test_selftest_event_is_triggered_only_with_loc_keys(self) -> None:
        """自检入口事件 is_triggered_only、无决议入口；双语本地化键存在且对等。"""
        event_text = (validator.ROOT / "events" / "PRC_OCS_selftest_events.txt") \
            .read_text(encoding="utf-8")
        self.assertIn("add_namespace = PRC_OCS_selftest", event_text)
        self.assertIn("id = PRC_OCS_selftest.1", event_text)
        self.assertIn("is_triggered_only = yes", event_text)
        self.assertIn("PRC_OCS_selftest_run_suite = yes", event_text)
        en = (validator.ROOT / "localisation" / "english" / "PRC_OCS_l_english.yml") \
            .read_text(encoding="utf-8-sig")
        zh = (validator.ROOT / "localisation" / "simp_chinese" / "PRC_OCS_l_simp_chinese.yml") \
            .read_text(encoding="utf-8-sig")
        for key in ("PRC_OCS_selftest.1.t", "PRC_OCS_selftest.1.d", "PRC_OCS_selftest.1.a"):
            self.assertIn(key + ":0", en, f"英文缺键 {key}")
            self.assertIn(key + ":0", zh, f"中文缺键 {key}")

    def test_selftest_effects_respect_red_lines(self) -> None:
        """自检套件不触碰红线：无决议（AI 守卫不涉及）、每 if 单 limit、不重命名既有键。"""
        text = (validator.ROOT / "common" / "scripted_effects" / "PRC_OCS_selftest_effects.txt") \
            .read_text(encoding="utf-8")
        for name in re.findall(r"^PRC_OCS_selftest_(\w+) = \{", text, re.MULTILINE):
            self.assertTrue(name.startswith(("init", "skull", "mio", "jet", "n1", "b6", "choice", "run")),
                            f"未登记的自检用例名：{name}")
        # 每个 if 块内只有一个 limit（解析器结构检查已覆盖；此处抽查生成模板产物）
        parsed, errors = validator.parse_script(text)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
