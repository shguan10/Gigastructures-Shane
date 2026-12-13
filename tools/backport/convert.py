#!/usr/bin/env python3
"""Convert upstream Gigastructures (written for Stellaris 4.6) so it loads on Stellaris 4.0.23.

Usage: python3 -I tools/backport/convert.py <mod root>

Run it on a tree holding upstream's files unchanged (see tools/backport/README.md): it rewrites
script in place and writes its own files, all marked BACKPORT. Each rule says which 4.0.23 fact it
relies on; the names 4.0.23 knows are in tools/backport/ref-4.0.23/ (the game's `script_docs`
output, with Enigmatic Engineering loaded). Rerun after every upstream update, then load the mod and
read error.log: a rule that no longer matches anything is reported, never silently skipped.
"""
import os
import re
import sys

ROOT = sys.argv[1]
SCRIPT_DIRS = ("common", "events")
MARK = "# BACKPORT 4.0.23"

# --- 1. Plain renames: 4.4+ names whose 4.0.23 equivalent is a one-to-one swap. ---------------------
# Upstream's "Planet to carrier" (407232dc0, 2026-06-16) and the commits around it replaced the planet
# flag family and planet_event with carrier_* forms; a 4.0.23 colony is always a planet, so the
# planet forms mean the same. The *_colony iterators came in the same change (9d151c8fe, def0bb58b).
RENAMES = {
    "has_carrier_flag": "has_planet_flag",
    "set_carrier_flag": "set_planet_flag",
    "remove_carrier_flag": "remove_planet_flag",
    "set_timed_carrier_flag": "set_timed_planet_flag",
    "carrier_event": "planet_event",
    "every_owned_colony": "every_owned_planet",
    "any_owned_colony": "any_owned_planet",
    "random_owned_colony": "random_owned_planet",
    "count_owned_colony": "count_owned_planet",
    "ordered_owned_colony": "ordered_owned_planet",
    "every_controlled_colony": "every_controlled_planet",
    "every_system_planet_colony": "every_system_colony",
    "any_system_planet_colony": "any_system_colony",
    "random_system_planet_colony": "random_system_colony",
    "count_system_planet_colony": "count_system_colony",
    "ordered_system_planet_colony": "ordered_system_colony",
}

# --- 2. Literal replacements. -------------------------------------------------------------------
LITERALS = [
    # A colony carried by a ship (nomad arkships) does not exist in 4.0.23.
    (re.compile(r"\bcarrier_is_type\s*=\s*ship\b"), "always = no"),
    (re.compile(r"\bcarrier_is_type\s*=\s*planet\b"), "always = yes"),
    # 4.x safe-navigation scope `owner? = {`: 4.0.23 only knows the plain link. Without the `?` a
    # missing scope is false in a trigger and a no-op in an effect, as with `?`, but logs an error.
    (re.compile(r"(?<![\w.?])((?:[A-Za-z_][\w]*\.)*[A-Za-z_][\w]*)\?(\s*=\s*\{)"), r"\1\2"),
    (re.compile(r"(?<=\.)([A-Za-z_]\w*)\?(?=\.)"), r"\1"),
    # The colony scope link (pop group -> its colony, starbase -> its colony) is the planet in 4.0.23.
    (re.compile(r"(?<![\w.])colony(\s*=\s*\{)"), r"planet\1"),
    (re.compile(r"(?<=\.)colony\b"), "planet"),
]

# --- 3. Scripted triggers 4.6 vanilla has and 4.0.23 does not. ----------------------------------
# Body is the 4.0.23 expression. Sources: the upstream commit that introduced each name replaced an
# older expression (git log -S<name>); 4.0.23's own files for what exists (covenants are the country
# modifier covenant_<patron>, static_modifiers/05_static_modifiers_utopia.txt). `always = no` = the
# feature does not exist in 4.0.23.
STUBS = {
    # ethics
    **{f"is_fanatic_{e}": f"has_ethic = ethic_fanatic_{e}" for e in (
        "militarist", "pacifist", "xenophobe", "xenophile", "authoritarian", "egalitarian",
        "materialist", "spiritualist")},
    # species
    "is_psionic_species": "OR = { has_trait = trait_psionic has_trait = trait_latent_psionic }",
    "is_latent_psionic_species": "has_trait = trait_latent_psionic",
    "has_aquatic_trait": "has_trait = trait_aquatic",
    # traditions / perks
    "has_adopted_psionic_tradition": "has_tradition = tr_psionics_adopt",
    "has_finished_psionic_tradition": "has_tradition = tr_psionics_finish",
    "has_psi_corps_tradition": "has_tradition = tr_psionics_psi_corps",
    "has_defender_of_the_galaxy_ap": "has_ascension_perk = ap_defender_of_the_galaxy",
    "has_any_chosen_one_leader_trait": "has_chosen_one_leader_trait = yes",
    # covenants
    **{f"has_covenant_with_{p}": f"has_modifier = covenant_{p}" for p in (
        "end_of_the_cycle", "the_eater_of_worlds", "the_instrument_of_desire",
        "whisperers_in_the_void", "the_composer_of_strands", "the_cradle_of_souls")},
    # DLCs
    "has_megacorp_dlc": "has_megacorp = yes",
    # systems
    "is_capital_or_nomadic_capital_system": "is_capital_system = yes",
    # features added after 4.0: nomads, infernals, galvanic, grand archive (checked: no such civic,
    # origin or DLC in 4.0.23)
    **{n: "always = no" for n in (
        "is_nomadic", "is_arkship_ship", "is_arkship_starbase", "is_arkship_fleet",
        "is_waystation_ship", "is_waystation_starbase", "has_nomads_dlc", "has_shroud_dlc",
        "has_force_of_will_dlc", "is_infernal", "is_infernal_empire", "is_genocidal_infernal",
        "has_infernals", "is_galvanic_empire", "is_hired_guns_empire", "is_flight_schools_empire",
        "is_tankbound_empire", "is_twisted_experimenters_empire", "is_world_forger_empire",
        "is_star_seeker_empire", "is_secret_societies_empire", "has_grand_archive",
        "has_hyper_relay", "is_system_locked", "has_psionic_aura", "system_has_hostile_aura",
        "has_overclock", "is_megastructure_galactic_halls", "is_precursor_intro_delayed")},
}


def script_files():
    for d in SCRIPT_DIRS:
        for dp, _, fs in os.walk(os.path.join(ROOT, d)):
            for f in fs:
                if f.endswith(".txt"):
                    yield os.path.join(dp, f)


def read(p):
    with open(p, "rb") as fh:
        raw = fh.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    return raw[3 if bom else 0:].decode("utf-8", errors="surrogateescape"), bom


def write(p, text, bom):
    with open(p, "wb") as fh:
        fh.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8", errors="surrogateescape"))


def defined_scripted_names(root):
    """Top-level keys of common/scripted_triggers in a tree (to avoid redefining one)."""
    names = set()
    d = os.path.join(root, "common", "scripted_triggers")
    for f in os.listdir(d) if os.path.isdir(d) else ():
        t, _ = read(os.path.join(d, f))
        names.update(re.findall(r"^([A-Za-z_]\w*)\s*=\s*\{", re.sub(r"#[^\n]*", "", t), re.M))
    return names


def main():
    rename_re = re.compile(r"\b(" + "|".join(map(re.escape, RENAMES)) + r")\b")
    hits = {k: 0 for k in RENAMES}
    lit_hits = [0] * len(LITERALS)
    changed = 0
    for p in script_files():
        text, bom = read(p)
        new = rename_re.sub(lambda m: (hits.__setitem__(m.group(1), hits[m.group(1)] + 1),
                                       RENAMES[m.group(1)])[1], text)
        for i, (rx, rep) in enumerate(LITERALS):
            new, n = rx.subn(rep, new)
            lit_hits[i] += n
        if new != text:
            write(p, new, bom)
            changed += 1

    giga = defined_scripted_names(ROOT)
    clash = sorted(n for n in STUBS if n in giga)
    stubs = {n: b for n, b in STUBS.items() if n not in giga}
    out = os.path.join(ROOT, "common", "scripted_triggers", "zzz_backport_4.0.23_stubs.txt")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"{MARK}: scripted triggers that 4.6 vanilla defines and 4.0.23 does not.\n"
                 "# Generated by tools/backport/convert.py; do not edit.\n\n")
        for n, b in stubs.items():
            fh.write(f"{n} = {{ {b} }}\n")

    print(f"{changed} files rewritten")
    for k, n in hits.items():
        print(f"  rename {k}: {n}")
    for (rx, rep), n in zip(LITERALS, lit_hits):
        print(f"  {rx.pattern[:60]!s:62} -> {rep!r}: {n}")
    print(f"{len(stubs)} stubs written to {os.path.relpath(out, ROOT)}"
          + (f"; Giga already defines {clash}" if clash else ""))
    unused = [k for k, n in hits.items() if n == 0] + \
             [rx.pattern for (rx, _), n in zip(LITERALS, lit_hits) if n == 0]
    if unused:
        print("RULES THAT MATCHED NOTHING (upstream changed?):", *unused, sep="\n  ")


if __name__ == "__main__":
    main()
