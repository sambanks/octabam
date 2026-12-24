"""MkDocs hooks for the manual site (docs/site/mkdocs.yml).

- `%VERSION%` in a page is the release the site publishes (release.py), so a release changes one line.
- A module page whose feature is in the manual (`in_manual: true`, gen_pages.py) stays out of the search:
  it repeats the manual page, and a search listed both.
"""
import json
import pathlib
import sys

from mkdocs.plugins import event_priority

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import release  # noqa: E402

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
