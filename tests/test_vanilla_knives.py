"""Vanilla knives in the skins output, on a tiny invented set of game files (no network, no database).

    python -m unittest
"""
import unittest
from unittest import mock

import vdf

from cs_parser import db
from cs_parser.items_parser import ItemsParser

ITEMS_GAME = {
    # Sections the parser expects but these tests do not need.
    **dict.fromkeys([
        "campaign_definitions", "skirmish_modes", "skirmish_rank_info", "recipes", "pro_event_results",
        "pro_players", "pro_teams", "items_game_live", "colors", "qualities", "graffiti_tints", "attributes",
        "sticker_kits", "music_definitions", "client_loot_lists", "seasonaloperations", "revolving_loot_lists",
        "item_sets", "keychain_definitions"], {}),
    "rarities": {"legendary": {"value": "5"}},
    "prefabs": {
        "melee": {},
        "melee_unusual": {"prefab": "melee"},
        "hands": {},
        "hands_paintable": {"prefab": "hands"},
        "primary": {},
        "weapon_ak47_prefab": {"prefab": "primary", "item_name": "#AK"},
    },
    "items": {
        "7": {"name": "weapon_ak47", "prefab": "weapon_ak47_prefab", "baseitem": "1"},
        "41": {"name": "weapon_knifegg", "prefab": "melee", "item_name": "#Knife", "baseitem": "0"},
        "42": {"name": "weapon_knife", "prefab": "melee", "item_name": "#Knife", "baseitem": "1"},
        "507": {"name": "weapon_knife_karambit", "prefab": "melee_unusual", "item_name": "#Karambit"},
        "5030": {"name": "sporty_gloves", "prefab": "hands_paintable", "item_name": "#Gloves"},
    },
    "paint_kits": {
        "0": {"name": "default", "description_tag": "#Default", "wear_default": "0.1",
              "wear_remap_min": "0.06", "wear_remap_max": "0.8"},
        "38": {"name": "aa_fade", "description_tag": "#Fade", "wear_remap_min": "0", "wear_remap_max": "0.08"},
        "44": {"name": "aq_oiled", "description_tag": "#Hardened"},
    },
    "paint_kits_rarity": {"aa_fade": "legendary", "aq_oiled": "legendary"},
}
TOKENS = {"AK": "AK-47", "Knife": "Knife", "Karambit": "Karambit", "Gloves": "Sport Gloves",
          "Default": "Default", "Fade": "Fade", "Hardened": "Case Hardened"}
# The game has generated images only for finishes. Those of plain items are elsewhere.
PAK01_DIR = """
panorama/images/econ/default_generated/weapon_knife_karambit_aa_fade_light_png.vtex_c
panorama/images/econ/default_generated/weapon_knife_karambit_aq_oiled_light_png.vtex_c
panorama/images/econ/default_generated/sporty_gloves_aq_oiled_light_png.vtex_c
panorama/images/econ/weapons/base_weapons/weapon_knife_karambit_png.vtex_c
panorama/images/econ/weapons/base_weapons/weapon_knife_png.vtex_c
panorama/images/econ/weapons/base_weapons/weapon_ak47_png.vtex_c
"""


def parse_skins() -> dict:
    files = {
        "items_game.txt": vdf.dumps({"items_game": ITEMS_GAME}),
        "csgo_english.txt": vdf.dumps({"lang": {"Tokens": TOKENS}}),
        "pak01_dir.txt": PAK01_DIR,
    }
    parser = ItemsParser()
    with mock.patch("cs_parser.items_manager.requests.session") as session:
        session.return_value.get = lambda url: mock.Mock(text=files[url.rsplit("/", 1)[1]])
        parser.update_files()
    return parser.get_skins()


class VanillaKnifeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skins = parse_skins()

    def test_only_star_knives_exist_without_a_finish(self):
        self.assertEqual(set(self.skins), {
            "Karambit", "Karambit | Fade", "Karambit | Case Hardened", "Sport Gloves | Case Hardened"})

    def test_one_normal_and_one_stattrak_variant_for_all_exteriors(self):
        skin = self.skins["Karambit"]
        self.assertEqual(skin["variants"], [
            {"full_name": "★ Karambit", "wear_from": 0.0, "wear_to": 1.0, "wear_name": None, "kind": "Normal"},
            {"full_name": "★ StatTrak™ Karambit", "wear_from": 0.0, "wear_to": 1.0, "wear_name": None, "kind": "Stattrak"},
        ])
        self.assertIsNone(skin["collection"])

    def test_finishes_keep_their_wear_range(self):
        def paintkit_range(name):
            paintkit = self.skins[name]["paintkit"]
            return float(paintkit["wear_remap_min"]), float(paintkit["wear_remap_max"])

        self.assertEqual(paintkit_range("Karambit"), (0, 1))
        self.assertEqual(paintkit_range("Karambit | Fade"), (0, 0.08))
        self.assertEqual(paintkit_range("Karambit | Case Hardened"), (0.06, 0.8), "inherited from the default paintkit")
        self.assertEqual([v["full_name"] for v in self.skins["Karambit | Fade"]["variants"]], [
            "★ Karambit | Fade (Factory New)", "★ Karambit | Fade (Minimal Wear)",
            "★ StatTrak™ Karambit | Fade (Factory New)", "★ StatTrak™ Karambit | Fade (Minimal Wear)"])

    def test_database_rows(self):
        with mock.patch.object(db, "create_engine"), mock.patch.object(db, "Session"), \
                mock.patch.object(db.SQLModel.metadata, "create_all"), \
                mock.patch.object(db, "_insert_ignore") as insert:
            db.save_skins_to_db({"Karambit": self.skins["Karambit"]}, "unused")

        rows = [(call.args[1].name, call.args[2]) for call in insert.call_args_list]
        self.assertEqual(rows, [
            ("paintkits", {"codename": "weapon_knife_karambit", "name": "Karambit", "wear_min": 0.0, "wear_max": 1.0,
                           "item_code": "weapon_knife_karambit", "paintkit_code": "default",
                           "rarity": None, "kind": db.ItemKindEnum.gold}),
            ("paintkit_variants", {"full_name": "★ Karambit", "paintkit_codename": "weapon_knife_karambit",
                                   "wear_from": 0.0, "wear_to": 1.0, "wear_kind": None, "kind": 0}),
            ("paintkit_variants", {"full_name": "★ StatTrak™ Karambit", "paintkit_codename": "weapon_knife_karambit",
                                   "wear_from": 0.0, "wear_to": 1.0, "wear_kind": None, "kind": 1}),
        ])

    def test_prune_keeps_them(self):
        codenames, full_names = db._produced_keys(self.skins)
        self.assertIn("weapon_knife_karambit", codenames)
        self.assertLessEqual({"★ Karambit", "★ StatTrak™ Karambit"}, full_names)


if __name__ == "__main__":
    unittest.main()
