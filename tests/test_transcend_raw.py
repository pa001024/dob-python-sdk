"""裸 `transcend` 配置（线上存储形态）parity。

SDK 不一定能拿到 TS 预派生好的 `transcendEffects`：线上存储的是紧凑 `transcend`。
Rust 核心必须用随包数据模块原生派生载荷，否则带升华装备的构筑会静默少算（分叉）。
夹具与 `crates/dob-calc-core/tests/parity_transcend_raw.rs` 同源：
`transcend_raw_data.json` 是模块全集（含 `dnaseasonequip` / `dnaseasonprogress` / `transcendbuff`），
`transcend_raw_case.json` 的期望值由 TS `createCharBuildFromSettings` 实跑。
"""

import json
import math
import os
import unittest

from dna_builder_sdk.calc.build import build_state
from dna_builder_sdk.calc.engine import Engine
from dna_builder_sdk.calc.gamedata import GameDataTables
from dna_builder_sdk.calc.wasm import tables_to_modules_json

GOLDEN_DIR = os.path.join(os.path.dirname(__file__), "golden")


def _load(name):
    with open(os.path.join(GOLDEN_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def _raw_modules():
    return _load("transcend_raw_data.json")


def _tables(modules):
    return GameDataTables(
        {
            "chars": modules["char.data"],
            "mods": modules["mod.data"],
            "buffs": modules["buff.data"],
            "effects": [e for e in modules["effect.data"] if e],
            "weapons": modules["weapon.data"],
            "pets": modules["pet.data"],
            "pet_entries": modules.get("petTraits") or [],
            "monsters": [m for m in modules["monster.data"] if m],
            "transcend_equip": modules["dnaseasonequip.data"],
            "transcend_progress": modules["dnaseasonprogress.data"],
            "transcend_buff": modules["transcendbuff.data"],
        }
    )


class TestRawTranscendParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = _raw_modules()
        cls.tables = _tables(cls.modules)
        cls.cases = _load("transcend_raw_case.json")["cases"]

    def test_modules_wired_into_wasm_request(self):
        """三个升华模块必须进入 wasm 模块 JSON（Rust 派生载荷的唯一数据来源）。"""
        modules = json.loads(tables_to_modules_json(self.tables))
        self.assertTrue(modules["dnaseasonequip.data"]["affixes"])
        self.assertTrue(modules["dnaseasonequip.data"]["slots"])
        self.assertTrue(modules["dnaseasonprogress.data"]["talents"])
        self.assertTrue(modules["transcendbuff.data"]["UNIQUE_AFFIX_MAP"])

    def test_cases_match_ts(self):
        for case in self.cases:
            name = case["name"]
            engine = Engine(build_state(case["charId"], case["settings"], self.tables), self.tables)
            target = engine.calculate()
            want_target = case["expected"]["target"]
            self.assertTrue(
                math.isclose(target, want_target, rel_tol=1e-9, abs_tol=1e-9),
                f"{name} target: sdk={target!r} ts={want_target!r}",
            )
            attrs = engine.char_panel()
            for key, want in case["expected"]["attributes"].items():
                if not isinstance(want, (int, float)) or isinstance(want, bool):
                    continue
                got = attrs.get(key)
                self.assertTrue(
                    isinstance(got, (int, float))
                    and math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9),
                    f"{name} attrs.{key}: sdk={got!r} ts={want!r}",
                )


if __name__ == "__main__":
    unittest.main()
