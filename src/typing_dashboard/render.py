"""Static site generation: plain HTML/CSS and ~40 lines of JavaScript for filtering."""

from __future__ import annotations

import shlex
from collections import Counter, defaultdict
from html import escape
from pathlib import Path
from typing import Any

import json

from typing_dashboard.concepts import AREA_TERMS, GLOSSARY, key_for_tag
from typing_dashboard.compare import CaseComparison, Divergence, compare_snapshot
from typing_dashboard.corpus import CLASSIFICATIONS, Case, Corpus
from typing_dashboard.history import Transition, entry_from_snapshot, transitions, with_pending
from typing_dashboard.models import RunResult, Snapshot, Status

STATUS_LABEL = {
    "agree": "Agreement",
    "divergent": "Divergence to review",
    "not-comparable": "Not comparable",
}
KIND_LABEL = {"diagnostic": "accepted vs rejected", "inference": "different inference"}

CSS = """
:root{--bg:#fff;--fg:#1b1f24;--muted:#59636e;--line:#d1d9e0;--card:#f6f8fa;--accent:#0969da;--warn:#9a6700;--ok:#1a7f37;--code:#f6f8fa}
@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--line:#30363d;--card:#161b22;--accent:#4493f8;--warn:#d29922;--ok:#3fb950;--code:#161b22}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1180px;margin:0 auto;padding:16px}a{color:var(--accent)}
header.top{border-bottom:1px solid var(--line);background:var(--card)}header.top .in{max-width:1180px;margin:0 auto;padding:12px 16px;display:flex;gap:20px;flex-wrap:wrap;align-items:baseline}
header.top strong{font-size:17px}nav a{margin-right:14px}
h1{font-size:24px;margin:.6em 0 .3em}h2{font-size:19px;margin:1.6em 0 .5em;border-bottom:1px solid var(--line);padding-bottom:4px}
.muted{color:var(--muted)}.tiles{display:flex;gap:10px;flex-wrap:wrap}.tile{border:1px solid var(--line);background:var(--card);border-radius:6px;padding:8px 14px;min-width:130px}
.tile b{display:block;font-size:22px}.tile span{color:var(--muted);font-size:13px}
table{border-collapse:collapse;width:100%;margin:8px 0}th,td{border:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}th{background:var(--card);position:sticky;top:0}
.scroll{overflow-x:auto}td.c{white-space:nowrap}code,pre{font:13px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace}pre{background:var(--code);border:1px solid var(--line);border-radius:6px;padding:10px;overflow:auto;margin:6px 0}
.tag{display:inline-block;border:1px solid var(--line);border-radius:10px;padding:0 8px;font-size:12px;margin-right:4px;background:var(--card)}
.lab{display:inline-block;border-radius:4px;padding:0 6px;font-size:13px;border:1px solid var(--line)}
.accepted{border-color:var(--ok)}.rejected{border-style:dashed}.na{color:var(--muted);font-style:italic}
.st-divergent{border-left:4px solid var(--warn)}.st-agree{border-left:4px solid var(--ok)}.st-not-comparable{border-left:4px solid var(--line)}
.controls{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0}input,select{font:inherit;padding:4px 8px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--fg)}
.src{display:grid;grid-template-columns:auto 1fr}.src .n{color:var(--muted);text-align:right;padding-right:10px;user-select:none}.src span{white-space:pre}.src .hl{background:rgba(154,103,0,.18)}
.note{border:1px solid var(--line);border-left:4px solid var(--accent);background:var(--card);padding:8px 12px;border-radius:4px;margin:10px 0}
a.term{color:inherit;text-decoration:underline dotted;text-underline-offset:3px;cursor:help}a.term:hover{color:var(--accent)}
a.term::after{content:"?";display:inline-block;margin-left:3px;width:1.15em;height:1.15em;line-height:1.1em;text-align:center;font-size:.72em;font-weight:600;border:1px solid var(--muted);border-radius:50%;color:var(--muted);vertical-align:.12em;text-decoration:none}
a.term:hover::after{border-color:var(--accent);color:var(--accent)}
dialog#help pre{margin:10px 0 0;white-space:pre-wrap}dialog#help .guide{display:block;margin-top:6px}
.howto{border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:4px;background:var(--card);padding:6px 14px;margin:12px 0}.howto summary{font-weight:600}.howto li{margin:4px 0}
.plain{font-size:16px;border-left:4px solid var(--accent);padding:4px 12px;margin:10px 0;background:var(--card)}
.why{border:1px dashed var(--line);border-radius:4px;padding:6px 14px;margin:10px 0}.why ul{margin:4px 0 4px 18px;padding:0}
dialog#help{max-width:520px;width:calc(100% - 32px);border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg);padding:18px 20px}
dialog#help::backdrop{background:rgba(0,0,0,.45)}dialog#help h2{margin:0 0 8px;border:0;font-size:18px}dialog#help .grp{color:var(--muted);font-size:13px;margin:0 0 6px}
dialog#help .row{display:flex;justify-content:space-between;gap:12px;align-items:center;margin-top:14px}dialog#help button{font:inherit;padding:4px 14px;border:1px solid var(--line);border-radius:4px;background:var(--card);color:var(--fg);cursor:pointer}
.glossary section{border-top:1px solid var(--line);padding:6px 0}.glossary h3{margin:.4em 0 .2em;font-size:16px}.glossary p{margin:.2em 0}
details{margin:6px 0}details.warn{border-left:4px solid #b8860b;padding-left:8px}.spark{vertical-align:middle;color:var(--accent)}summary{cursor:pointer}:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
"""

JS = """
(function(){var d=document.getElementById('help');if(!d||!d.showModal||!window.GLOSSARY)return;
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.term');
if(a){var g=window.GLOSSARY[a.dataset.term];if(!g)return;e.preventDefault();
document.getElementById('help-title').textContent=g.title;document.getElementById('help-group').textContent=g.group;
document.getElementById('help-text').textContent=g.summary;var l=document.getElementById('help-link');
if(g.url){l.href=g.url;l.textContent=g.label+' ↗';l.hidden=false}else{l.hidden=true}
var ex=document.getElementById('help-example');if(g.example){ex.textContent=g.example;ex.hidden=false}else{ex.hidden=true}
var gd=document.getElementById('help-guide');if(g.guide){gd.href=g.guide[1];gd.textContent='Beginner-friendly guide: '+g.guide[0]+' \u2197';gd.hidden=false}else{gd.hidden=true}
var m=document.getElementById('help-more');m.href=a.getAttribute('href');d.showModal();return}
if(e.target===d)d.close()});
document.getElementById('help-close').addEventListener('click',function(){d.close()})})();
(function(){var q=document.getElementById('q'),st=document.getElementById('st'),ar=document.getElementById('ar');
if(!q)return;var rows=[].slice.call(document.querySelectorAll('#matrix tbody tr')),cnt=document.getElementById('count');
function f(){var t=q.value.toLowerCase(),n=0;rows.forEach(function(r){var ok=(!t||r.dataset.text.indexOf(t)>=0)&&(!st.value||r.dataset.status===st.value)&&(!ar.value||r.dataset.area===ar.value);r.hidden=!ok;if(ok)n++});cnt.textContent=n+' of '+rows.length+' cases shown'}
[q,st,ar].forEach(function(e){e.addEventListener('input',f)});f()})();
"""


def term(key: str | None, label: str, depth: int = 0) -> str:
    """A glossary term: a real link to the Concepts page (works without JavaScript), upgraded
    to a help dialog by app.js. Unknown keys render as plain text."""
    if key is None or key not in GLOSSARY:
        return escape(label)
    tip = GLOSSARY[key].summary.split(". ")[0].rstrip(".") + "."
    return (
        f'<a class="term" href="{"../" * depth}concepts.html#{key}" data-term="{key}" '
        f'title="{escape(tip)} (click for details)">{escape(label)}</a>'
    )


def _page(title: str, body: str, depth: int = 0, active: str = "") -> str:
    p = "../" * depth
    nav = "".join(
        f'<a href="{p}{href}"{" aria-current=page" if key == active else ""}>{label}</a>'
        for key, href, label in (
            ("diff", "index.html", "Checker comparison"),
            ("conf", "conformance.html", "Official conformance"),
            ("history", "history.html", "History"),
            ("concepts", "concepts.html", "Concepts"),
            ("about", "about.html", "Method & limits"),
        )
    )
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{escape(title)}</title><link rel=stylesheet href=\"{p}style.css\"></head><body>"
        f'<header class="top"><div class="in"><strong>Python type checker convergence</strong><nav>{nav}</nav></div></header>'
        f"<main>{body}</main>"
        '<dialog id="help" aria-labelledby="help-title"><p class="grp" id="help-group"></p><h2 id="help-title"></h2><p id="help-text"></p><pre id="help-example" hidden></pre><a id="help-guide" class="guide" target="_blank" rel="noopener" hidden></a>'
        '<div class="row"><span><a id="help-link" target="_blank" rel="noopener"></a> · <a id="help-more">All concepts</a></span>'
        '<button id="help-close" type="button">Close</button></div></dialog>'
        f'<script src="{p}glossary.js"></script><script src="{p}app.js"></script></body></html>'
    )


def _cell(run: RunResult | None, cmp: CaseComparison) -> str:
    if run is None:
        return '<span class="na">not run</span>'
    if run.status is not Status.OK:
        return f'<span class="lab na">unavailable: {escape(run.status.value)}</span>'
    n = sum(1 for d in run.diagnostics if d.severity == "error" and d.revealed is None)
    if n:
        return f'<span class="lab rejected">✗ rejected ({n})</span>'
    return '<span class="lab accepted">✓ accepted</span>'


def _case_status_label(cmp: CaseComparison) -> str:
    kinds = sorted({d.kind for d in cmp.divergences})
    extra = f" — {', '.join(KIND_LABEL[k] for k in kinds)}" if kinds else ""
    return STATUS_LABEL[cmp.status] + extra


def _repro(run: RunResult, case: Case) -> str:
    lines = ["mkdir -p /tmp/repro && cd /tmp/repro", f"cat > {case.filename} <<'PY'\n{case.source.rstrip()}\nPY"]
    for name in case.support:
        lines.append(f"cat > {name} <<'PY'\n{(case.path.parent / name).read_text(encoding='utf-8').rstrip()}\nPY")
    for name, content in run.config_files.items():
        lines.append(f"cat > {name} <<'CFG'\n{content.rstrip()}\nCFG")
    lines.append(" ".join(shlex.quote(a) for a in run.command))
    return "\n".join(lines)


def _expectation_summary(comparisons: list[CaseComparison], checkers: list[str]) -> str:
    rows = []
    complete = [c for c in comparisons if c.case.expect == "complete" and c.case.origin != "conformance"]
    for ck in checkers:
        evaluated = [c for c in complete if ck in c.expectations]
        met = sum(1 for c in evaluated if c.expectations[ck].met)
        rows.append(f"<tr><td>{escape(ck)}</td><td>{met} of {len(evaluated)}</td></tr>")
    return (
        '<div class="note">These expectations are <b>authored by this project</b> from the typing specification (each case links the '
        "section) and are pending upstream review. They are not the official conformance verdicts.</div>"
        "<table><thead><tr><th>Checker</th><th>Cases whose authored expectation is met</th></tr></thead><tbody>"
        + "".join(rows)
        + f"</tbody></table><p class=muted>Denominator: {len(complete)} cases with a complete authored expectation, "
        "restricted to runs that completed normally.</p>"
    )


def _status_badge(case: Case, depth: int) -> str:
    if case.status == "official":
        return ""
    label = {"experimental": "experimental", "proposed-upstream": "proposed upstream", "accepted-upstream": "accepted upstream"}[case.status]
    inner = term("experimental", label, depth) if case.status == "experimental" else escape(label)
    return f' <span class="tag">{inner}</span>'


def _names(names: list[str]) -> str:
    return ", ".join(names)


def plain_summary(cmp: CaseComparison) -> str:
    """One or two sentences in plain language describing what the checkers did."""
    n = len(cmp.comparable)
    if n < 2:
        return "Fewer than two checkers completed normally, so there is nothing to compare for this program."
    acc = [c for c, v in cmp.verdicts.items() if v == "accepted"]
    rej = [c for c, v in cmp.verdicts.items() if v == "rejected"]
    if not rej:
        head = f"All {n} checkers accept this program (they report no error)."
    elif not acc:
        head = f"All {n} checkers reject this program (each reports at least one error)."
    else:
        head = f"{len(acc)} of {n} checkers accept this program ({_names(acc)}); {len(rej)} reject it ({_names(rej)})."
    if not cmp.divergences:
        return head + " They also agree on every error line and every revealed type, so there is nothing to investigate."
    parts = []
    for d in cmp.divergences[:3]:
        if d.kind == "diagnostic":
            yes = [c for g in d.groups for c in g if d.values[c].startswith("error")]
            no = [c for g in d.groups for c in g if not d.values[c].startswith("error")]
            parts.append(f"on line {d.line}, {_names(yes)} report an error while {_names(no)} do not")
        else:
            shown = "; ".join(f"{_names(list(g))}: {d.values[g[0]]}" for g in d.groups[:3])
            parts.append(f"on line {d.line}, the inferred type differs ({shown})")
    more = f" (and {len(cmp.divergences) - 3} more)" if len(cmp.divergences) > 3 else ""
    return head + " They disagree: " + "; ".join(parts) + more + "."


def _why_box(cmp: CaseComparison, depth: int) -> str:
    if not cmp.divergences:
        return ""
    return (
        '<div class="why"><b>Why might checkers differ here?</b><ul>'
        f"<li><b>The specification leaves it open.</b> Most {term('inference', 'type inference', depth)} (what type an unannotated expression gets) is not specified, so each checker makes its own design choice. That is usually not a bug.</li>"
        "<li><b>Different defaults.</b> A checker can be stricter or more lenient by policy (for example whether unannotated functions are checked).</li>"
        "<li><b>A limitation or a bug.</b> Only after checking the specification and the checker's documentation. This dashboard does not decide it for you.</li></ul>"
        f'See also {term("divergence", "what a divergence means", depth)}.</div>'
    )


def _kind(kind: str, depth: int = 0) -> str:
    return term("accepted-rejected" if kind == "diagnostic" else "inference", KIND_LABEL[kind], depth)


def _div_row(corpus: Corpus, d: Divergence) -> str:
    tri = corpus.triage.get((d.case_id, d.key))
    cls = CLASSIFICATIONS[tri.classification] if tri else CLASSIFICATIONS["unreviewed"]
    groups = " &nbsp;|&nbsp; ".join(escape(", ".join(g)) for g in d.groups)
    gradual = f' <span class="tag">involves {term("any-unknown", "Any/Unknown")}</span>' if d.gradual else ""
    return (
        f'<tr><td><a href="cases/{d.case_id}.html">{escape(d.case_id)}</a></td><td>{_kind(d.kind)}{gradual}</td>'
        f"<td>line {d.line}</td><td>{groups}</td><td>{escape(cls)}</td></tr>"
    )


def build_site(
    corpus: Corpus, snap: Snapshot, conformance: dict[str, Any] | None, out: Path, repo_url: str,
    history: list[dict[str, Any]] | None = None,
    crosscheck: dict[str, Any] | None = None,
) -> int:
    out.mkdir(parents=True, exist_ok=True)
    (out / "cases").mkdir(exist_ok=True)
    (out / "style.css").write_text(CSS, encoding="utf-8")
    (out / "app.js").write_text(JS, encoding="utf-8")
    (out / "glossary.js").write_text(
        "window.GLOSSARY=" + json.dumps(
            {k: {"title": c.title, "summary": c.summary, "url": c.url, "label": c.link_label, "group": c.group, "example": c.example, "guide": c.guide} for k, c in GLOSSARY.items()},
            ensure_ascii=False,
        ) + ";",
        encoding="utf-8",
    )
    (out / "concepts.html").write_text(_concepts_page(), encoding="utf-8")
    comparisons = compare_snapshot(corpus, snap)
    checkers = [c.name for c in snap.checkers if c.available and c.version != "n/a"]
    pages = 0
    for cmp in comparisons:
        (out / "cases" / f"{cmp.case.id}.html").write_text(_case_page(corpus, snap, cmp, repo_url, conformance), encoding="utf-8")
        pages += 1
    (out / "index.html").write_text(_index(corpus, snap, comparisons, checkers), encoding="utf-8")
    (out / "conformance.html").write_text(_conformance_page(conformance, comparisons, checkers, crosscheck), encoding="utf-8")
    (out / "about.html").write_text(_about(snap, repo_url), encoding="utf-8")
    entries, pending = with_pending(history or [], entry_from_snapshot(corpus, snap))
    (out / "history.html").write_text(_history_page(entries, pending), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return pages + 5


def _howto() -> str:
    return (
        '<details class="howto" open><summary>New here? How to read this page</summary><ul>'
        "<li><b>What it is.</b> A type checker (mypy, pyright, …) reads your annotated Python and reports errors without running it. "
        "Here, the same small programs are given to several checkers, and we record where they <b>disagree</b>.</li>"
        f"<li><b>Why it matters.</b> If your code passes one checker and fails another, you hit friction. Agreement helps developers, CI and coding assistants.</li>"
        f"<li><b>Reading the table.</b> ✓ accepted means no error was reported; ✗ rejected means at least one. "
        f"A disagreement is <i>not</i> automatically a bug: often the {term('inference', 'specification says little')} about the case.</li>"
        f"<li><b>Unfamiliar word?</b> Terms with a <b>?</b> (like {term('narrowing', 'narrowing')} or {term('variance', 'variance')}) open a short explanation with an example and a link to the documentation. "
        '<a href="concepts.html">All concepts</a>.</li>'
        '<li><b>Looking for the official scores?</b> They are on the <a href="conformance.html">conformance page</a>, kept separate from this comparison.</li></ul></details>'
    )


def _start_here(comparisons: list[CaseComparison]) -> str:
    ranked = sorted((c for c in comparisons if c.divergences), key=lambda c: (-len(c.divergences), c.case.id))[:5]
    if not ranked:
        return ""
    rows = "".join(
        f'<tr><td><a href="cases/{c.case.id}.html">{escape(c.case.title)}</a></td><td>{escape(plain_summary(c))}</td></tr>'
        for c in ranked
    )
    return (
        "<h2>Interesting disagreements to start with</h2>"
        '<p class="muted">The cases where checkers differ in the most places (a way to find examples, not a ranking of checkers).</p>'
        f"<table><thead><tr><th>Case</th><th>What happens</th></tr></thead><tbody>{rows}</tbody></table>"
    )


def _index(corpus: Corpus, snap: Snapshot, all_comparisons: list[CaseComparison], checkers: list[str]) -> str:
    comparisons = [c for c in all_comparisons if c.case.origin != "conformance"]
    n_official = len(all_comparisons) - len(comparisons)
    n_cmp = [c for c in comparisons if c.status != "not-comparable"]
    n_div = [c for c in comparisons if c.status == "divergent"]
    exploratory_ids = {c.case.id for c in comparisons}
    infra = [r for r in snap.runs if r.case_id in exploratory_ids and r.status not in (Status.OK, Status.UNSUPPORTED)]
    unavailable = [r for r in snap.runs if r.case_id in exploratory_ids and r.status is Status.UNSUPPORTED]
    tiles = [
        (len(comparisons), "cases executed"),
        (len(n_cmp), "comparable cases (≥2 checkers ok)"),
        (len(n_cmp) - len(n_div), "cases where all checkers agree"),
        (len(n_div), "cases with a divergence to review"),
        (sum(len(c.divergences) for c in comparisons), "divergent observations"),
        (len(infra), "crashes / timeouts / parse failures"),
        (len(unavailable), "runs unavailable (unsupported)"),
    ]
    body = [
        "<h1>Do Python type checkers agree?</h1>",
        '<p class="muted">The same small programs are given to several type checkers under a documented baseline. '
        f'A {term("divergence", "divergence")} is an <b>observation</b>, not a verdict: the typing specification is the authority, and no checker (nor the majority) is treated as the reference. '
        'See <a href="about.html">method &amp; limits</a>. This page covers the exploratory corpus; the '
        f'{n_official} official conformance tests have their own <a href="conformance.html">page</a>.</p>',
        f'<p class="muted">Snapshot {escape(snap.created_at)} · target Python {escape(snap.python_target)} (default), target platform {escape(snap.python_platform or 'unspecified')} · run on {escape(snap.platform)} · '
        f"corpus <code>{escape(snap.corpus_revision)}</code> · harness {escape(snap.harness_version)} · {term('normalization', 'normalization')} v{snap.normalization_version}</p>",
        _howto(),
        '<div class="tiles">' + "".join(f'<div class="tile"><b>{n}</b><span>{escape(label)}</span></div>' for n, label in tiles) + "</div>",
        "<h2>Checkers</h2><table><thead><tr><th>Checker</th><th>Version</th><th>Baseline profile</th><th>Runs</th></tr></thead><tbody>",
    ]
    for info in snap.checkers:
        runs = [r for r in snap.runs if r.checker == info.name]
        ok = sum(1 for r in runs if r.status is Status.OK)
        body.append(
            f'<tr><td><a href="{escape(info.homepage)}">{escape(info.display_name)}</a></td><td><code>{escape(info.version)}</code></td>'
            f"<td>{escape(info.profile)}</td><td>{ok} of {len(runs)} completed</td></tr>"
        )
    body.append("</tbody></table>")
    body.append(_start_here(comparisons))
    # by area
    by_area: dict[str, list[CaseComparison]] = defaultdict(list)
    for item in comparisons:
        by_area[item.case.area].append(item)
    body.append("<h2>Agreement by feature area</h2><table><thead><tr><th>Area</th><th>Cases</th><th>Comparable</th><th>All agree</th><th>Divergent</th></tr></thead><tbody>")
    for area, cs in sorted(by_area.items()):
        comp = [c for c in cs if c.status != "not-comparable"]
        div = [c for c in comp if c.status == "divergent"]
        body.append(
            f"<tr><td>{term(AREA_TERMS.get(area), area)}</td><td>{len(cs)}</td><td>{len(comp)} of {len(cs)}</td>"
            f"<td>{len(comp) - len(div)} of {len(comp)}</td><td>{len(div)} of {len(comp)}</td></tr>"
        )
    body.append("</tbody></table>")
    body.append("<h2>Spec-based " + term("expectation", "expectations") + " (project-authored)</h2>" + _expectation_summary(comparisons, checkers))
    # matrix
    areas = sorted(by_area)
    body.append("<h2>Test-by-checker matrix</h2>")
    body.append(
        '<div class="controls"><label>Search <input id="q" type="search" placeholder="case, tag, title"></label>'
        '<label>Status <select id="st"><option value="">all</option>'
        + "".join(f'<option value="{k}">{v}</option>' for k, v in STATUS_LABEL.items())
        + '</select></label><label>Area <select id="ar"><option value="">all</option>'
        + "".join(f'<option value="{escape(a)}">{escape(a)}</option>' for a in areas)
        + '</select></label><span id="count" class="muted" aria-live="polite"></span></div>'
    )
    body.append('<div class="scroll"><table id="matrix"><thead><tr><th>Case</th><th>Area</th>')
    body.append("".join(f"<th>{escape(ck)}</th>" for ck in checkers) + "<th>Result</th></tr></thead><tbody>")
    for cmp in comparisons:
        c = cmp.case
        text = escape(f"{c.id} {c.title} {' '.join(c.tags)}".lower())
        cells = "".join(f'<td class="c">{_cell(cmp.runs.get(ck), cmp)}</td>' for ck in checkers)
        body.append(
            f'<tr class="st-{cmp.status}" data-text="{text}" data-status="{cmp.status}" data-area="{escape(c.area)}">'
            f'<td><a href="cases/{c.id}.html">{escape(c.title)}</a>{_status_badge(c, 0)}<br><code class="muted">{c.id}</code></td><td>{term(AREA_TERMS.get(c.area), c.area)}</td>{cells}'
            f"<td>{escape(_case_status_label(cmp))}</td></tr>"
        )
    body.append("</tbody></table></div>")
    body.append(
        f'<p class="muted">See {term("accepted-rejected", "accepted / rejected")}. ✓ accepted: no error-severity diagnostic. ✗ rejected: n error-severity diagnostics (whether that is right is a separate question). '
        "Warnings and informational diagnostics are kept in the case pages but do not count as rejection.</p>"
    )
    # divergences
    divs = [d for c in comparisons for d in c.divergences]
    body.append(f"<h2>All divergent observations ({len(divs)})</h2>")
    body.append(
        "<table><thead><tr><th>Case</th><th>Kind</th><th>Where</th><th>Checkers grouped by identical result</th><th>Classification</th></tr></thead><tbody>"
        + "".join(_div_row(corpus, d) for d in divs)
        + "</tbody></table>"
    )
    return _page("Python type checker convergence", "".join(body), 0, "diff")


def _case_page(corpus: Corpus, snap: Snapshot, cmp: CaseComparison, repo_url: str, conformance: dict[str, Any] | None = None) -> str:
    c = cmp.case
    div_lines = {ln for d in cmp.divergences for ln in d.highlight_lines}
    src_lines = c.source.rstrip("\n").split("\n")
    nums = "".join(f'<span class="n">{i}</span><span class="{"hl" if i in div_lines else ""}">{escape(t) or " "}</span>' for i, t in enumerate(src_lines, 1))
    b = [
        f'<p><a href="../index.html">← all cases</a></p><h1>{escape(c.title)}</h1>',
        f'<p class="muted"><code>{c.id}</code>{_status_badge(c, 1)} · {term(AREA_TERMS.get(c.area), c.area, 1)} · origin: {escape(c.origin)} · {term("profile", "profile", 1)}: {escape(c.profile)} · needs Python ≥ {c.min_python} · '
        f'{" ".join(f"<span class=tag>{term(key_for_tag(t), t, 1)}</span>" for t in c.tags)}</p>',
        f"<p>{escape(c.description)}</p>",
        f'<p class="plain"><b>In plain words:</b> {escape(plain_summary(cmp))}</p>',
        _why_box(cmp, 1),
        f'<p><b>Result:</b> {escape(_case_status_label(cmp))}'
        + (f' · excluded from comparison: {escape(", ".join(f"{k} ({v})" for k, v in cmp.excluded.items()))}' if cmp.excluded else "")
        + "</p>",
        "<h2>Source</h2>",
        f'<div class="src" role="region" aria-label="source" style="background:var(--code);border:1px solid var(--line);border-radius:6px;padding:8px;overflow:auto"><code style="display:contents">{nums}</code></div>',
        '<p class="muted">Highlighted lines carry a divergent observation. '
        f'<a href="{repo_url}/blob/main/corpus/cases/{c.id}.py">Source file</a> · sha256 <code>{c.sha256[:16]}</code></p>',
    ]
    if c.spec:
        b.append("<h2>Specification</h2><ul>" + "".join(f'<li><a href="{escape(s)}">{escape(s)}</a></li>' for s in c.spec) + "</ul>")
    if c.expect == "complete":
        marks = c.expected.required_lines
        source_note = (
            "Imported with the official suite's <code># E</code> markers and evaluated with its rules (required, optional <code># E?</code> and tagged groups)."
            if c.origin == "conformance"
            else "Written by this project from the specification, pending upstream review."
        )
        b.append(
            f"<h2>{term('expectation', 'Expectation', 1)}</h2><p>Lines that must be rejected: {', '.join(map(str, marks)) or 'none'}"
            f"{'; plus optional lines and tagged groups, see the source markers' if c.expected.groups or any(o for _, o in c.expected.lines.values()) else ''}. "
            f"Every other line must be accepted. <span class=muted>{source_note}</span></p><table><thead><tr><th>Checker</th><th>Expectation</th></tr></thead><tbody>"
        )
        for ck, e in cmp.expectations.items():
            msg = "met" if e.met else "not met: " + "; ".join(escape(x) for x in e.problems)
            b.append(f"<tr><td>{escape(ck)}</td><td>{msg}</td></tr>")
        b.append("</tbody></table>")
    if cmp.divergences:
        b.append("<h2>Divergent observations</h2>")
        for d in cmp.divergences:
            tri = corpus.triage.get((d.case_id, d.key))
            cls = CLASSIFICATIONS[tri.classification] if tri else CLASSIFICATIONS["unreviewed"]
            b.append(f"<h3>Statement at line {d.line}: {_kind(d.kind, 1)}</h3><table><thead><tr><th>Checkers</th><th>Observed</th></tr></thead><tbody>")
            for g in d.groups:
                lines = sorted({ln for ck in g for ln in d.actual_lines.get(ck, ())})
                at = f' <span class="muted">(reported at line{"s" if len(lines) > 1 else ""} {", ".join(map(str, lines))})</span>' if lines and lines != [d.line] else ""
                b.append(f"<tr><td>{escape(', '.join(g))}</td><td><code>{escape(d.values[g[0]])}</code>{at}</td></tr>")
            b.append(f"</tbody></table><p><b>Classification:</b> {escape(cls)}")
            if tri:
                b.append(f" — {escape(tri.note)}" + "".join(f' · <a href="{escape(i)}">{escape(i)}</a>' for i in tri.issues))
            b.append("</p>")
    if conformance and c.origin == "conformance":
        b.append(_upstream_scoring(conformance, c.id))
    b.append(f"<h2>Per-checker results</h2><table><thead><tr><th>Checker</th><th>Version</th><th>Execution</th><th>Exit</th><th>Time</th><th>Diagnostics (<b>reveal</b> = {term('reveal_type', 'reveal_type', 1)} output)</th></tr></thead><tbody>")
    versions = {k.name: k.version for k in snap.checkers}
    for ck, r in cmp.runs.items():
        diags = "<br>".join(
            f"<code>{d.line}:{d.column or ''}</code> {escape(d.severity)}"
            + (f" [{escape(d.code)}]" if d.code else "")
            + (f" <b>reveal</b> <code>{escape(d.revealed)}</code>" if d.revealed is not None else f" {escape(d.message.splitlines()[0])}")
            for d in r.diagnostics
        )
        status = r.status.value + (f" — {escape(r.detail)}" if r.detail and r.status is not Status.OK else "")
        b.append(
            f"<tr><td>{escape(ck)}</td><td><code>{escape(versions.get(ck, ''))}</code></td><td>{status}</td>"
            f"<td>{'' if r.exit_code is None else r.exit_code}</td><td>{r.duration_s:.2f}s</td><td>{diags or '<span class=muted>none</span>'}</td></tr>"
        )
    b.append("</tbody></table>")
    b.append("<h2>Raw output and reproduction</h2>")
    for ck, r in cmp.runs.items():
        if r.status is Status.UNSUPPORTED:
            continue
        b.append(f"<details><summary>{escape(ck)}</summary><p>Command: <code>{escape(' '.join(r.command))}</code> (target Python {escape(r.python_target or snap.python_target)}, profile {escape(r.profile)})</p>")
        b.append(f"<p>Copyable reproduction:</p><pre>{escape(_repro(r, c))}</pre>")
        b.append(f"<p>stdout</p><pre>{escape(r.stdout) or '(empty)'}</pre><p>stderr</p><pre>{escape(r.stderr) or '(empty)'}</pre></details>")
    return _page(f"{c.title} — type checker convergence", "".join(b), 1, "diff")


def _conformance_page(conf: dict[str, Any] | None, comparisons: list[CaseComparison], checkers: list[str], crosscheck: dict[str, Any] | None = None) -> str:
    official = [c for c in comparisons if c.case.origin == "conformance"]
    body = ["<h1>Official conformance suite</h1>"]
    if conf is None:
        body.append("<p>No upstream import found. Run <code>typing-dashboard import-conformance</code>.</p>")
    else:
        body.append(
            '<h2>1. Upstream results (imported, not reproduced)</h2><div class="note"><b>Imported, not reproduced.</b> Copied verbatim from the typing council\'s result files '
            f'(<a href="{escape(conf["source"])}">python/typing conformance/results</a>), pinned to revision <code>{escape(conf["upstream_revision"][:12])}</code> '
            f"({escape(conf['upstream_date'])}). Versions are those upstream used, which may differ from this snapshot's.</div>"
            "<table><thead><tr><th>Checker</th><th>Version (upstream run)</th><th>Automated check passes</th>"
            "<th>Manually scored: Pass</th><th>Partial</th><th>Unsupported</th><th>Not scored</th></tr></thead><tbody>"
        )
        for name, d in conf["checkers"].items():
            c, a = d["counts"], d["automated"]
            body.append(
                f"<tr><td>{escape(name)}</td><td><code>{escape(d['version'])}</code></td><td>{a.get('Pass', 0)} of {sum(a.values())}</td>"
                f"<td>{c.get('Pass', 0)}</td><td>{c.get('Partial', 0)}</td><td>{c.get('Unsupported', 0)}</td><td>{c.get('Not scored', 0)}</td></tr>"
            )
        body.append(
            "</tbody></table><p class=muted>“Automated check” compares output with the <code># E</code> markers and can fail on legitimate alternatives. "
            "“Manually scored” is a human verdict, absent when nobody reviewed that test. They are different measurements and are not merged.</p>"
        )
    body.append(
        "<h2>2. Independent reproduction by this harness</h2>"
        f'<div class="note">Each official test program is run <b>unmodified</b> with the official {term("expectation", "<code># E</code> semantics".replace("<code>", "").replace("</code>", ""))}, one file per directory (with its helper modules), '
        f"under the <i>{term('profile', 'conformance profile')}</i>: the options of the official runner (mypy/zuban <code>--enable-error-code deprecated</code>, the ty rule set of <code>tests/ty.toml</code>, "
        "pyright and pyrefly warnings counted as errors). <b>Differences from upstream conditions:</b> target Python 3.15 instead of 3.12, checker versions below instead of the upstream ones, "
        "mypy's <code>TypeForm</code> flag omitted (enabled by default in 2.4), upstream per-test ignore lists not applied. Only the automated check is reproduced, not the manual scoring.</div>"
    )
    if official:
        up = (conf or {}).get("checkers", {})
        body.append("<table><thead><tr><th>Checker</th><th>Reproduced: automated check passes</th><th>Same verdict as upstream's automated check</th></tr></thead><tbody>")
        for ck in checkers:
            mine = {c.case.id: c.expectations[ck].met for c in official if ck in c.expectations}
            theirs = {k: v["automated"] == "Pass" for k, v in up.get(ck, {}).get("tests", {}).items()}
            common = [k for k in mine if k in theirs]
            same = sum(mine[k] == theirs[k] for k in common)
            cmp_txt = f"{same} of {len(common)}" if common else "no upstream data"
            body.append(f"<tr><td>{escape(ck)}</td><td>{sum(mine.values())} of {len(mine)}</td><td>{cmp_txt}</td></tr>")
        body.append("</tbody></table>")
        body.append("<h2>3. Per-test results</h2><p class=muted>“pass”/“fail”: this harness's automated check; “≠ upstream” marks a verdict that differs from upstream's automated check at the pinned revision.</p>")
        body.append('<div class="scroll"><table><thead><tr><th>Test</th>' + "".join(f"<th>{escape(ck)}</th>" for ck in checkers) + "<th>Checkers disagree on</th></tr></thead><tbody>")
        for c in official:
            cells = []
            for ck in checkers:
                e = c.expectations.get(ck)
                if e is None:
                    cells.append('<td class="na">unavailable</td>')
                    continue
                u = up.get(ck, {}).get("tests", {}).get(c.case.id)
                diff = " <b>≠ upstream</b>" if u and (u["automated"] == "Pass") != e.met else ""
                cells.append(f'<td class="c">{"✓ pass" if e.met else "✗ fail"}{diff}</td>')
            n_div = len(c.divergences)
            body.append(
                f'<tr><td><a href="cases/{c.case.id}.html">{escape(c.case.id)}</a></td>{"".join(cells)}'
                f"<td>{n_div} observation{'s' if n_div != 1 else ''}</td></tr>"
            )
        body.append("</tbody></table></div>")
    if crosscheck:
        body.append(_crosscheck_html(crosscheck))
    return _page("Official conformance", "".join(body), 0, "conf")


def _crosscheck_html(xc: dict[str, Any]) -> str:
    rows, details = [], []
    for name, d in xc["checkers"].items():
        rows.append(
            f"<tr><td>{escape(name)}</td><td><code>{escape(d['official_runner_version'])}</code></td>"
            f"<td>{d['agree']} of {d['total']}</td><td>{len(d['disagreements'])}</td></tr>"
        )
        for x in d["disagreements"]:
            why = (
                "explained: the official results carry a per-test ignore list that this harness does not apply"
                if x["category"] == "ignore-list" else "not explained mechanically; see the official runner's own difference text"
            )
            text = escape(x["official_diff"][:400] or "(none)")
            details.append(
                f"<li><b>{escape(name)}</b> · {escape(x['test'])}: official runner <b>{x['official']}</b>, this harness <b>{x['harness']}</b>. {why}.<pre>{text}</pre></li>"
            )
    return (
        "<h2>4. Cross-check against the unmodified official runner</h2>"
        f'<div class="note">The official runner (revision <code>{escape(xc["upstream_revision"][:12])}</code>) was executed unmodified with the same checker versions, '
        f'in the same environment, at the interpreter\'s Python version (<b>{escape(xc["python"])}</b>, not the 3.15 of the baseline above); this harness was re-run at that same version and the two automated verdicts compared. '
        "It validates this harness's port of the marker rules and runner options, <b>not any checker</b>.</div>"
        "<table><thead><tr><th>Checker</th><th>Version</th><th>Same verdict</th><th>Disagreements</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table>"
        + (f"<details><summary>Disagreements ({len(details)})</summary><ul>{''.join(details)}</ul></details>" if details else "<p>No disagreement.</p>")
    )


def _concepts_page() -> str:
    groups: dict[str, list[str]] = {}
    for key, c in GLOSSARY.items():
        groups.setdefault(c.group, []).append(key)
    b = [
        "<h1>Concepts</h1>",
        '<p class="muted">Short explanations of the typing notions used in the corpus, each linked to the specification where it defines the behavior. '
        "Dotted-underlined terms elsewhere open these entries. Where the specification says nothing (most inference behavior), the entry says so.</p>",
    ]
    for group, keys in groups.items():
        b.append(f'<h2>{escape(group)}</h2><div class="glossary">')
        for key in sorted(keys, key=lambda k: GLOSSARY[k].title.lower()):
            c = GLOSSARY[key]
            link = f' <a href="{escape(c.url)}">{escape(c.link_label)} ↗</a>' if c.url else ' <span class="muted">(no dedicated specification section)</span>'
            guide = f'<br><a href="{escape(c.guide[1])}">Beginner-friendly guide: {escape(c.guide[0])} ↗</a>' if c.guide else ""
            ex = f"<pre>{escape(c.example)}</pre>" if c.example else ""
            b.append(f'<section id="{key}"><h3>{escape(c.title)}</h3><p>{escape(c.summary)}{link}{guide}</p>{ex}</section>')
        b.append("</div>")
    return _page("Concepts", "".join(b), 0, "concepts")


def _about(snap: Snapshot, repo_url: str) -> str:
    body = f"""<h1>Method &amp; limits</h1>
<h2>What this is</h2>
<p>A harness that runs identical, self-contained programs through several type checkers, records raw results, and reports where they disagree. It complements, and does not replace, the
<a href="https://github.com/python/typing/tree/main/conformance">official conformance suite</a>, which measures conformance on spec-defined behavior.</p>
<h2>Baseline profile</h2>
<ul><li>Python target {escape(snap.python_target)} and target platform {escape(snap.python_platform or 'unspecified')}, both fixed explicitly with each checker's own option so results do not depend on the machine running the harness; the checkers are run without site-packages from the host.</li>
<li>Each checker runs in its <b>default</b> mode from a temporary directory with an explicit minimal config file, so no project or user configuration leaks in. Settings are not tuned per checker to manufacture agreement.</li>
<li>Strict modes are not equivalent across checkers and are not part of this baseline.</li>
<li>Corpus programs are never executed. Checkers that import (execute) the analyzed module are therefore not run.</li></ul>
<h2>Reading the results</h2>
<ul><li>A rejection is an <b>error-severity</b> diagnostic. Divergences are compared per source line: a checker reporting an error where another does not, or a different revealed type.</li>
<li>Revealed types are compared after conservative normalization (module qualification, quote style, order of union and Literal members). Everything else, including <code>Any</code> versus <code>Unknown</code>, <code>Literal[1]</code> versus <code>int</code>, and callable rendering, is shown as different even when the checkers may mean the same thing.</li>
<li>Many divergent inferences are legitimately unspecified. Divergence is not shown in red because it does not mean any checker is wrong.</li>
<li>Line-based comparison can be fooled by multi-line statements; cases are kept to one statement per line.</li></ul>
<h2>Limits</h2>
<ul><li>Small hand-picked corpus; not a statistical sample.</li><li>Expectations in this corpus are authored by this project from the spec and pending upstream review.</li>
<li>Each checker uses its own bundled standard-library stubs (typeshed), listed below; they are part of the implementation under test and are deliberately not aligned. A controlled experiment measured how much that matters (see the repository's <code>docs/methodology.md</code>).</li>
<li>Checkers are run without network isolation beyond not passing credentials; see the repository docs.</li></ul>
{_typeshed_table(snap)}
<p><a href="{repo_url}">Source, corpus and documentation</a></p>"""
    return _page("Method & limits", body, 0, "about")


def _upstream_scoring(conf: dict[str, Any], test: str) -> str:
    rows = []
    for ck, d in conf["checkers"].items():
        t = d["tests"].get(test)
        if t:
            notes = escape(t.get("notes", "")) or '<span class="muted">no note</span>'
            rows.append(f"<tr><td>{escape(ck)}</td><td>{escape(t['conformant'])}</td><td>{escape(t['automated'])}</td><td>{notes}</td></tr>")
    return (
        "<h2>Scoring by the typing council's reviewers (imported)</h2>"
        f'<p class="muted">Copied verbatim from the official results at revision <code>{escape(conf["upstream_revision"][:12])}</code>, produced with the checker versions upstream used. '
        "“Manual” is a human verdict, “Automated” the official marker check; the notes describe known gaps of the whole test, not necessarily the observation above.</p>"
        "<table><thead><tr><th>Checker</th><th>Manual</th><th>Automated</th><th>Reviewer notes</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"
    )


def _typeshed_table(snap: Snapshot) -> str:
    rows = "".join(
        f"<tr><td>{escape(c.display_name)}</td><td>{escape(c.typeshed) if c.typeshed else '<span class=muted>not inspectable (vendored in a native binary) or not recorded in this snapshot</span>'}</td></tr>"
        for c in snap.checkers if c.available
    )
    return (
        "<h2>Standard-library stubs (typeshed) per checker</h2><table><thead><tr><th>Checker</th><th>Bundled typeshed</th></tr></thead>"
        f"<tbody>{rows}</tbody></table><p class=muted>Equal content fingerprints mean identical stubs. Checkers that record the same upstream commit can still differ when they patch the stubs.</p>"
    )


def _sparkline(values: list[int | None], total: int) -> str:
    """Tiny inline SVG of a series (None = no data); the numbers are always shown next to it."""
    pts = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(pts) < 2 or total <= 0:
        return ""
    w, h = 90, 18
    step = w / (len(values) - 1)
    path = " ".join(f"{i * step:.1f},{h - 2 - (v / total) * (h - 4):.1f}" for i, v in pts)
    return f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="trend"><polyline fill="none" stroke="currentColor" stroke-width="1.5" points="{path}"/></svg>'


def _short_key(key: str) -> str:
    case, checker, profile = key.split("|")
    suffix = "" if profile == "baseline" else f" [{profile}]"
    return f'<a href="cases/{escape(case)}.html">{escape(case)}</a> · {escape(checker)}{suffix}'


def _transition_html(t: Transition, label: str) -> str:
    groups = t.by_cause()
    out = [f"<h3>{escape(label)}</h3>"]
    if t.environment:
        out.append("<p class=muted>Inputs that changed: " + "; ".join(escape(e) for e in t.environment) + ".</p>")
    else:
        out.append("<p class=muted>No input changed (same checker versions, corpus and settings).</p>")
    if not t.changes:
        out.append("<p>No run changed outcome.</p>")
        return "".join(out)
    flips = Counter(c.verdict for c in t.changes if c.verdict)
    if flips:
        out.append(
            "<p>Official-test automated verdict changes: "
            + ", ".join(f"{n}× {escape(v)}" for v, n in sorted(flips.items()))
            + ". These say how the automated check scored a run, not that the checker got better or worse in absolute terms.</p>"
        )
    for cause, changes in sorted(groups.items(), key=lambda kv: (cause_rank(kv[0]), kv[0])):
        shown = changes[:60]
        rows = "".join(
            f"<li>{_short_key(c.key)}{' — <b>' + escape(c.verdict) + '</b>' if c.verdict else ''}</li>" for c in shown
        )
        more = f"<li>… and {len(changes) - len(shown)} more</li>" if len(changes) > len(shown) else ""
        warn = ' class="warn"' if cause.startswith("unexplained") else ""
        out.append(f"<details{warn}><summary><b>{len(changes)}</b> · {escape(cause)}</summary><ul>{rows}{more}</ul></details>")
    return "".join(out)


def cause_rank(cause: str) -> int:
    return 0 if cause.startswith("unexplained") else 1


def _history_page(entries: list[dict[str, Any]], pending: bool) -> str:
    body = [
        "<h1>History</h1>",
        '<p class="muted">Each row is one recorded measurement. A new row is recorded only when something measured differs from the previous one '
        "(a checker version, the corpus, the harness settings, or an outcome). Changes are attributed to the <i>inputs that changed</i>; "
        "an outcome change is an <b>observation</b>, never by itself a regression or a fix with respect to the typing specification.</p>",
    ]
    if not entries:
        return _page("History", "".join(body + ["<p>No history recorded yet.</p>"]), 0, "history")
    names = sorted({n for e in entries for n in e["checkers"]})
    head = "".join(f"<th>{escape(n)}</th>" for n in names)
    rows = []
    for i, e in enumerate(entries):
        cells = []
        for n in names:
            ver = e["checkers"].get(n)
            ok = e["official"].get(n)
            prev = entries[i - 1]["checkers"].get(n) if i else ver
            mark = " <b>↑</b>" if i and ver != prev else ""
            cells.append(f"<td class=c><code>{escape(ver.split(' (')[0]) if ver else '—'}</code>{mark}<br><span class=muted>{ok[0]}/{ok[1]} official</span></td>" if ver and ok else "<td class=na>—</td>")
        flag = " <i>(this build, not recorded yet)</i>" if pending and i == len(entries) - 1 else ""
        rows.append(
            f"<tr><td>{escape(e['recorded_at'][:10])}{flag}<br><span class=muted>corpus <code>{escape(e['corpus_revision'][7:15])}</code>, py {escape(e['python_target'])}</span></td>"
            f"{''.join(cells)}<td class=c>{e['exploratory']['divergent_cases']} / {e['exploratory']['comparable_cases']}</td></tr>"
        )
    trend = "".join(
        f"<tr><td>{escape(n)}</td><td>{_sparkline([(e['official'].get(n) or [None, 0])[0] for e in entries], max((e['official'].get(n) or [0, 0])[1] for e in entries))}</td></tr>"
        for n in names
    )
    body.append(
        '<div class="scroll"><table><thead><tr><th>Recorded</th>' + head + "<th>Divergent / comparable exploratory cases</th></tr></thead><tbody>"
        + "".join(reversed(rows)) + "</tbody></table></div><p class=muted>↑ = checker version changed since the previous row.</p>"
        "<h2>Official automated-check passes over time</h2><table><tbody>" + trend + "</tbody></table>"
    )
    ts = transitions(entries)
    if ts:
        body.append("<h2>What changed between measurements</h2>")
        for k, t in enumerate(reversed(ts)):
            label = f"{t.older['recorded_at'][:10]} → {t.newer['recorded_at'][:10]}" + (" (this build)" if pending and k == 0 else "")
            body.append(_transition_html(t, label))
    else:
        body.append("<p>Only one measurement so far; differences will appear once a second, different one is recorded.</p>")
    return _page("History", "".join(body), 0, "history")
