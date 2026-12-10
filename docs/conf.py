"""Sphinx configuration of the deflutter documentation.

    uv run --only-group docs sphinx-build -W -b html docs docs/_build/html

The reference of the settings, tools and actions is generated here from deflutter/guide.py, the table
the window itself is built from, and from the defaults in deflutter/ui.py (read, not imported: the
build needs neither Qt nor the Rust extension). The pictures are made by docs/media.py and committed.
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deflutter import __version__, guide  # noqa: E402

project = "deflutter"
author = "Matteo Spanio"
copyright = "2026, Matteo Spanio"
release = version = __version__

extensions = ["sphinx.ext.mathjax", "sphinx.ext.githubpages"]
exclude_patterns = ["_build", "mock"]
numfig = True
html_theme = "sphinx_rtd_theme"
html_theme_options = dict(navigation_depth=3, collapse_navigation=False, style_external_links=True)
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_title = f"deflutter {release}"
html_show_sphinx = False
html_context = dict(display_github=True, github_user="matteospanio", github_repo="deflutter", github_version="main",
                    conf_py_path="/docs/")

# ---- the reference generated from the tables of the app ---------------------------------------------
tree = ast.parse((ROOT / "deflutter" / "ui.py").read_text())
DEFAULTS = next({kw.arg: ast.literal_eval(kw.value) for kw in node.value.keywords} for node in tree.body
                if isinstance(node, ast.Assign) and node.targets[0].id == "DEFAULTS")
AUTO = dict(n_fft="chosen from the sample rate: about 85 ms of audio (4096 at 44.1 and 48 kHz, 8192 at 96 kHz, "
                  "16384 at 192 kHz)", hop="one eighth of the slice")
GROUPS = guide.GROUPS + [("What to correct", ["timing"]), ("Export", ["bit_depth"]),
                         ("Toolbar", ["grid", "grid_t", "grid_f", "grid_c", "grid_snap", "snap", "quantize", "dev_pane"])]
missing = set(guide.SETTINGS) ^ {key for _, keys in GROUPS for key in keys}
assert not missing, f"settings without a place in the manual (or the other way round): {missing}"


def values(key):
    """(what the setting can be, what it is when untouched), in words."""
    _, spec, _ = guide.SETTINGS[key]
    default = DEFAULTS[key]
    if isinstance(spec, bool):
        return "on or off", "on" if default else "off"
    if isinstance(spec, list):
        return ", ".join(map(str, spec)), AUTO.get(key, str(default))
    lo, hi, _, decimals, unit, *special = spec
    unit = unit.strip()
    text = f"{lo:g} to {hi:g} {unit}" + (f"; {lo:g} means *{special[0]}*" if special else "")
    return text, special[0] if special and default == lo else f"{default:.{decimals}f} {unit}"


def setting(key):
    label, _, text = guide.SETTINGS[key]
    can, default = values(key)
    return (f".. _set-{key}:\n\n{label}\n{'~' * len(label)}\n\n:Values: {can}\n"
            f":When untouched: {default}\n\n{text}\n\n")


def listed(table):
    return "".join(f"{name}{f' (:kbd:`{key}`)' if len(key) == 1 else ''}\n    {text}.\n\n" for key, (name, text) in table.items())


gen = Path(__file__).parent / "_gen"
gen.mkdir(exist_ok=True)
for title, keys in GROUPS:
    (gen / f"{title.lower().replace(' ', '-')}.inc").write_text("".join(map(setting, keys)))
(gen / "tools.inc").write_text(listed(guide.TOOLS))
(gen / "actions.inc").write_text(listed(guide.ACTIONS))
exclude_patterns.append("_gen")
