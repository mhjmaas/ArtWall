"""How the page that reports a trial looks, and the script that keeps the owner's marks
in the browser and counts them."""

from __future__ import annotations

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
.mark{display:flex;gap:16px;margin-top:12px}.mark label{display:flex;gap:6px;
align-items:center;min-height:44px}small{color:#525c58}
@media (max-width:700px){.pictures{grid-template-columns:1fr}}
"""

SCRIPT = """
const key = 'artwall-trial:' + document.title;
const marks = JSON.parse(localStorage.getItem(key) || '{}');
function count() {
  for (const summary of document.querySelectorAll('[data-way-summary]')) {
    const way = summary.dataset.waySummary;
    const marked = [...document.querySelectorAll(
      'input[data-way="' + way + '"]:checked')];
    const right = marked.filter((one) => one.value === 'right').length;
    summary.querySelector('.right').textContent = right;
    summary.querySelector('.wrong').textContent = marked.length - right;
    summary.querySelector('.share').textContent =
      marked.length ? Math.round(right / marked.length * 100) + '%' : '–';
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
