"""MkDocs hooks for the manual site (docs/site/mkdocs.yml).

- `%VERSION%` in a page is the release the site publishes (release.py), so a release changes one line.
- A module page whose feature is in the manual (`in_manual: true`, gen_pages.py) stays out of the search:
  it repeats the manual page, and a search listed both.
- `MOVED` is each address the site used to have and the page that replaced it: the old address forwards there.
"""
import json
import pathlib
import sys

from mkdocs.exceptions import PluginError
from mkdocs.plugins import event_priority

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import release  # noqa: E402

MOVED = {
    "remix-octabam.html": "choose-remix.html#octabam",
    "remix-octabam-verbs.html": "choose-remix.html#octabam-verbs",
    "remix-octabam-bus.html": "choose-remix.html#octabam-bus",
    "reference/manual/parts/lfo-reload.html": "reference/manual/fixes.html#lfo-reload",
    "reference/manual/bus/aux-control.html": "reference/manual/bus/tempo-bus.html#sends-page-and-midi",
    "reference/manual/bus/send.html": "reference/manual/bus/tempo-bus.html#send-effect",
    "reference/manual/sequencer/rec-threshold.html": "reference/manual/sampling/rec-threshold.html",
    "reference/manual/sequencer/rec-trig-mute.html": "reference/manual/sampling/rec-trig-mute.html",
    "reference/manual/sequencer/stems.html": "reference/manual/sampling/stems.html",
    "reference/manual/sequencer/varispeed.html": "reference/manual/sampling/varispeed.html",
    "reference/manual/utilities/buffer-saver.html": "reference/manual/sampling/buffer-saver.html",
    "reference/manual/utilities/lazy-chop.html": "reference/manual/sampling/lazy-chop.html",
    "reference/manual/utilities/chop-tempo.html": "reference/manual/sampling/lazy-chop.html#lazy-chop-tempo",
    "reference/manual/utilities/lock-edit.html": "reference/manual/sampling/lock-edit.html",
    "reference/manual/utilities/remix-switch.html": "reference/manual/brain/remixes.html",
    "reference/manual/utilities/src3-key.html": "reference/manual/sampling/src3-key.html",
    "reference/manual/utilities/zoom-keep.html": "reference/manual/sampling/zoom-keep.html",
}
FORWARD = ('<!doctype html><meta charset="utf-8"><title>Moved</title><meta name="robots" content="noindex">'
           '<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={url}">'
           '<p>This page has moved: <a href="{url}">go to the new page</a>.</p>\n')

_repeats: set[str] = set()


def on_pre_build(config):
    _repeats.clear()


def on_page_markdown(markdown, page, config, files):
    if page.meta.get("in_manual"):
        _repeats.add(page.url)
    return markdown.replace("%VERSION%", release.VERSION)


@event_priority(-100)   # after the search plugin has written its index
def on_post_build(config):
    path = pathlib.Path(config["site_dir"]) / "search" / "search_index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    index["docs"] = [d for d in index["docs"] if d["location"].split("#")[0] not in _repeats]
    path.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    forward_moved(pathlib.Path(config["site_dir"]))


def forward_moved(site: pathlib.Path):
    for old, new in MOVED.items():
        page, _, anchor = new.partition("#")
        target = site / page
        if (site / old).exists():
            raise PluginError(f"hooks.MOVED: {old} is still a page")
        if not target.exists() or (anchor and f'id="{anchor}"' not in target.read_text(encoding="utf-8")):
            raise PluginError(f"hooks.MOVED: {old} forwards to {new}, which is not on the site")
        (site / old).parent.mkdir(parents=True, exist_ok=True)
        (site / old).write_text(FORWARD.format(url="../" * old.count("/") + new), encoding="utf-8")
