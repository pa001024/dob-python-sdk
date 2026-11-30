# 线上靶点（`online/`）

真实分享构筑的 parity 靶点，覆盖本地 fixture 碰不到的分支：
`modVariants`（多变体激活）、`dotSettings`（归一化合并）、`effectConfig`
（特效等级）、旧格式数字 `charSkillLevel`、空武器槽（id 0）、`useGlobal` 缺省。

- `online/<buildId>.json`：BD 原文（`charId` + `settings`）+ provenance（meta）
- `../online_data.json`：当前数据全量原始表（与 core fixtures `modules.json` 同源，含 `traces`）
- `../online_expected.json`：真机 target + attrs + panels（期望值）

## 复现链（需联网 + bun）

```bash
# 1. 拉取（特性 scoring，最多 8 个，每特性至少 2 靶点）
PYTHONPATH=sdk/python/src python .tmp/pull-online-targets.py
# 2. 原始表：直接取 crates/dob-calc-core/tests/fixtures/modules.json（键名重排为夹具口径 + traces）
#    core 的 tools/extract-calc-fixtures.ts 已按 TS 当前数据生成并维护该表
# 3. 真机期望：先 calculateWeaponAttributes() 触发表、再 calculate()、最后快照 attrs（与 core evaluate 同序）
bun .tmp/dump-online-expected.ts
# 4. 验证
PYTHONPATH=sdk/python/src python -m unittest discover -s sdk/python/tests -p "test_online_targets.py"
```

说明：

- `DOT伤害` 经 Engine.calculate_dot_damage 直算（对齐 TS calculateDotDamage 全链路）；
  Svmqw3LGoY（含 DOT 链）与 PXQvFiw-m2 全量变量直断言，不再分流跳过。
- `Svmqw3LGoY`（琳恩裂伤特性，`技能=裂伤` + `code`）专测条件 BUFF 三条路径：
  不进全局汇总/全局 code、不进乘法聚合、经差分进字段级合并——由 `[引爆]单次` 精确命中证明。
- DOT 频率分解口径见 TS calculateDotFrequencies（技能→近战→远程依次填充共享上限，其余属性按异常数量）。
- `charSkillLevel` 归一化含一个易错点：`normalizeCharSettings` 的
  `charSkillLevel` 行读**原始** settings（绕过类型门合并），SDK 同口径。
- 空武器（id 0）为零属性占位，`teamWeaponCategories` 计 `长柄`。
