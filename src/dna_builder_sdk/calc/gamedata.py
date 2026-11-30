"""游戏原始表加载：datapack 模块与测试 fixture 的统一入口。

TS 出处：`src/data/d/index.ts` 的 `rebuildStaticIndexes`（派生索引全部由原始条目表推导）。
datapack 模块键 = 文件名去 `.ts` 后缀（如 `buff.data.ts` → `buff.data`），一律取 `default` 导出。
"""

from __future__ import annotations

import math

from typing import Protocol, runtime_checkable

# datapack 模块键 → 表名
MODULE_DEFAULTS = {
    "chars": "char.data",
    "mods": "mod.data",
    "buffs": "buff.data",
    "effects": "effect.data",
    "weapons": "weapon.data",
    "pets": "pet.data",
    "pet_entries": "pet.data",
    "monsters": "monster.data",
    "traces": "trace.data",
    "transcend_equip": "dnaseasonequip.data",
    "transcend_progress": "dnaseasonprogress.data",
    "transcend_buff": "transcendbuff.data",
}

# 升华模块：整模块命名导出拼成对象（Rust `TranscendData::parse` 只读这些键）；
# ModuleStore 通道按 `模块 id:导出名` 逐数据集拉取。
TRANSCEND_MODULES = {
    "transcend_equip": ("dnaseasonequip", ("affixes", "slots", "inlays", "uniqueEquips")),
    "transcend_progress": ("dnaseasonprogress", ("talents", "stages")),
    "transcend_buff": ("transcendbuff", ("TRANSCEND_BUFFS", "UNIQUE_AFFIX_MAP")),
}

# 升华数据集导出名 → gameData 拉取口径（对象型按 `{key: value}` 归一化）
TRANSCEND_EXPORT_KINDS = {"UNIQUE_AFFIX_MAP": "object"}

# 表名 → pet.data 内的导出名（petEntrys 具名导出；魔灵表即 default 导出，对齐 gameData `pet` 数据集）
PET_EXPORTS = {"pets": "default", "pet_entries": "petEntrys"}

# 对象型表：模块 default 导出是 `{key: [...]}`（traceEffectData），其余表默认导出为数组
OBJECT_TABLES = frozenset({"traces"})

# 表名 → gameData 数据集 id（default 导出占用模块 id，具名导出用 模块:导出名）
DATASET_DEFAULTS = {
    "chars": "char",
    "mods": "mod",
    "buffs": "buff",
    "effects": "effect",
    "weapons": "weapon",
    "pets": "pet",
    "pet_entries": "pet:petEntrys",
    "monsters": "monster",
    "traces": "trace",
    "transcend_equip": "dnaseasonequip",
    "transcend_progress": "dnaseasonprogress",
    "transcend_buff": "transcendbuff",
}

# 表名 → gameData 拉取口径（对象型表按 object 归一化）
DATASET_KINDS = {"traces": "object"}

# 溯源根源上限（与 TS `TRACE_LEVEL_MAX` 同口径）
TRACE_LEVEL_MAX = 7

# 技能等级固定模式：有第 N 根源时直接产出的属性键（全角色一致）
_TRACE_SKILL_LEVEL_PATTERNS = (
    (3, {"E技能等级": 2, "P技能等级": 1}),
    (5, {"Q技能等级": 2, "P技能等级": 1}),
)
_TRACE_SKILL_LEVEL_NOTE = "技能等级固定模式（3 溯 战技+2/被动+1、5 溯 终结技+2/被动+1）"
# 等级 1 物化时需要四舍五入的属性（与 LeveledBuff 同口径）
_TRACE_ROUNDED_ATTRS = frozenset({"神智回复", "单次神智回复"})


@runtime_checkable
class TableSource(Protocol):
    """原始表数据源抽象接口：两种加载通道的统一入口。

    - 全量通道：`DataPackStore`（versions.json + `<ver>.zip` 整包下载）
    - 按需通道：`ModuleStore`（经 gameData GraphQL 按 dataset 分页拉取）

    两者都实现 `load_tables()`，上层（`Engine` / `snapshot_from_online` /
    示例脚本）只依赖本接口。
    """

    def load_tables(self) -> "GameDataTables":
        """加载并返回可直接给 `Engine` 使用的原始表容器。"""
        ...


def resolve_tables(source: "GameDataTables | TableSource") -> "GameDataTables":
    """把 `GameDataTables | TableSource` 归一为 `GameDataTables`。

    - `GameDataTables`：原样返回；
    - 具 `load_tables` 者：调用并返回其结果；其余一律 `TypeError`。
    """
    if isinstance(source, GameDataTables):
        return source
    loader = getattr(source, "load_tables", None)
    if callable(loader):
        return loader()
    raise TypeError(f"无法解析原始表数据源: {type(source).__name__}（需 GameDataTables 或实现 load_tables()）")


class GameDataTables:
    """原始表容器：lists + 派生索引（对齐 d/index.ts 的 Map 系）。"""

    def __init__(self, raw: dict):
        self.raw = raw
        self.chars: list = list(raw.get("chars") or [])
        self.mods: list = list(raw.get("mods") or [])
        self.buffs: list = list(raw.get("buffs") or [])
        self.effects: list = list(raw.get("effects") or [])
        self.weapons: list = list(raw.get("weapons") or [])
        self.pets: list = list(raw.get("pets") or [])
        self.pet_entries: list = list(raw.get("pet_entries") or [])
        self.monsters: list = list(raw.get("monsters") or [])
        self.traces: dict = dict(raw.get("traces") or {})
        self.transcend_equip: dict = dict(raw.get("transcend_equip") or {})
        self.transcend_progress: dict = dict(raw.get("transcend_progress") or {})
        self.transcend_buff: dict = dict(raw.get("transcend_buff") or {})
        self.curves: dict = dict(raw.get("curves") or {})
        self._trace_effects: dict | None = None
        # 派生索引
        self.char_by_id: dict = {}
        self.char_by_name: dict = {}
        for char in self.chars:
            self.char_by_id[char.get("id")] = char
            self.char_by_name[char.get("名称")] = char
        self.mod_by_id = {m.get("id"): m for m in self.mods}
        self.buff_by_name = {b.get("名称"): b for b in self.buffs}
        self.weapon_by_id = {w.get("id"): w for w in self.weapons}
        self.weapon_by_name = {w.get("名称"): w for w in self.weapons}
        self.mod_effect_by_id = {b.get("id"): b for b in self.effects if b.get("id") is not None and b.get("id") in self.mod_by_id}
        self.weapon_effect_by_id = {b.get("id"): b for b in self.effects if b.get("id") is not None and b.get("id") in self.weapon_by_id}
        self.pet_by_id = {p.get("id"): p for p in self.pets}
        self.monster_by_id = {m.get("id"): m for m in self.monsters}
        # 潜质目录：(bid → level → entry)，对齐 petTrait.getTraitCatalog
        self.traits_by_level: dict = {}
        for entry in self.pet_entries:
            self.traits_by_level.setdefault(entry.get("bid"), {})[entry.get("level", entry.get("r", 3) - 2)] = entry

    @classmethod
    def from_dict(cls, raw: dict) -> "GameDataTables":
        """测试/离线入口：直接接受原始表 dict（不接受 None 条目）。"""
        for table in ("chars", "mods", "buffs", "effects", "weapons", "pets", "pet_entries", "monsters"):
            values = raw.get(table) or []
            if any(v is None for v in values):
                raise ValueError(f"原始表 {table} 含 null 条目，请先清理")
        return cls(raw)

    def trait_by_level(self, bid: int, level: int) -> dict | None:
        return self.traits_by_level.get(bid, {}).get(level)

    def trace_effects_table(self) -> dict:
        """wasm modules 的 `traceEffects` 静态表（精确条目 + 手写 BUFF 派生，按角色 id 索引）。"""
        if self._trace_effects is None:
            self._trace_effects = build_trace_effect_table(self)
        return self._trace_effects


def _finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _trace_char_id(value) -> int | None:
    if not _finite_number(value):
        return None
    return int(value)


def _derive_legacy_trace_attrs(buff: dict) -> dict:
    """把 `{角色名}{N}溯` 手写 BUFF 的 attr 物化为 1 级属性表（对齐 TS LeveledBuff(buff, 1)）。"""
    attrs: dict = {}
    scale = buff.get("a")
    scale = scale if _finite_number(scale) and scale != 0 else 1
    curve_b = buff.get("b")
    curve_b = curve_b if _finite_number(curve_b) and curve_b != 0 else 1
    lx_raw = buff.get("lx")
    # 1 级物化：等级先按 lx / mx 钳制，数值 = attr / a × (1 + (等级 - lx) / b)
    level = 1.0
    if _finite_number(lx_raw):
        level = max(float(lx_raw), level)
        lx = float(lx_raw)
    else:
        lx = 1.0
    mx = buff.get("mx")
    level = min(float(mx) if _finite_number(mx) and float(mx) != 0 else 1.0, level)
    factor = 1 + (level - lx) / curve_b
    for prop, value in (buff.get("attr") or {}).items():
        if isinstance(value, str):
            attrs[prop] = value
        elif isinstance(value, list):
            attrs[prop] = [item for item in value if _finite_number(item)]
        elif _finite_number(value) and not prop.startswith("@"):
            # TS 用原始键查物化表；`@` 前缀键在物化表里已剥离，查不到即丢弃
            per_level = value / scale * factor
            if prop in _TRACE_ROUNDED_ATTRS:
                per_level = math.floor(per_level + 0.5)
            if math.isfinite(per_level) and per_level != 0:
                attrs[prop] = per_level
    return attrs


def _trace_target(buff: dict) -> str:
    teammate = (buff.get("条件") or {}).get("队友")
    if teammate == "all":
        return "all-teammates"
    if teammate == "other":
        return "other-teammates"
    return "self"


def build_trace_effect_table(tables: "GameDataTables") -> dict:
    """构造静态溯源表：精确表 `trace.data` 覆盖同根源派生条目，缺失根源按手写 BUFF / 固定模式补齐。

    与 TS `buildTraceEffectTable` 同口径：只出数据，选择 / 层数 / 规则求值由 wasm 侧完成。
    """
    explicit = tables.traces if isinstance(tables.traces, dict) else {}
    table: dict = {}
    seen: set = set()
    for char in tables.chars:
        char_id = _trace_char_id(char.get("id"))
        if char_id is None or char_id in seen:
            continue
        seen.add(char_id)
        traces = char.get("溯源") or []
        if not traces:
            continue
        max_grade = min(TRACE_LEVEL_MAX, len(traces))
        exact = explicit.get(str(char_id)) or explicit.get(char_id) or []
        exact_grades = {effect.get("grade") for effect in exact if isinstance(effect, dict)}
        effects = [dict(effect) for effect in exact if isinstance(effect, dict)]
        for grade in range(1, max_grade + 1):
            if grade in exact_grades:
                continue
            buff = tables.buff_by_name.get(f"{char.get('名称')}{grade}溯")
            if not buff or buff.get("id") != char_id:
                continue
            attrs = _derive_legacy_trace_attrs(buff)
            if not attrs:
                continue
            effect = {
                "charId": char_id,
                "grade": grade,
                "name": buff.get("名称") or "溯源",
                "target": _trace_target(buff),
                "attrs": attrs,
            }
            mx = buff.get("mx")
            if _finite_number(mx) and mx > 1:
                effect["mx"] = round(mx)
            effects.append(effect)
        for root, attrs in _TRACE_SKILL_LEVEL_PATTERNS:
            if root <= max_grade and root not in exact_grades:
                effects.append(
                    {
                        "charId": char_id,
                        "grade": root,
                        "name": f"第{root}根源",
                        "target": "self",
                        "attrs": dict(attrs),
                        "note": _TRACE_SKILL_LEVEL_NOTE,
                    }
                )
        if effects:
            effects.sort(key=lambda effect: effect.get("grade") or 0)
            table[str(char_id)] = effects
    return table
