"""How the page that reports a trial looks, and the two marks that the owner gives each
work: one for its match and details, and one for the language. A script keeps them in the
browser and counts them."""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Mark:
    """Something about a work that is right or wrong."""

    about: str
    name: str
    right: str
    wrong: str


MARKS = (
    Mark("match", "Match and details", "Right", "Wrong"),
    Mark("language", "Language", "Good", "Not good"),
)


def marks_of(way: int, number: int) -> str:
    """Return the marks for the owner to give one work of a way of working."""
    return "".join(
        f'<fieldset class="mark"><legend>{mark.name}</legend>'
        + "".join(
            f'<label><input type="radio" name="way{way}-work{number}-{mark.about}"'
            f' value="{value}" data-way="{way}" data-about="{mark.about}">'
            f"{label}</label>"
            for value, label in (("right", mark.right), ("wrong", mark.wrong))
        )
        + "</fieldset>"
        for mark in MARKS
    )


COUNT_HEADINGS = "".join(
    f"<th>{mark.name}: {mark.right.lower()}</th><th>{mark.wrong}</th>"
    f"<th>{mark.right} of marked</th>"
    for mark in MARKS
)
COUNTS = "".join(
    f'<td data-count="{mark.about}-right">0</td>'
    f'<td data-count="{mark.about}-wrong">0</td>'
    f'<td data-count="{mark.about}-share">–</td>'
    for mark in MARKS
)
"""What stands under those until the script has counted."""

STYLE = """
body{font:16px/1.45 system-ui,sans-serif;margin:0 auto;max-width:1200px;padding:24px;
color:#161c1a;background:#f4f2ee}
h1{margin:0 0 4px}h2{margin:40px 0 12px}table{border-collapse:collapse;width:100%}
th,td{text-align:left;vertical-align:top;padding:6px 10px;border-top:1px solid #d6d1c8}
.work{background:#fff;padding:16px;margin:0 0 16px;border:1px solid #d6d1c8}
.work h3{margin:0 0 8px;font-size:17px;overflow-wrap:anywhere}
.pictures{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:0 0 12px}
.pictures figure{margin:0}.pictures img{max-width:100%;max-height:320px}
.pictures figcaption{font-size:14px;color:#525c58}
.changed td.new{font-weight:600}.result{font-weight:700}
.mark{display:flex;gap:16px;margin:12px 0 0;padding:0;border:0}
.mark legend{float:left;font-weight:600;min-width:150px}.mark label{display:flex;gap:6px;
align-items:center;min-height:44px}.mark legend{line-height:44px}
.wide{overflow-x:auto}small{color:#525c58}
@media (max-width:700px){.pictures{grid-template-columns:1fr}}
"""

SCRIPT = (
    f"""
const abouts = {json.dumps([mark.about for mark in MARKS])};"""
    + """
const key = 'artwall-trial:' + document.title;
const marks = JSON.parse(localStorage.getItem(key) || '{}');
function count() {
  for (const summary of document.querySelectorAll('[data-way-summary]')) {
    const way = summary.dataset.waySummary;
    for (const about of abouts) {
      const marked = [...document.querySelectorAll('input[data-way="' + way +
        '"][data-about="' + about + '"]:checked')];
      const right = marked.filter((one) => one.value === 'right').length;
      const tell = (what, words) => {
        summary.querySelector('[data-count="' + about + '-' + what + '"]')
          .textContent = words;
      };
      tell('right', right);
      tell('wrong', marked.length - right);
      tell('share',
        marked.length ? Math.round(right / marked.length * 100) + '%' : '–');
    }
  }
}
for (const input of document.querySelectorAll('.mark input')) {
  input.checked = marks[input.name] === input.value;
  input.addEventListener('change', () => {
    marks[input.name] = input.value;
    localStorage.setItem(key, JSON.stringify(marks));
    count();
  });
}
count();
"""
)
