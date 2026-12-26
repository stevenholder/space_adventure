#!/usr/bin/env python3
"""server/data/recipes.json from items.json and the rule table craft.json.

    python3 tools/gen_recipes.py           # rewrite recipes.json (+ docs/RECIPE-TREE.md)
    python3 tools/gen_recipes.py --check   # exit 1 (with a diff) if either is stale

Phase 22 (GDD "The refinery -- make everything, from nothing") made every
item past the raws the output of exactly one generated recipe; Phase 33
(GDD "The production chain") makes it a four-tier tree:

    raw -> refined -> part -> component -> final

Every item def that takes part carries `tier` (raw|refined|part|component);
anything else a recipe makes is a final. The tier rules this script refuses
to break:
  refined   <- raws (or another refined: steel eats an ingot, wiring copper)
  part      <- refined only
  component <- parts only
  final     <- components only (plus a unique item as an `extra`: the mk2
               drill eats the drill), except consumables, ammo and the ids in
               `basic` (the crude drill, made in the hands from scrap)

Rules, in order, for an item that is not in `skip`:
  material   -> its row in `materials` (explicit station/skill/level/seconds)
  else       -> a shape by kind: weapon/primary (pistol or rifle by class),
                weapon/melee (1h or 2h by `melee.hands`), armor by slot
                (head; hands/feet small; chest/legs big; back; under), tool,
                gadget, mod, consumable (throw.*, medkit, potion.*), ammo,
                accessory; `items[id].shape` overrides.
  scaled     -> every shape input count x count_scale[rarity], the seconds
                x scale[rarity]; a bench shape at a rarity named in
                machine_station is made at that machine instead (the rare
                and epic tier needs the assembler); an epic adds
                `epic_core` mat.core; `items[id].extra` inputs are added
                unscaled.
  level      -> gates[rarity], or `items[id].level` (materials carry their own)
  xp         -> ceil(value x output qty / xp_divisor), or `items[id].xp`
  id         -> `items[id].id` or "recipe.<item id>"
  tier       -> the output's tier, or "final"
Stdlib only; deterministic; item order is items.json's.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "server", "data")
TREE_DOC = os.path.join(ROOT, "docs", "RECIPE-TREE.md")
TIERS = ["raw", "refined", "part", "component"]
ALLOWED = {"refined": {"raw", "refined"}, "part": {"refined"}, "component": {"part"}, "final": {"component"}}


def shape_for(item, rules):
    kind, slot, iid = item["kind"], item.get("slot"), item["id"]
    forced = rules["items"].get(iid, {}).get("shape")
    if forced:
        return forced
    if kind == "weapon" and slot == "primary":
        return "weapon.pistol" if (item.get("weapon") or {}).get("class") == "pistol" else "weapon.rifle"
    if kind == "weapon" and slot == "melee":
        return "melee.2h" if (item.get("melee") or {}).get("hands") == 2 else "melee.1h"
    if kind == "armor":
        return {"head": "armor.head", "hands": "armor.small", "feet": "armor.small",
                "chest": "armor.big", "legs": "armor.big", "back": "armor.back", "under": "armor.under"}[slot]
    if kind in ("tool", "gadget", "mod", "ammo", "accessory"):
        return kind
    if kind == "consumable":
        if iid.startswith("throw."):
            return "throwable"
        if iid.endswith(".medkit") or iid.endswith(".stim"):
            return "medkit"
        if ".potion." in iid:
            return "potion"
    raise SystemExit(f"gen_recipes: no rule for {iid} (kind {kind}, slot {slot}); add a shape or skip it")


def generate():
    items = json.load(open(os.path.join(DATA, "items.json"), encoding="utf-8"))["items"]
    rules = json.load(open(os.path.join(DATA, "craft.json"), encoding="utf-8"))
    # A dock's recipe makes a vehicle, a row of vehicles.json and no item
    # (docs/VEHICLES.md "Getting one").
    vehicles = json.load(open(os.path.join(DATA, "vehicles.json"), encoding="utf-8"))["vehicles"]
    crewed = {v["id"] for v in vehicles if v.get("crew")}
    vehicles = [v for v in vehicles if not crewed & {v["id"], v.get("like")}]  # nobody builds a shuttle
    vehicle_ids = {v["id"] for v in vehicles}
    items = items + [{"id": v["id"], "name": v["name"], "kind": "vehicle"} for v in vehicles]
    by_id = {i["id"]: i for i in items}
    for mid in [m["output"] for m in rules["materials"]] + list(rules["items"]) + rules["skip"] + rules.get("basic", []):
        if mid not in by_id:
            raise SystemExit(f"gen_recipes: craft.json names {mid}, not in items.json or vehicles.json")
    for i in items:
        if i.get("tier") and i["tier"] not in TIERS:
            raise SystemExit(f"gen_recipes: {i['id']} has tier {i['tier']!r}, want one of {TIERS}")
        if i.get("tier") == "raw" and i["id"] not in rules["skip"]:
            raise SystemExit(f"gen_recipes: raw {i['id']} must be in skip (raws are gathered, never made)")
    mats = {m["output"]: m for m in rules["materials"]}
    basic = set(rules.get("basic", []))
    out = []
    # Phase 29: a skin is the base item with another look; its recipe is the
    # base's shape at the skin's rarity and value, output {item, skin}, under
    # the old skinned item's id (recipe.weapon.pulse.dune).
    expanded = []
    for item in items:
        expanded.append((item, None))
        for sk in item.get("skins", []):
            expanded.append((dict(item, id=item["id"] + "." + sk["id"], name=sk["name"],
                                  rarity=sk.get("rarity", item.get("rarity")), value=sk.get("value", item.get("value"))), item["id"]))
    for item, base in expanded:
        iid = item["id"]
        if iid in rules["skip"]:
            continue
        exc = rules["items"].get(iid, {})
        rid = exc.get("id", "recipe." + iid)
        if iid in mats:
            m = mats[iid]
            inputs, qty, station, skill, level, seconds = dict(m["inputs"]), m.get("qty", 1), m["station"], m["skill"], m["level"], m["seconds"]
        else:
            shape = rules["shapes"][shape_for(item, rules)]
            rarity = item["rarity"]
            k = rules["count_scale"][rarity]
            inputs = {i: n * k for i, n in shape["inputs"].items()}
            if rarity == "epic":
                inputs["mat.core"] = inputs.get("mat.core", 0) + rules["epic_core"]
            qty, station, skill = shape.get("qty", 1), shape["station"], shape["skill"]
            if station == "bench" and rarity in rules.get("machine_station", {}):
                station = rules["machine_station"][rarity]
            level, seconds = exc.get("level", rules["gates"][rarity]), shape["seconds"] * rules["scale"][rarity]
        for i, n in exc.get("extra", {}).items():
            inputs[i] = inputs.get(i, 0) + n
        tier = by_id[base or iid].get("tier", "final")
        if tier == "raw":
            raise SystemExit(f"gen_recipes: {rid} makes the raw {iid}")
        for i in inputs:
            if i not in by_id or i in vehicle_ids:
                raise SystemExit(f"gen_recipes: {rid} wants {i}, not in items.json")
            it = by_id[i]
            free = tier == "final" and (iid in basic or item["kind"] in ("consumable", "ammo") or it.get("unique"))
            if not free and it.get("tier", "final") not in ALLOWED[tier]:
                raise SystemExit(f"gen_recipes: {rid} ({tier}) wants {i} ({it.get('tier', 'final')}); a {tier} takes {sorted(ALLOWED[tier])}")
        xp = exc.get("xp")
        if xp is None:
            if "value" not in item:
                raise SystemExit(f"gen_recipes: {iid} has no value and no xp exception")
            xp = math.ceil(item["value"] * qty / rules["xp_divisor"])
        out.append({
            "id": rid, "name": item["name"], "level": level, "skill": skill, "station": station,
            "seconds": seconds, "tier": tier,
            "inputs": [{"item": i, "qty": n} for i, n in inputs.items()],
            "output": {"vehicle": iid, "qty": 1} if iid in vehicle_ids else {"item": iid, "qty": qty} if base is None else {"item": base, "qty": qty, "skin": iid[len(base) + 1:]},
            "xp": xp,
            **({"specialist": exc["specialist"], "rank": exc["rank"]} if "specialist" in exc else {}),
        })
    return {
        "$comment": "GENERATED by tools/gen_recipes.py from items.json + craft.json (Phase 22, four tiers since Phase 33). Do not edit: change craft.json and regenerate; defs/recipes_test.go checks.",
        "version": 3,
        "recipes": out,
    }, by_id


def made(r):
    """The id of what a recipe makes: an item or a vehicle."""
    return r["output"].get("item") or r["output"]["vehicle"]


def raws_for(item, qty, by_out, acc):
    """Accumulate the raws qty of item costs (fractional: a 2-output recipe halves)."""
    r = by_out.get(item)
    if r is None:
        acc[item] = acc.get(item, 0) + qty
        return
    per = qty / r["output"]["qty"]
    for i in r["inputs"]:
        raws_for(i["item"], i["qty"] * per, by_out, acc)


def tree_doc(doc, by_id):
    """docs/RECIPE-TREE.md: every recipe by tier, and each final's raw bill."""
    by_out = {}
    for r in doc["recipes"]:
        if "skin" not in r["output"]:
            by_out[made(r)] = r
    lines = ["# The recipe tree (GENERATED)", "",
             "Written by `tools/gen_recipes.py` from `server/data/items.json` + `server/data/craft.json`; "
             "`--check` fails when it is stale. Do not edit. Rules: docs/GDD.md \"The production chain\".", ""]
    names = lambda ins: ", ".join(f"{by_id[i['item']]['name']} ×{i['qty']}" for i in ins)
    for tier in ["refined", "part", "component", "final"]:
        rows = [r for r in doc["recipes"] if r["tier"] == tier]
        lines += [f"## {tier.capitalize()} ({len(rows)})", "",
                  "| Output | Qty | Station | Skill | Lvl | s | Inputs |", "|---|---|---|---|---|---|---|"]
        for r in rows:
            nm = r["name"]
            if "specialist" in r:
                nm += f" (requires {r['specialist']} {r['rank']})"
            lines.append(f"| {nm} (`{made(r)}`{'.' + r['output']['skin'] if 'skin' in r['output'] else ''}) | {r['output']['qty']} | "
                         f"{r['station']} | {r['skill']} | {r['level']} | {r['seconds']:g} | {names(r['inputs'])} |")
        lines.append("")
    lines += ["## Raw bill per final (one unit, fractional where a recipe makes several)", "",
              "| Final | Raws |", "|---|---|"]
    for r in doc["recipes"]:
        if r["tier"] != "final" or "skin" in r["output"]:
            continue
        acc = {}
        raws_for(made(r), r["output"]["qty"], by_out, acc)
        acc.pop(made(r), None)
        bill = ", ".join(f"{by_id[k]['name']} {v:g}" for k, v in sorted(acc.items(), key=lambda kv: -kv[1]))
        lines.append(f"| {r['name']} | {bill} |")
    return "\n".join(lines) + "\n"


def main():
    path = os.path.join(DATA, "recipes.json")
    doc, by_id = generate()
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    tree = tree_doc(doc, by_id)
    if "--check" in sys.argv:
        bad = False
        for p, want in ((path, text), (TREE_DOC, tree)):
            have = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
            if have != want:
                import difflib
                sys.stdout.writelines(difflib.unified_diff(have.splitlines(True), want.splitlines(True), os.path.basename(p), "generated"))
                bad = True
        if bad:
            sys.exit(1)
        print(f"recipes.json up to date ({len(doc['recipes'])} recipes)")
        return
    open(path, "w", encoding="utf-8").write(text)
    open(TREE_DOC, "w", encoding="utf-8").write(tree)
    print(f"wrote {path}: {len(doc['recipes'])} recipes; {TREE_DOC}")


if __name__ == "__main__":
    main()
