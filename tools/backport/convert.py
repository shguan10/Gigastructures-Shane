#!/usr/bin/env python3
"""Convert upstream Gigastructures (written for Stellaris 4.6) so it loads on Stellaris 4.0.23.

Usage: python3 -I tools/backport/convert.py <mod root> [<Stellaris 4.0.23 install>]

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
GAME = sys.argv[2] if len(sys.argv) > 2 else os.path.expanduser(
    "~/.local/share/Steam/steamapps/common/Stellaris")
SCRIPT_DIRS = ("common", "events")
MARK = "# BACKPORT 4.0.23"
STUBS_FILE = "zzz_backport_4.0.23_stubs.txt"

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
    "every_controlled_colony": "every_controlled_planet",
    "every_system_planet_colony": "every_system_colony",
    "any_system_planet_colony": "any_system_colony",
    "count_system_planet_colony": "count_system_colony",
}

# --- 2. Literal replacements. -------------------------------------------------------------------
LITERALS = [
    # A colony carried by a ship (nomad arkships) does not exist in 4.0.23.
    (re.compile(r"\bcarrier_is_type\s*=\s*ship\b"), "always = no"),
    # Content keys 4.0.23 does not define: the `exiled` country type, the volcanic planet class.
    (re.compile(r"\bis_country_type\s*=\s*exiled\b"), "always = no"),
    (re.compile(r"\bis_planet_class\s*=\s*pc_volcanic\b"), "always = no"),
    # 4.x safe-navigation scope `owner? = {`: 4.0.23 only knows the plain link. Without the `?` a
    # missing scope is false in a trigger and a no-op in an effect, as with `?`, but logs an error.
    (re.compile(r"(?<![\w.?])((?:[A-Za-z_][\w]*\.)*[A-Za-z_][\w]*)\?(\s*=\s*\{)"), r"\1\2"),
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
    **{f"has_covenant_with_{p}": f"has_modifier = covenant_{m}" for p, m in (
        ("end_of_the_cycle", "end_of_the_cycle"), ("the_eater_of_worlds", "eater_of_worlds"),
        ("the_instrument_of_desire", "instrument_of_desire"),
        ("whisperers_in_the_void", "whisperers_in_the_void"),
        ("the_composer_of_strands", "composer_of_strands"))},
    "has_covenant_with_the_cradle_of_souls": "always = no",  # no such patron in 4.0.23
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


# --- 4. Whole-file copies of vanilla files. -------------------------------------------------------
# Upstream's copy is 4.6 vanilla plus Giga's edits; a 4.6 layout crashes 4.0.23 (planet_view.gui
# took the game down building CPlanetView). Each is rebuilt from the 4.0.23 install plus only Giga's
# own edits, found by diffing upstream's copy against 4.0.23 and its history (Giga marks most of them
# "GIGA EDIT"). Every edit asserts the vanilla text it changes.

def edit(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        sys.exit(f"vanilla text changed: expected {count}x, found {n}x:\n{old}")
    return text.replace(old, new)


def rebuild_planet_view(vanilla, upstream):
    # Giga's scrolling districts panel (first added 2025-09-17, d3182931b, on 4.0 vanilla). Its other
    # edit, management_planet_class_icon's position, is for 4.6's big icons; 4.0.23 has another icon.
    t = vanilla
    t = edit(t, '\t\t\t\t\tname = "districts_grid_window"\n\t\t\t\t\tsize = { width = 830 height = 173 }\n'
                '\t\t\t\t\tposition = { x = 4 y = 267 }\n',
             '\t\t\t\t\tname = "districts_grid_window"\n'
             '\t\t\t\t\tsize = { width = 850 height = 173 } # GIGA EDIT width 830\n'
             '\t\t\t\t\tposition = { x = 4 y = 267 }\n'
             '\t\t\t\t\t# GIGA EDIT additions\n'
             '\t\t\t\t\tverticalScrollbar = right_vertical_slider\n'
             '\t\t\t\t\tsmooth_scrolling = yes\n'
             '\t\t\t\t\tbackground = {\n'
             '\t\t\t\t\t\tname = "districts_window_background"\n'
             '\t\t\t\t\t\tspriteType = "GFX_dark_area_cut"\n'
             '\t\t\t\t\t}\n'
             '\t\t\t\t\t# GIGA EDIT end\n')
    t = edit(t, '\t\t\t\t\t\tname = "districts_grid_box"\n\t\t\t\t\t\tposition = { x = 0 y = 0 }\n'
                '\t\t\t\t\t\tsize = { width = 830 height = 175 }\n\t\t\t\t\t\tformat = "UPPER_LEFT"\n'
                '\t\t\t\t\t\tslotsize = { width = 281 height = 155 }\n\t\t\t\t\t\tadd_horizontal = yes\n'
                '\t\t\t\t\t\tmax_slots_horizontal = 3\n\t\t\t\t\t\tmax_slots_vertical = 1\n',
             '\t\t\t\t\t\tname = "districts_grid_box"\n\t\t\t\t\t\tposition = { x = 0 y = 0 }\n'
             '\t\t\t\t\t\tsize = { width = 830 height = 1750 } # GIGA EDIT height 175\n'
             '\t\t\t\t\t\tformat = "UPPER_LEFT"\n'
             '\t\t\t\t\t\tslotsize = { width = 281 height = 175 } # GIGA EDIT height 155\n'
             '\t\t\t\t\t\tadd_horizontal = yes\n\t\t\t\t\t\tmax_slots_horizontal = 3\n'
             '\t\t\t\t\t\t#max_slots_vertical = 1 # GIGA EDIT commented\n')
    if "districts_window_background" not in upstream:
        sys.exit("upstream planet_view.gui no longer has Giga's districts scroll edit: recheck it")
    return t


def rebuild_pre_ftl_operations(vanilla, upstream):
    # Giga gates every pre-FTL operation behind a country flag so its own versions can replace them
    # (712a21f86), and drops the Utopia/First Contact requirement of the last one (4ef84a563). The
    # waystation checks in upstream's copy are 4.6 vanilla.
    head = upstream[:upstream.index("###### FILE CONTENT")] + "###### FILE CONTENT\n\n"
    t = edit(vanilla, "\t\ttarget = {\n\t\t\tis_primitive = yes\n",
             "\t\ttarget = {\n\t\t\tis_primitive = yes\n\t\t\tNOT = { has_country_flag = @espionage_flag }\n",
             count=upstream.count("NOT = { has_country_flag = @espionage_flag }"))
    t = edit(t, "\t\tOR = {\n\t\t\thas_utopia = yes\n\t\t\thas_first_contact_dlc = yes\n\t\t}\n", "")
    return head + t


def rebuild_social_classes(vanilla, upstream):
    # Giga appends its robot-pop modifiers under "# GIGAS ADDITIONS"; everything above that in
    # upstream's copy is 4.6 vanilla (pop_slave_happiness, pop_psionic_happiness: not 4.0.23 modifiers).
    i = upstream.index("# GIGAS ADDITIONS")
    return vanilla.rstrip("\n") + "\n\n" + upstream[i:]


def rebuild_resource_group(vanilla, upstream):
    # Giga adds its strategic resources to the list. Keep upstream's file, minus resources 4.0.23
    # does not define (4.6's entropy_crystals).
    known = strategic_resources(os.path.join(GAME, "common", "strategic_resources")) | \
        strategic_resources(os.path.join(ROOT, "common", "strategic_resources"))
    out = []
    for line in upstream.splitlines(keepends=True):
        w = line.strip()
        if re.fullmatch(r"[a-z_]+", w) and w not in known:
            continue
        out.append(line)
    return "".join(out)


def strategic_resources(d):
    names = set()
    for f in os.listdir(d) if os.path.isdir(d) else ():
        t, _ = read(os.path.join(d, f))
        names.update(re.findall(r"^([a-z_]\w*)\s*=\s*\{", re.sub(r"#[^\n]*", "", t), re.M))
    return names


def block_end(text, start):
    """Index just past the block whose `{` is the first one at or after `start`."""
    i, depth = text.index("{", start), 0
    while True:
        c = text[i]
        if c == "#":
            i = text.index("\n", i)
            continue
        depth += (c == "{") - (c == "}")
        i += 1
        if depth == 0:
            return i


def named_block(text, kind, name):
    """(start, end) of the `kind = { name = "<name>" ...}` block; start is the line's start."""
    m = re.search(rf'^[ \t]*{kind}\s*=\s*\{{\s*name\s*=\s*"{re.escape(name)}"', text, re.M)
    if not m:
        sys.exit(f'no {kind} named "{name}"')
    return m.start(), block_end(text, m.start())


def rebuild_bottom_bar(vanilla, upstream):
    # Giga's own copy of vanilla's maingui_bottombar (interface/main_bottom.gui), with its speed dial,
    # EHOF and system buttons. 4.6 moved the map-mode toggles into a new map_filters_window container;
    # 4.0.23's CMainGuiBottomBarToolBar::SetWindow looks them up directly under the toolbar and
    # UpdateIsMultiplayer dereferences the missing one (SIGSEGV after a few in-game days). Put 4.0.23
    # vanilla's toggles back in place of the container; that also drops 4.6's ideologies map mode.
    s, e = named_block(upstream, "containerWindowType", "map_filters_window")
    first = re.search(r'^[ \t]*\w+\s*=\s*\{\s*name\s*=\s*"toggle_mapmode_sectors"', vanilla, re.M).start()
    _, last = named_block(vanilla, r"\w+", "mapmode_divider")
    return upstream[:s] + vanilla[first:last] + upstream[e:]


# Giga GUI files whose upstream version needs 4.6 engine code, taken whole from the last 4.0-era
# upstream commit instead (6e49a007, 2025-08-18, which ran on 4.0).
# - z_overwrite_megastructure_view.gui: upstream's 2026 rework drops elements 4.0.23 dereferences
#   unchecked, e.g. CMegaStructureView::SMainTab::Show -> GetInstantTextBoxRecursive("effects_header").
ERA_4_0 = "6e49a007"
FROM_4_0_ERA = ["interface/z_overwrite_megastructure_view.gui"]


def restore_4_0_era_files():
    import subprocess
    for rel in FROM_4_0_ERA:
        old = subprocess.run(["git", "-C", ROOT, "show", f"{ERA_4_0}:{rel}"], check=True,
                             capture_output=True).stdout
        with open(os.path.join(ROOT, rel), "wb") as fh:
            fh.write(old)
        print(f"  {rel} taken from {ERA_4_0}")


# --- 5. Compat with Enigmatic Engineering. ---------------------------------------------------------
# Enigmatic makes the eight one-per-empire wonder techs repeatable, each level raising its own cap.
# With Giga loaded, Giga's wonder megastructures (zz_e_*.txt) replace Enigmatic's whatever the mod
# order, and Giga caps them itself (menu setting, whose "repeatable" option is Giga's own repeatable
# tech). Shane (2026-12-12): use Giga's version, so the wonder techs go back to vanilla's one-time
# definitions. A second definition of a technology does not replace the first: 4.0.23's
# CTechnologyDatabase::Init (0x1973280) logs "Duplicate technology", calls CTechnology::Clear and
# parses the new block into the same object, and the earlier block's `levels` and `modifier` survive
# a block that does not set them (tried in-game both ways: Enigmatic's repeatable version stayed in
# effect). So the port ships vanilla's whole file at Enigmatic's path: a later mod's file replaces an
# earlier mod's file of the same path, and Enigmatic edits nothing else in it. Giga must load after
# Enigmatic Engineering. Without Enigmatic it is plain vanilla.
WONDER_TECHS = ["tech_science_nexus", "tech_sentry_array", "tech_strategic_coordination",
                "tech_interstellar_assembly", "tech_mega_art", "tech_dyson_sphere",
                "tech_matter_decompressor", "tech_mega_shipyard"]
WONDER_TECHS_FILE = "common/technology/00_megastructures.txt"


def write_wonder_techs():
    vanilla, _ = read(os.path.join(GAME, WONDER_TECHS_FILE))
    for tech in WONDER_TECHS:
        m = re.search(rf"^{tech}\s*=\s*\{{", vanilla, re.M)
        if not m:
            sys.exit(f"{tech} not in vanilla {WONDER_TECHS_FILE}")
        if re.search(r"^\s*levels\s*=", vanilla[m.start():block_end(vanilla, m.start())], re.M):
            sys.exit(f"vanilla {tech} is repeatable now: recheck the Enigmatic compat")
    if os.path.exists(os.path.join(ROOT, WONDER_TECHS_FILE)):
        sys.exit(f"upstream now ships {WONDER_TECHS_FILE}: merge it with the Enigmatic compat")
    with open(os.path.join(ROOT, WONDER_TECHS_FILE), "w", encoding="utf-8") as fh:
        fh.write(f"{MARK}: vanilla 4.0.23's file, over Enigmatic Engineering's copy whose wonder techs\n"
                 "# are repeatable; Giga's menu caps the wonders instead. Generated by\n"
                 "# tools/backport/convert.py. Giga must load after Enigmatic Engineering.\n" + vanilla)
    print(f"  vanilla {WONDER_TECHS_FILE} written (Enigmatic compat)")


VANILLA_COPIES = {
    "interface/zzz_giga_gui_ehof_bottom.gui": ("interface/main_bottom.gui", rebuild_bottom_bar),
    "interface/planet_view.gui": rebuild_planet_view,
    "common/espionage_operation_types/pre_ftl_operations.txt": rebuild_pre_ftl_operations,
    "common/inline_scripts/pop_categories/social_classes_triggered_modifiers.txt": rebuild_social_classes,
    "interface/resource_groups/sectors_other_resource_groups.txt": rebuild_resource_group,
    "interface/resource_groups/topbar_other_resource_groups.txt": rebuild_resource_group,
}


def rebuild_vanilla_copies():
    for rel, build in VANILLA_COPIES.items():
        source, build = build if isinstance(build, tuple) else (rel, build)
        vanilla, _ = read(os.path.join(GAME, source))
        upstream, bom = read(os.path.join(ROOT, rel))
        write(os.path.join(ROOT, rel), build(vanilla, upstream), bom)
        print(f"  rebuilt {rel} from 4.0.23 vanilla")
    # A new upstream vanilla copy needs its own rebuild rule.
    for d in ("common", "events", "interface"):
        for dp, _, fs in os.walk(os.path.join(ROOT, d)):
            for f in fs:
                rel = os.path.relpath(os.path.join(dp, f), ROOT)
                if os.path.isfile(os.path.join(GAME, rel)) and rel not in VANILLA_COPIES:
                    sys.exit(f"{rel} replaces a vanilla file and has no rebuild rule")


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
        if f == STUBS_FILE:  # our own output from an earlier run
            continue
        t, _ = read(os.path.join(d, f))
        names.update(re.findall(r"^([A-Za-z_]\w*)\s*=\s*\{", re.sub(r"#[^\n]*", "", t), re.M))
    return names


def main():
    with open(os.path.join(GAME, "launcher-settings.json")) as fh:
        version = re.search(r'"rawVersion":\s*"([^"]+)"', fh.read()).group(1)
    if version != "v4.0.23":
        sys.exit(f"{GAME} is Stellaris {version}, not v4.0.23")
    rebuild_vanilla_copies()
    restore_4_0_era_files()
    write_wonder_techs()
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
    out = os.path.join(ROOT, "common", "scripted_triggers", STUBS_FILE)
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
