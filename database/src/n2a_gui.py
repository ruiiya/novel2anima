#!/usr/bin/env python3
"""Novel2Anima GUI: story status, character lookup, blind creation.

Stdlib only. Read-only SQLite + CLI subprocess for the one write action
(blind create). Run:
    python database/src/n2a_gui.py
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import subprocess
import sys
import threading
import uuid
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "database" / "src"
sys.path.insert(0, str(SRC))

from n2m_db import DEFAULT_DB  # noqa: E402
import n2a_studio  # noqa: E402

CONFIG = {
    "db": DEFAULT_DB,
    "blind_db": Path.home() / ".novel2anima" / "blind_bindings.db",
    "port": 8765,
}
STAGES = ("STORY", "RESEARCH_VISUAL", "STORYBOARD", "PROMPTS")
STORY_CACHE = {"at": 0.0, "data": None}
ALBUM_CACHE = {"at": 0.0, "data": None}
PAGE_SIZE = 40
JOBS: dict[str, dict] = {}
JOB_LOCK = threading.Lock()

CSS = """
:root{
  --bg:#f4f5f7;--surface:#fff;--surface-2:#f8fafc;--border:#e4e7ec;
  --text:#101828;--muted:#667085;--accent:#4f46e5;--accent-2:#4338ca;--accent-soft:#eef2ff;
  --ok:#067647;--ok-bg:#ecfdf3;--warn:#b54708;--warn-bg:#fffaeb;
  --bad:#b42318;--bad-bg:#fef3f2;--info:#175cd3;--info-bg:#eff8ff;
  --radius:10px;--shadow:0 1px 2px rgba(16,24,40,.04),0 1px 3px rgba(16,24,40,.08);
}
@media (prefers-color-scheme:dark){
  :root{--bg:#0b1020;--surface:#121826;--surface-2:#182033;--border:#263041;
    --text:#e5e7eb;--muted:#98a2b3;--accent:#818cf8;--accent-2:#6366f1;--accent-soft:#1e1b4b;
    --ok:#6ce9a6;--ok-bg:#052e1c;--warn:#fec84b;--warn-bg:#3b2a05;
    --bad:#fda29b;--bad-bg:#3b0d0a;--info:#84caff;--info-bg:#0b2545;--shadow:none}
}
*{box-sizing:border-box}html,body{margin:0;padding:0}
body{font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;
  background:var(--bg);color:var(--text);letter-spacing:-.01em}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.sidebar{position:fixed;inset:0 auto 0 0;width:220px;background:var(--surface);
  border-right:1px solid var(--border);padding:18px 12px;display:flex;flex-direction:column;gap:6px}
.brand{display:flex;align-items:center;gap:10px;padding:6px 10px 18px;font-weight:600;font-size:15px}
.brand .logo{width:30px;height:30px;border-radius:9px;background:var(--accent);color:#fff;
  display:grid;place-items:center;font-size:11px;font-weight:700}
.nav{display:flex;flex-direction:column;gap:2px}
.nav a{display:flex;align-items:center;gap:10px;height:38px;padding:0 10px;border-radius:8px;
  color:var(--muted);font-weight:500}
.nav a svg{width:18px;height:18px;flex:none}
.nav a:hover{background:var(--surface-2);color:var(--text);text-decoration:none}
.nav a.active{background:var(--accent-soft);color:var(--accent)}
.sidebar .foot{margin-top:auto;padding:12px 10px 2px;color:var(--muted);
  font-size:12px;border-top:1px solid var(--border)}
.main{margin-left:220px;min-width:0}
.topbar{position:sticky;top:0;z-index:5;height:56px;display:flex;align-items:center;
  justify-content:space-between;gap:12px;padding:0 24px;background:var(--surface);
  border-bottom:1px solid var(--border)}
.crumb{color:var(--muted);font-size:13px;display:flex;gap:8px;align-items:center;min-width:0}
.crumb b{color:var(--text);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.content{padding:24px;max-width:1450px;margin:0 auto}
h1{font-size:24px;line-height:1.2;font-weight:600;letter-spacing:-.02em;margin:0 0 4px}
.page-sub{color:var(--muted);font-size:13px;margin:0 0 20px}
h2{font-size:14px;font-weight:600;margin:0 0 12px}
.muted{color:var(--muted)}small{color:var(--muted)}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);
  padding:20px;box-shadow:var(--shadow);margin:0 0 16px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:16px;margin:0 0 20px}
.stat{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);
  padding:18px 20px;box-shadow:var(--shadow)}
.stat b{display:block;font-size:28px;line-height:1.1;font-weight:600;font-variant-numeric:tabular-nums}
.stat span{color:var(--muted);font-size:13px}
.table-wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--border);
  border-radius:var(--radius);box-shadow:var(--shadow);margin:0 0 16px}
table{width:100%;border-collapse:separate;border-spacing:0;background:var(--surface);
  font-size:14px;min-width:620px}
th{padding:10px 14px;text-align:left;font-size:11px;text-transform:uppercase;letter-spacing:.05em;
  color:var(--muted);background:var(--surface-2);border-bottom:1px solid var(--border);font-weight:600}
td{padding:12px 14px;border-bottom:1px solid var(--border);vertical-align:top;overflow-wrap:anywhere}
tr:last-child td{border-bottom:0}tbody tr:hover td{background:var(--surface-2)}
.stories{table-layout:fixed}
.stories th:nth-child(1){width:36%}.stories th:nth-child(2){width:10%}
.stories th:nth-child(3){width:22%}.stories th:nth-child(4){width:18%}
.stories th:nth-child(5){width:14%}
.badge{display:inline-flex;align-items:center;gap:5px;padding:2px 8px;border-radius:999px;
  font-size:12px;font-weight:500;background:var(--surface-2);color:var(--muted);margin:1px;
  white-space:nowrap}
.badge:before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor;opacity:.85}
.badge.approved,.badge.completed{background:var(--ok-bg);color:var(--ok)}
.badge.stale,.badge.changes_requested{background:var(--bad-bg);color:var(--bad)}
.badge.ready_for_review{background:var(--warn-bg);color:var(--warn)}
.badge.not_started{background:var(--surface-2);color:var(--muted)}
.badge.blind{background:var(--info-bg);color:var(--info)}
.badge.non_blind{background:var(--surface-2);color:var(--text)}
.btn,button{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:36px;
  padding:0 13px;border-radius:8px;border:1px solid transparent;background:var(--accent);color:#fff;
  font:inherit;font-weight:600;font-size:13px;cursor:pointer;text-decoration:none;white-space:nowrap}
.btn:hover,button:hover{background:var(--accent-2);text-decoration:none}
.btn.secondary{background:var(--surface);color:var(--text);border-color:var(--border)}
.btn.secondary:hover{background:var(--surface-2);color:var(--text)}
.btn.ghost{background:transparent;color:var(--muted)}
.btn.ghost:hover{background:var(--surface-2);color:var(--text)}
input,select{font:inherit;color:var(--text);background:var(--surface);border:1px solid var(--border);
  border-radius:8px;padding:8px 10px;min-height:36px}
input:focus,select:focus{outline:2px solid var(--accent-soft);border-color:var(--accent)}
label{display:block;font-size:12px;font-weight:500;color:var(--muted);margin-bottom:4px}
form.row{display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap;margin:10px 0}
.search-hero{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);
  padding:20px;box-shadow:var(--shadow);margin:0 0 16px}
.search-hero form{display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap}
.search-hero .grow{flex:1;min-width:220px}
.alert{padding:12px 14px;border-radius:8px;border:1px solid;margin:0 0 16px;font-size:13px}
.alert.error{background:var(--bad-bg);border-color:var(--bad);color:var(--bad)}
.alert.ok{background:var(--ok-bg);border-color:var(--ok);color:var(--ok)}
.alert.info{background:var(--info-bg);border-color:var(--info);color:var(--info)}
.empty{padding:30px 16px;text-align:center;color:var(--muted);font-size:13px}
pre{background:#0b1020;color:#dbeafe;border-radius:10px;padding:14px;overflow:auto;
  max-height:420px;white-space:pre-wrap;font:12.5px/1.55 ui-monospace,Consolas,monospace}
.pill{display:inline-block;background:var(--surface-2);border:1px solid var(--border);
  border-radius:999px;padding:2px 8px;margin:2px;font-size:12px;color:var(--muted)}
.pager{display:flex;gap:8px;align-items:center;margin:12px 0}
.timeline{display:flex;flex-direction:column;gap:2px}
.stage-row{display:flex;gap:12px;padding:12px;border-radius:8px;border:1px solid transparent}
.stage-row:hover{background:var(--surface-2)}
.stage-row .dot{width:10px;height:10px;border-radius:50%;background:var(--border);margin-top:5px;flex:none}
.stage-row.approved .dot{background:var(--ok)}
.stage-row.stale .dot,.stage-row.changes_requested .dot{background:var(--bad)}
.stage-row.ready_for_review .dot{background:var(--warn)}
.stage-row b{display:block;font-size:13px}
.split{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(260px,.9fr);gap:16px;align-items:start}
@media(max-width:1000px){.split{grid-template-columns:1fr}}
@media(max-width:900px){
  .sidebar{position:static;width:auto;height:auto;border-right:0;border-bottom:1px solid var(--border);
    padding:12px 14px;flex-direction:row;align-items:center;overflow-x:auto}
  .sidebar .brand{padding:0 10px 0 0}.nav{flex-direction:row;gap:4px}
  .sidebar .foot{display:none}.main{margin-left:0}
  .topbar{padding:0 16px}.content{padding:16px}h1{font-size:21px}
}
"""

NAV = [
    ("stories", "/", "Stories", "book"),
    ("characters", "/characters", "Characters", "users"),
    ("blind", "/blind", "Blind", "eye-off"),
]
ICONS = {
    "book": '<path d="M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2V5z"/><path d="M4 19a2 2 0 0 1 2-2h12"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "eye-off": '<path d="m3 3 18 18"/><path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/><path d="M9.9 5.2A10.9 10.9 0 0 1 12 5c7 0 10 7 10 7a17.8 17.8 0 0 1-2.1 3.2"/><path d="M6.6 6.6A17.6 17.6 0 0 0 2 12s3 7 10 7a10.9 10.9 0 0 0 5.4-1.4"/>',
}


def e(value) -> str:
    return html.escape("" if value is None else str(value))


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def ro_connect():
    path = Path(CONFIG["db"]).resolve().as_posix()
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    return con


def cli(name: str) -> str:
    return str(SRC / name)


def icon(name: str) -> str:
    return (f'<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
            f'{ICONS.get(name, "")}</svg>')


def layout(title: str, body: str, active: str = "", refresh: int = 0) -> bytes:
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    nav = "".join(
        f'<a class="{"active" if key == active else ""}" href="{href}">'
        f'{icon(ico)}<span>{label}</span></a>' for key, href, label, ico in NAV)
    body = body.replace("<table", '<div class="table-wrap"><table').replace("</table>", "</table></div>")
    doc = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>{meta}
<link rel="icon" href="data:,"><style>{CSS}</style></head><body>
<aside class="sidebar">
  <div class="brand"><span class="logo">N2A</span> Novel2Anima</div>
  <nav class="nav">{nav}</nav>
  <div class="foot">Local · read-only · stdlib</div>
</aside>
<div class="main">
  <div class="topbar"><div class="crumb">Novel2Anima <span>/</span> <b>{e(title)}</b></div>
  <span class="muted">{now()}</span></div>
  <div class="content">{body}</div>
</div>
</body></html>"""
    return doc.encode("utf-8")


def badge(text, kind=None) -> str:
    cls = re.sub(r"[^a-z_]", "", str(kind if kind is not None else text).lower())
    return f'<span class="badge {cls}">{e(text)}</span>'


def status_badges(stages) -> str:
    return " ".join(badge(st.get("status"), st.get("status")) for st in stages)


def alert(message: str, kind: str = "info") -> str:
    return f'<div class="alert {kind}" role="status">{e(message)}</div>'


def start_job(name: str, commands: list[list[str]], back: str = "/blind") -> str:
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"id": jid, "name": name, "status": "QUEUED", "output": "",
                 "started": None, "ended": None, "started_ts": None,
                 "ended_ts": None, "commands": commands, "back": back}

    def run():
        with JOB_LOCK:
            JOBS[jid].update({"status": "RUNNING", "started": now(),
                              "started_ts": time.time()})
            chunks: list[str] = []
            status = "OK"
            for cmd in commands:
                chunks.append("$ " + subprocess.list2cmdline(cmd))
                JOBS[jid]["output"] = "\n".join(chunks)
                try:
                    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                          encoding="utf-8", errors="replace")
                    chunks.append(proc.stdout or "")
                    if proc.stderr:
                        chunks.append(proc.stderr)
                    if proc.returncode != 0:
                        status = f"FAILED ({proc.returncode})"
                        break
                except Exception as exc:  # noqa: BLE001
                    chunks.append(str(exc))
                    status = "ERROR"
                    break
                JOBS[jid]["output"] = "\n".join(chunks)
            JOBS[jid].update({"status": status, "output": "\n".join(chunks),
                              "ended": now(), "ended_ts": time.time()})

    threading.Thread(target=run, daemon=True).start()
    return jid


def job_elapsed(job: dict) -> str:
    start = job.get("started_ts")
    if not start:
        return "—"
    end = job.get("ended_ts") or time.time()
    seconds = int(max(0, end - start))
    return f"{seconds}s" if seconds < 60 else f"{seconds // 60}m {seconds % 60}s"


def job_badge(status) -> str:
    text = str(status)
    kind = ("approved" if text == "OK" else
            "stale" if text.startswith("FAILED") or text in ("ERROR", "INTERRUPTED") else
            "ready_for_review" if text in ("QUEUED", "RUNNING") else "not_started")
    return badge(text, kind)


def story_summaries(force: bool = False):
    """Fast list summary: latest artifact + last decision per stage."""
    if not force and STORY_CACHE["data"] is not None and time.time() - STORY_CACHE["at"] < 20:
        return STORY_CACHE["data"]
    con = ro_connect()
    try:
        rows = con.execute("""SELECT id,title,cast_mode,current_revision,updated_at
            FROM stories ORDER BY updated_at DESC,id""").fetchall()
        latest = {}
        for a in con.execute("""SELECT a.id,a.story_id,a.stage,a.revision,
                (SELECT d.decision FROM studio_decisions d WHERE d.artifact_id=a.id
                 ORDER BY d.rowid DESC LIMIT 1) AS decision
                FROM studio_artifacts a
                WHERE a.id IN (SELECT id FROM (
                    SELECT id, ROW_NUMBER() OVER (PARTITION BY story_id,stage ORDER BY revision DESC) rn
                    FROM studio_artifacts) WHERE rn=1)"""):
            latest[(a["story_id"], a["stage"])] = a
        data = []
        for r in rows:
            stages, previous_ok = [], True
            for stage in STAGES:
                a = latest.get((r["id"], stage))
                if a is None:
                    status = "NOT_STARTED"
                elif a["decision"] == "APPROVED":
                    status = "STALE" if not previous_ok else "APPROVED"
                elif a["decision"] == "CHANGES_REQUESTED":
                    status = "CHANGES_REQUESTED"
                else:
                    status = "READY_FOR_REVIEW"
                previous_ok = previous_ok and status == "APPROVED"
                stages.append({"stage": stage, "status": status,
                               "revision": a["revision"] if a else None,
                               "artifact_id": a["id"] if a else None})
            next_stage = next((s["stage"] for s in stages if s["status"] != "APPROVED"), "COMPLETED")
            data.append({"story": dict(r), "stages": stages, "next_stage": next_stage,
                         "needs_action": next_stage != "COMPLETED"})
    finally:
        con.close()
    STORY_CACHE.update({"at": time.time(), "data": data})
    return data


def album_options():
    out = []
    for ap in sorted((ROOT / "sources").glob("*/album.json")):
        try:
            album = json.loads(ap.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        state = {}
        state_path = ap.parent / "pipeline.state.json"
        if state_path.exists():
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                state = {}
        out.append({"name": ap.parent.name, "dir": ap.parent, "mode": album.get("mode"),
                    "story_id": state.get("story_id"),
                    "character_id": album.get("character_id")})
    return out


def album_by_name(name: str):
    return next((a for a in album_options() if a["name"] == name), None)


def album_for_story(story_id: str):
    if ALBUM_CACHE["data"] is None or time.time() - ALBUM_CACHE["at"] > 5:
        data = {}
        for ap in sorted((ROOT / "sources").glob("*/album.json")):
            state_path = ap.parent / "pipeline.state.json"
            if not state_path.exists():
                continue
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
                album = json.loads(ap.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            sid = state.get("story_id")
            if sid:
                data[sid] = {"name": ap.parent.name, "dir": ap.parent,
                             "album": album, "state": state}
        ALBUM_CACHE.update({"at": time.time(), "data": data})
    return ALBUM_CACHE["data"].get(story_id)


def page_stories(qs):
    q = (qs.get("q", [""])[0] or "").strip().lower()
    mode = qs.get("mode", [""])[0] or "ALL"
    view = qs.get("view", [""])[0] or "ALL"
    page = max(1, int(qs.get("page", ["1"])[0] or 1))
    statuses = story_summaries(force=qs.get("refresh", [""])[0] == "1")
    counts = {"ALL": len(statuses), "BLIND": 0, "NON_BLIND": 0, "ACTION": 0, "DONE": 0}
    for s in statuses:
        story = s["story"]
        counts[story.get("cast_mode", "NON_BLIND")] = counts.get(story.get("cast_mode", "NON_BLIND"), 0) + 1
        if s["needs_action"]:
            counts["ACTION"] += 1
        else:
            counts["DONE"] += 1
    filtered = []
    for s in statuses:
        story = s["story"]
        if q and q not in str(story.get("title", "")).lower() and q not in str(story.get("id", "")).lower():
            continue
        if mode != "ALL" and story.get("cast_mode") != mode:
            continue
        if view == "ACTION" and not s["needs_action"]:
            continue
        if view == "DONE" and s["needs_action"]:
            continue
        filtered.append(s)
    total = len(filtered)
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, pages)
    start = (page - 1) * PAGE_SIZE
    rows = []
    for s in filtered[start:start + PAGE_SIZE]:
        story = s["story"]
        album = album_for_story(story["id"])
        album_html = (f'<a href="/album/{quote(album["name"])}">{e(album["name"])}</a>'
                      if album else '<span class="muted">—</span>')
        next_stage = s["next_stage"]
        next_kind = "approved" if next_stage == "COMPLETED" else "ready_for_review"
        rows.append(
            f'<tr><td><a href="/story/{quote(story["id"])}">{e(story["title"])}</a>'
            f'<br><small>{e(story["id"])}</small>'
            f'<br>{badge(story.get("cast_mode"))} <small>rev {e(story.get("current_revision"))}</small></td>'
            f'<td>{e(story.get("updated_at"))}</td>'
            f'<td>{status_badges(s["stages"])}</td>'
            f'<td>{badge(next_stage, next_kind)}</td><td>{album_html}</td></tr>')
    def pager():
        if pages <= 1:
            return ""
        base = {"q": q, "mode": mode, "view": view}
        links = []
        for n in range(1, pages + 1):
            if n in (1, pages) or abs(n - page) <= 2:
                links.append(f'<a class="btn {"secondary" if n == page else "ghost"}" '
                             f'href="/?{urlencode({**base, "page": n})}">{n}</a>')
            elif links and links[-1] != "...":
                links.append("...")
        return f'<div class="pager">{"".join(links)}</div>'
    body = f"""<h1>Stories</h1>
<p class="page-sub">Tình trạng pipeline của từng story · {total} story</p>
<div class="stats">
<div class="stat"><b>{counts["ALL"]}</b><span>tổng</span></div>
<div class="stat"><b>{counts["BLIND"]}</b><span>BLIND</span></div>
<div class="stat"><b>{counts["NON_BLIND"]}</b><span>NON_BLIND</span></div>
<div class="stat"><b>{counts["ACTION"]}</b><span>cần xử lý</span></div>
<div class="stat"><b>{counts["DONE"]}</b><span>hoàn tất</span></div>
</div>
<form class="row" method="get" action="/">
<div class="grow" style="flex:1;min-width:220px"><label>Tìm story</label>
<input name="q" value="{e(q)}" placeholder="title hoặc story id" style="width:100%"></div>
<div><label>Mode</label><select name="mode">
<option value="ALL"{" selected" if mode == "ALL" else ""}>Tất cả</option>
<option value="BLIND"{" selected" if mode == "BLIND" else ""}>BLIND</option>
<option value="NON_BLIND"{" selected" if mode == "NON_BLIND" else ""}>NON_BLIND</option></select></div>
<div><label>Trạng thái</label><select name="view">
<option value="ALL"{" selected" if view == "ALL" else ""}>Tất cả</option>
<option value="ACTION"{" selected" if view == "ACTION" else ""}>Cần xử lý</option>
<option value="DONE"{" selected" if view == "DONE" else ""}>Hoàn tất</option></select></div>
<div><button type="submit">Lọc</button></div>
<a class="btn ghost" href="/?refresh=1">Refresh</a>
</form>
<table class="stories"><thead><tr><th>Story</th><th>Updated</th><th>Stages</th><th>Next</th><th>Album</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5" class="empty">Không có story phù hợp.</td></tr>'}</tbody></table>
{pager()}"""
    return layout("Stories", body, active="stories")


def page_story(story_id: str):
    con = ro_connect()
    try:
        story = con.execute("SELECT * FROM stories WHERE id=?", (story_id,)).fetchone()
        if story is None:
            return layout("Not found", "<h1>Story not found</h1>", active="stories")
        story = dict(story)
        roles = con.execute("""SELECT sr.role_key, sr.role_description, sc.character_id
            FROM story_roles sr LEFT JOIN story_castings sc ON sc.story_role_id=sr.id
            AND sc.until_revision IS NULL WHERE sr.story_id=? ORDER BY sr.role_key""", (story_id,)).fetchall()
        plan = con.execute("""SELECT revision, plan_json FROM story_revisions WHERE story_id=?
            ORDER BY revision DESC LIMIT 1""", (story_id,)).fetchone()
        counts = {
            "acts": con.execute("SELECT count(*) c FROM acts WHERE story_id=?", (story_id,)).fetchone()["c"],
            "beats": con.execute("""SELECT count(*) c FROM beats b JOIN acts a ON a.id=b.act_id
                WHERE a.story_id=?""", (story_id,)).fetchone()["c"],
            "events": con.execute("""SELECT count(*) c FROM story_events e JOIN beats b ON b.id=e.beat_id
                JOIN acts a ON a.id=b.act_id WHERE a.story_id=?""", (story_id,)).fetchone()["c"],
        }
        status = n2a_studio.get_status(con, story_id)
        evidence = {}
        for st in status.get("stages", []):
            if st.get("artifact_id"):
                row = con.execute("""SELECT evidence FROM studio_decisions WHERE artifact_id=?
                    ORDER BY rowid DESC LIMIT 1""", (st["artifact_id"],)).fetchone()
                evidence[st["stage"]] = row["evidence"] if row else ""
    finally:
        con.close()
    plan_approval = {}
    plan_json = ""
    if plan:
        try:
            p = json.loads(plan["plan_json"])
            plan_approval = p.get("approval") or {}
            plan_json = json.dumps(p, ensure_ascii=False, indent=2)[:10000]
        except (ValueError, TypeError):
            pass
    album = album_for_story(story_id)
    stage_rows = "".join(
        f'<div class="stage-row {e(st.get("status", "").lower())}"><span class="dot"></span><div>'
        f'<b>{e(st["stage"])} · {e(st.get("status"))}</b>'
        f'<small>rev {e(st.get("revision"))} · {e(st.get("artifact_id"))}</small>'
        f'<div class="muted">{e(evidence.get(st["stage"], ""))}</div></div></div>'
        for st in status.get("stages", []))
    cast_cells = []
    for r in roles:
        cid = r["character_id"]
        char_html = (f'<a href="/character/{quote(cid, safe=":")}"><small>{e(cid)}</small></a>'
                     if cid else '<span class="muted">—</span>')
        cast_cells.append(f'<tr><td>{e(r["role_key"])}</td><td>{char_html}</td>'
                          f'<td>{e(r["role_description"])}</td></tr>')
    cast_rows = "".join(cast_cells)
    album_html = '<p class="muted">Chưa có album.</p>'
    export_html = ""
    if album:
        album_html = (f'<p><a href="/album/{quote(album["name"])}">{e(album["name"])}</a></p>'
                      f'<p class="muted">mode {e(album["album"].get("mode"))} · '
                      f'character {e(album["album"].get("character_id"))}</p>'
                      f'<p class="muted">board {e(album["state"].get("board_id") or "—")}</p>')
        export_root = ROOT / "exports" / album["name"]
        if export_root.exists():
            dirs = sorted(export_root.glob("r*"))
            export_html = " ".join(f'<span class="pill">{e(d.name)}</span>' for d in dirs) or "—"
    body = f"""<h1>{e(story["title"])}</h1>
<p class="page-sub">{e(story_id)} · {badge(story.get("cast_mode"))} · revision {e(story.get("current_revision"))}
 · updated {e(story.get("updated_at"))}</p>
<div class="split">
<div>
<div class="card"><h2>Stages</h2><div class="timeline">{stage_rows}</div></div>
<div class="card"><h2>Story plan</h2>
<div class="stats"><div class="stat"><b>{counts["acts"]}</b><span>acts</span></div>
<div class="stat"><b>{counts["beats"]}</b><span>beats</span></div>
<div class="stat"><b>{counts["events"]}</b><span>events</span></div>
<div class="stat"><b>{e(plan_approval.get("status"))}</b><span>approval</span></div></div>
<p class="muted">{e(plan_approval.get("evidence"))}</p>
<details><summary class="muted">Plan JSON</summary><pre>{e(plan_json)}</pre></details></div>
<div class="card"><h2>Cast</h2>
<table><thead><tr><th>Role</th><th>Character</th><th>Description</th></tr></thead>
<tbody>{cast_rows or '<tr><td colspan="3" class="empty">Chưa cast</td></tr>'}</tbody></table></div>
</div>
<div>
<div class="card"><h2>Album</h2>{album_html}</div>
<div class="card"><h2>Exports</h2>{export_html or '<p class="muted">Chưa export.</p>'}</div>
</div>
</div>
<p><a class="btn" href="/">← Stories</a></p>"""
    return layout(story["title"], body, active="stories")


def page_characters(qs):
    q = (qs.get("q", [""])[0] or "").strip()
    page = max(1, int(qs.get("page", ["1"])[0] or 1))
    rows = []
    has_next = False
    if q:
        con = ro_connect()
        try:
            like = f"%{q}%"
            prefix = f"{q}%"
            slug_q = q.replace(" ", "_")
            slug_like = f"%{slug_q}%"
            data = con.execute("""SELECT c.id,c.display_name,c.slug,c.age_status,c.identity_review,
                    u.display_name AS universe FROM characters c
                    LEFT JOIN universes u ON u.id=c.universe_id
                    WHERE c.display_name LIKE ? OR c.slug LIKE ? OR c.slug LIKE ?
                    ORDER BY CASE
                      WHEN lower(c.display_name)=lower(?) THEN 0
                      WHEN lower(c.display_name) LIKE lower(?) THEN 1
                      WHEN lower(c.slug)=lower(?) THEN 2
                      ELSE 3 END, c.display_name
                    LIMIT ? OFFSET ?""",
                (like, like, slug_like, q, prefix, slug_q,
                 PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
            has_next = len(data) > PAGE_SIZE
            for r in data[:PAGE_SIZE]:
                rows.append(
                    f'<tr><td><a href="/character/{quote(r["id"], safe=":")}">{e(r["display_name"])}</a></td>'
                    f'<td>{e(r["universe"])}</td><td><small>{e(r["slug"])}</small></td>'
                    f'<td>{e(r["age_status"])}</td><td>{badge(r["identity_review"])}</td></tr>')
        finally:
            con.close()
    def pager():
        base = {"q": q}
        prev_link = (f'<a class="btn secondary" href="/characters?{urlencode({**base, "page": page - 1})}">← Trước</a>'
                     if page > 1 else "")
        next_link = (f'<a class="btn secondary" href="/characters?{urlencode({**base, "page": page + 1})}">Sau →</a>'
                     if has_next else "")
        return f'<div class="pager">{prev_link}<span class="muted">Trang {page}</span>{next_link}</div>'
    body = f"""{alert("Nhập tên hoặc slug để tra cứu. Catalog có ~180k nhân vật.", "info")}
<div class="search-hero"><h1>Characters</h1>
<p class="page-sub">Tra cứu identity, tags, outfits</p>
<form method="get" action="/characters">
<div class="grow"><label for="q">Tìm nhân vật</label>
<input id="q" name="q" value="{e(q)}" placeholder="karin, blue archive, ..." style="width:100%"></div>
<div><button type="submit">Search</button></div></form></div>
<table><thead><tr><th>Name</th><th>Universe</th><th>Slug</th><th>Age</th><th>Review</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5" class="empty">Nhập từ khoá để tìm.</td></tr>'}</tbody></table>
{pager() if q else ''}"""
    return layout("Characters", body, active="characters")


def page_character(cid: str):
    con = ro_connect()
    try:
        r = con.execute("""SELECT c.*,u.display_name AS universe FROM characters c
            LEFT JOIN universes u ON u.id=c.universe_id WHERE c.id=?""", (cid,)).fetchone()
        if r is None:
            return layout("Not found", "<h1>Character not found</h1>", active="characters")
        tags = con.execute("""SELECT t.name, ct.tag_role FROM character_tags ct
            JOIN catalog_tags t ON t.id=ct.tag_id WHERE ct.character_id=?
            ORDER BY ct.tag_role,t.name""", (cid,)).fetchall()
        outfits = con.execute("""SELECT id,slug,name,outfit_kind,description
            FROM outfits WHERE character_id=? ORDER BY slug""", (cid,)).fetchall()
        outfit_rows = []
        for o in outfits:
            parts = con.execute("""SELECT slot,description FROM outfit_parts
                WHERE outfit_id=? ORDER BY slot""", (o["id"],)).fetchall()
            desc = "; ".join(f'{p["slot"]}: {p["description"]}' for p in parts)
            outfit_rows.append(f'<tr><td>{e(o["name"])}</td><td>{e(o["outfit_kind"])}</td>'
                               f'<td>{e(desc or o["description"])}</td></tr>')
    finally:
        con.close()
    try:
        identity = json.dumps(json.loads(r["identity_json"] or "{}"), ensure_ascii=False, indent=2)
    except ValueError:
        identity = r["identity_json"] or ""
    tag_rows = "".join(f'<tr><td>{e(t["tag_role"])}</td><td>{e(t["name"])}</td></tr>' for t in tags)
    body = f"""<h1>{e(r["display_name"])}</h1>
<p class="page-sub"><small>{e(cid)}</small> · {e(r["universe"])} · {e(r["slug"])}
 · age {e(r["age_status"])} · review {badge(r["identity_review"])}</p>
<p><a class="btn" href="/blind?create={quote(cid, safe=":")}">Create blind from this character</a>
<a class="btn secondary" href="/characters?q={quote(r["display_name"] or "")}">← Characters</a></p>
<div class="split">
<div>
<div class="card"><h2>Tags ({len(tags)})</h2>
<table><thead><tr><th>Role</th><th>Tag</th></tr></thead>
<tbody>{tag_rows or '<tr><td colspan="2" class="empty">—</td></tr>'}</tbody></table></div>
<div class="card"><h2>Outfits ({len(outfits)})</h2>
<table><thead><tr><th>Name</th><th>Kind</th><th>Description</th></tr></thead>
<tbody>{''.join(outfit_rows) or '<tr><td colspan="3" class="empty">—</td></tr>'}</tbody></table></div>
</div>
<div class="card"><h2>Identity</h2><pre>{e(identity)}</pre></div>
</div>"""
    return layout(r["display_name"], body, active="characters")


def _load_profile(path: str):
    try:
        p = Path(path)
        if not p.is_absolute():
            p = ROOT / p
        p = p.resolve()
        allowed = (ROOT / "reports", ROOT / "sources")
        if not any(p == root or root in p.parents for root in allowed):
            return None
        if p.suffix.lower() != ".json" or not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_mappings():
    path = CONFIG["blind_db"]
    if not path.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(
                "SELECT * FROM blind_bindings ORDER BY created_at DESC")]
        finally:
            con.close()
    except sqlite3.Error:
        return []


def page_album(name: str):
    target = None
    for ap in sorted((ROOT / "sources").glob("*/album.json")):
        if ap.parent.name != name:
            continue
        try:
            album = json.loads(ap.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            album = {}
        state = {}
        state_path = ap.parent / "pipeline.state.json"
        if state_path.exists():
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                state = {}
        target = {"dir": ap.parent, "album": album, "state": state}
        break
    if not target:
        return layout("Not found", "<h1>Album not found</h1>", active="stories")
    album, state = target["album"], target["state"]
    story_id = state.get("story_id")
    files = " ".join(f'<span class="pill">{e(f.name)}</span>'
                     for f in sorted(target["dir"].iterdir()) if f.is_file()) or "—"
    export_root = ROOT / "exports" / name
    exports = " ".join(f'<span class="pill">{e(d.name)}</span>'
                       for d in sorted(export_root.glob("r*"))) if export_root.exists() else ""
    story_html = (f'<a href="/story/{quote(story_id)}">{e(story_id)}</a>'
                  if story_id else '<span class="muted">—</span>')
    body = f"""<h1>{e(name)}</h1>
<p class="page-sub">Album read-only · story {story_html} · mode {badge(album.get("mode"))}</p>
<div class="split">
<div>
<div class="card"><h2>Manifest</h2><pre>{e(json.dumps(album, ensure_ascii=False, indent=2))}</pre></div>
<div class="card"><h2>Pipeline state</h2><pre>{e(json.dumps(state, ensure_ascii=False, indent=2))}</pre></div>
</div>
<div>
<div class="card"><h2>Summary</h2>
<p>Character: <small>{e(album.get("character_id"))}</small></p>
<p>Board: <small>{e(state.get("board_id") or "—")}</small></p>
<p>Files: {files}</p></div>
<div class="card"><h2>Exports</h2>{exports or '<p class="muted">Chưa export.</p>'}</div>
</div>
</div>
<p><a class="btn" href="/">← Stories</a></p>"""
    return layout(name, body, active="stories")


def blind_characters():
    con = ro_connect()
    try:
        return [dict(r) for r in con.execute("""SELECT c.id,c.display_name,c.created_at,
            (SELECT count(*) FROM character_tags ct WHERE ct.character_id=c.id) AS tag_count,
            (SELECT count(*) FROM outfits o WHERE o.character_id=c.id) AS outfit_count
            FROM characters c WHERE c.id LIKE 'character:blind:%'
            ORDER BY c.created_at DESC""")]
    finally:
        con.close()


def blind_profile_card(profile, title="Blind character"):
    pid = profile.get("blind_character_id", "")
    tags = profile.get("tags") or []
    outfits = profile.get("outfits") or []
    tag_html = " ".join(f'<span class="pill">{e(t.get("name"))}</span>' for t in tags)
    outfit_rows = "".join(
        f'<tr><td>{e(o.get("name"))}</td><td>{e(o.get("outfit_kind"))}</td>'
        f'<td>{e(", ".join(str(p.get("description", "")) for p in o.get("parts") or []))}</td></tr>'
        for o in outfits)
    return f"""<div class="card"><h2>{e(title)}</h2>
<p><b>{e(profile.get("display_name"))}</b></p>
<p><small>{e(pid)}</small></p>
<p><button type="button" class="btn" data-copy="{e(pid)}"
  onclick="navigator.clipboard.writeText(this.dataset.copy)">Copy blind id</button></p>
<p>{tag_html or '<span class="muted">Không có tag</span>'}</p>
<table><thead><tr><th>Outfit</th><th>Kind</th><th>Parts</th></tr></thead>
<tbody>{outfit_rows or '<tr><td colspan="3" class="empty">Không có outfit</td></tr>'}</tbody></table></div>"""


def blind_usage(blind_id: str) -> dict:
    con = ro_connect()
    try:
        active = [dict(r) for r in con.execute("""SELECT sr.story_id,sr.role_key
            FROM story_castings sc JOIN story_roles sr ON sr.id=sc.story_role_id
            WHERE sc.character_id=? AND sc.until_revision IS NULL""", (blind_id,))]
        historical = [dict(r) for r in con.execute("""SELECT sr.story_id,sr.role_key,sc.until_revision
            FROM story_castings sc JOIN story_roles sr ON sr.id=sc.story_role_id
            WHERE sc.character_id=? ORDER BY sc.until_revision DESC""", (blind_id,))]
    finally:
        con.close()
    albums = [a for a in album_options() if a.get("character_id") == blind_id]
    return {"active": active, "historical": historical, "albums": albums}


def page_blind(qs, error: str | None = None, form: dict | None = None):
    form = form or {}
    reveal = qs.get("reveal", [""])[0] == "1"
    create_id = qs.get("create", [""])[0]
    msg = qs.get("msg", [""])[0]
    profile = _load_profile(qs.get("profile", [""])[0]) if qs.get("profile") else None
    mappings = {m["blind_character_id"]: m for m in read_mappings()}
    rows = []
    for c in blind_characters():
        m = mappings.get(c["id"], {})
        status = m.get("status", "UNBOUND")
        real = (e(m.get("real_character_id")) if reveal
                else '<span class="muted">•••</span>')
        if not m:
            real = '<span class="muted">—</span>'
        story = m.get("story_id") or "—"
        link = f'/blind/{quote(c["id"], safe=":")}'
        rows.append(
            f'<tr><td><a href="{link}">{e(c["display_name"])}</a><br><small>{e(c["id"])}</small></td>'
            f'<td>{badge(status)}</td><td><small>{real}</small></td>'
            f'<td><small>{e(story)}</small></td>'
            f'<td><small>{c["tag_count"]} tags · {c["outfit_count"]} outfits</small></td>'
            f'<td><small>{e(c["created_at"])}</small></td>'
            f'<td><a class="btn ghost" href="{link}">View</a> '
            f'<a class="btn ghost" href="{link}#bind">Bind</a> '
            f'<form class="inline" method="post" action="/blind/delete" '
            f'onsubmit="return confirm(\'Xoá blind character này?\')">'
            f'<input type="hidden" name="blind_id" value="{e(c["id"])}">'
            f'<button class="btn ghost" type="submit">Delete</button></form></td></tr>')
    reveal_link = ('<a class="btn secondary" href="/blind">Ẩn real id</a>' if reveal
                   else '<a class="btn secondary" href="/blind?reveal=1">Reveal real id</a>')
    notes = ""
    if error:
        notes += alert(error, "error")
    elif msg:
        notes += alert(msg, "ok")
    body = f"""{notes}<h1>Blind</h1>
<p class="page-sub">Quản lý blind character · tạo · xem · bind · xoá</p>
{blind_profile_card(profile, "Đã tạo blind character") if profile else ''}
<div class="card"><h2>Tạo blind character</h2>
<form method="post" action="/blind/create">
<div class="row"><div style="flex:1"><label for="character_id">Real character id</label>
<input id="character_id" name="character_id" required style="width:100%"
  value="{e(form.get("character_id") or create_id)}" autocomplete="off" spellcheck="false"
  placeholder="character:storyaura_danbooru_csv:..."></div>
<div style="flex:1"><label for="out">Out file</label>
<input id="out" name="out" value="{e(form.get("out", "reports/blind_profile.json"))}" style="width:100%"></div>
<div><button type="submit">Create</button></div></div></form></div>
<div class="card"><h2>Blind characters ({len(rows)})</h2><p>{reveal_link}</p>
<table><thead><tr><th>Blind</th><th>Status</th><th>Real id</th><th>Story</th>
<th>Tags/Outfits</th><th>Created</th><th></th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="7" class="empty">Chưa có blind character.</td></tr>'}</tbody></table></div>"""
    return layout("Blind", body, active="blind")


def page_blind_character(blind_id: str, qs, error: str | None = None):
    reveal = qs.get("reveal", [""])[0] == "1"
    con = ro_connect()
    try:
        c = con.execute("SELECT * FROM characters WHERE id=?", (blind_id,)).fetchone()
        if c is None:
            return page_blind({}, error=f"Blind character not found: {blind_id}")
        tags = con.execute("""SELECT t.name, ct.tag_role FROM character_tags ct
            JOIN catalog_tags t ON t.id=ct.tag_id WHERE ct.character_id=?
            ORDER BY ct.tag_role,t.name""", (blind_id,)).fetchall()
        outfits = con.execute("SELECT id,slug,name,outfit_kind FROM outfits "
                              "WHERE character_id=? ORDER BY slug", (blind_id,)).fetchall()
        outfit_list = []
        for o in outfits:
            parts = con.execute("SELECT slot,description FROM outfit_parts "
                                "WHERE outfit_id=? ORDER BY slot", (o["id"],)).fetchall()
            outfit_list.append({"name": o["name"], "outfit_kind": o["outfit_kind"],
                                "parts": [dict(p) for p in parts]})
        mapping = next((m for m in read_mappings()
                        if m["blind_character_id"] == blind_id), None)
    finally:
        con.close()
    profile = {"blind_character_id": blind_id, "display_name": c["display_name"],
               "tags": [dict(t) for t in tags], "outfits": outfit_list}
    status = mapping.get("status") if mapping else "UNBOUND"
    real = (e(mapping.get("real_character_id")) if mapping and reveal
            else '<span class="muted">•••</span>' if mapping else '<span class="muted">—</span>')
    usage = blind_usage(blind_id)
    needs_album = not usage["active"]
    albums = "".join(
        f'<option value="{e(a["name"])}">{e(a["name"])} · {e(a["mode"] or "")}'
        + (f' · {e(a["story_id"])}' if a.get("story_id") else "")
        + '</option>'
        for a in album_options())
    active_html = ", ".join(f'{e(c["story_id"])}/{e(c["role_key"])}' for c in usage["active"]) or "—"
    album_use = ", ".join(e(a["name"]) for a in usage["albums"]) or "—"
    detail_link = f'/blind/{quote(blind_id, safe=":")}'
    prefill_story = qs.get("story", [""])[0]
    prefill_role = qs.get("role", [""])[0] or "LEAD"
    hist_rows = "".join(
        f'<tr><td><small>{e(h["story_id"])}</small></td><td>{e(h["role_key"])}</td>'
        f'<td>rev {e(h["until_revision"])}</td>'
        f'<td><a class="btn ghost" href="{detail_link}?story={quote(h["story_id"])}'
        f'&role={quote(h["role_key"])}">Dùng</a></td></tr>'
        for h in usage["historical"])
    usage_html = f"""<div class="card"><h2>Sử dụng hiện tại</h2>
<p>Active castings: <small>{active_html}</small></p>
<p>Historical castings: <small>{len(usage["historical"])}</small></p>
<p>Album dùng blind id: <small>{album_use}</small></p>
{f'<table><thead><tr><th>Story</th><th>Role</th><th>Đến rev</th><th></th></tr></thead><tbody>{hist_rows}</tbody></table>' if hist_rows else ''}
{f'<div class="alert info">Blind chưa có active casting. Chọn album, hoặc bấm Dùng ở historical casting / nhập story id để bind.</div>' if needs_album else ''}</div>"""
    note = alert(error, "error") if error else ""
    bind_form = f"""<form method="post" action="/blind/bind"
  onsubmit="return this.querySelector('[name=keep]').checked || confirm('Bind sẽ xoá blind row. Tiếp tục?')">
<input type="hidden" name="blind_id" value="{e(blind_id)}">
<div class="row">
<div style="flex:1"><label for="album">Album (khuyến nghị)</label>
<select id="album" name="album"><option value="">— không chọn —</option>{albums}</select></div>
<div style="flex:1"><label for="story_id">hoặc Story id</label>
<input id="story_id" name="story_id" value="{e(prefill_story)}" style="width:100%"
  autocomplete="off" placeholder="story_..."></div>
<div style="width:120px"><label for="role_key">Role</label>
<input id="role_key" name="role_key" value="{e(prefill_role)}" style="width:100%"></div>
</div>
<div class="row"><label><input type="checkbox" name="keep" value="1" checked> keep-blind (giữ row)</label>
<label><input type="checkbox" name="recompile" value="1"> recompile</label>
<label><input type="checkbox" name="export" value="1"> export</label>
<label><input type="checkbox" name="no_approve" value="1" checked> no-approve</label>
<button type="submit">Bind</button></div></form>
<p class="muted">Blind chưa có active casting bắt buộc chọn album hoặc story id + role. Bind nhanh không recompile/export.</p>"""
    body = f"""{note}<h1>{e(c["display_name"])}</h1>
<p class="page-sub"><small>{e(blind_id)}</small> · {badge(status)} · real {real}</p>
<div class="split">
<div>{blind_profile_card(profile, "Profile")}{usage_html}
<div class="card" id="bind"><h2>Bind lại real character</h2>{bind_form}</div></div>
<div>
<div class="card"><h2>Xoá</h2>
<p class="muted">Chỉ xoá khi blind không còn active casting, hoặc đã có mapping để redirect castings sang real.</p>
<form method="post" action="/blind/delete" onsubmit="return confirm('Xoá blind character này?')">
<input type="hidden" name="blind_id" value="{e(blind_id)}">
<button class="btn" type="submit" style="background:var(--bad)">Delete blind character</button></form></div>
<div class="card"><h2>Mapping</h2>
<p>Status: {badge(status)}</p><p>Real: {real}</p>
<p>Story: <small>{e(mapping.get("story_id") if mapping else "—")}</small></p></div>
</div>
</div>
<p><a class="btn" href="/blind">← Blind</a></p>"""
    return layout(c["display_name"], body, active="blind")


def job_result(job: dict) -> str:
    output = job.get("output") or ""
    status = str(job.get("status", ""))
    if status in ("QUEUED", "RUNNING"):
        return alert("Đang chạy… trang sẽ tự cập nhật.", "info")
    if status == "OK":
        data = None
        try:
            data = json.loads(output[output.index("{"):])
        except (ValueError, TypeError):
            data = None
        if isinstance(data, dict) and str(data.get("status", "")).startswith("BOUND"):
            castings = ", ".join(f'{c.get("story_id")}/{c.get("role_key")}'
                                 for c in data.get("castings") or []) or "—"
            albums = ", ".join(data.get("albums") or []) or "—"
            kept = "giữ blind row" if data.get("kept_blind_character") else "đã xoá blind row"
            steps = data.get("steps") or []
            failed = data.get("failed_steps") or [s for s in steps if s.get("exit") != 0]
            step_html = ""
            if steps:
                step_html = "<p>Steps: " + " · ".join(
                    f'{e(s.get("step"))} ({e(s.get("exit"))})' for s in steps) + "</p>"
            summary = (f"<p>Castings: <small>{e(castings)}</small></p>"
                       f"<p>Albums: <small>{e(albums)}</small></p>"
                       f"<p>{e(kept)}</p>{step_html}")
            if failed:
                detail = "; ".join(
                    f'{s.get("step")}: {str(s.get("output", "")).strip()[:400]}'
                    for s in failed)
                low = detail.lower()
                hint = ""
                if "casting_mismatch" in low:
                    hint = ("Visual Bible/album đang trỏ character khác. "
                            "Chạy repair hoặc bind đúng story của album.")
                elif "waiting_for_story_approval" in low:
                    hint = "Story chưa duyệt STORY. Duyệt story trước rồi bind."
                elif "prompts_approval" in low:
                    hint = "Prompts chưa duyệt. Bỏ export hoặc chọn no-approve."
                return (alert("Bind đã đổi casting nhưng recompile/export lỗi.", "error")
                        + f"<p>{e(detail)}</p>"
                        + (f'<p class="muted">{e(hint)}</p>' if hint else "")
                        + summary)
            return (alert("Bind thành công.", "ok") + summary)
        return alert("Job hoàn tất.", "ok")
    if status.startswith("FAILED") or status in ("ERROR", "INTERRUPTED"):
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        reason = ""
        for line in reversed(lines):
            low = line.lower()
            if "error:" in low or "failed:" in low:
                reason = line
                break
        if not reason and lines:
            reason = lines[-1]
        low = (reason + " " + output).lower()
        hint = ""
        if "no story casting" in low:
            hint = "Blind không có active casting. Chọn album để bind vào story."
        elif "waiting_for_story_approval" in low:
            hint = "Story chưa duyệt STORY. Duyệt story trước rồi bind."
        elif "prompts_approval" in low:
            hint = "Prompts chưa duyệt. Bỏ export hoặc chọn no-approve."
        elif "stale_story_revision" in low:
            hint = "Revision lệch; chạy lại pipeline hoặc repair."
        elif "not found" in low:
            hint = "Không tìm thấy blind/album."
        return (alert(f"Thất bại: {reason[:600]}", "error")
                + (f'<p class="muted">{e(hint)}</p>' if hint else ""))
    return alert(f"Trạng thái: {status}", "info")


def page_job(jid: str):
    job = JOBS.get(jid)
    if not job:
        return layout("Not found", "<h1>Job not found</h1>", active="blind")
    running = job["status"] in ("QUEUED", "RUNNING")
    body = f"""<h1>{e(job["name"])}</h1>
<p class="page-sub">{job_badge(job["status"])} · {e(job.get("started") or "—")} → {e(job.get("ended") or "…")}
 · {job_elapsed(job)}</p>
{job_result(job)}
<details><summary class="muted">Raw log</summary><pre>{e(job.get("output") or "…")}</pre></details>
<p><a class="btn" href="{e(job.get("back") or "/blind")}">← Quay lại blind</a>
<a class="btn secondary" href="/blind">Blind</a></p>"""
    return layout(f"Job {jid}", body, active="blind", refresh=2 if running else 0)

class Handler(BaseHTTPRequestHandler):
    server_version = "N2AGUI/3.0"

    def log_message(self, fmt, *args):
        return

    def send_bytes(self, data: bytes, status: int = 200, content_type="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location: str):
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)
        try:
            if path == "/":
                return self.send_bytes(page_stories(qs))
            if path == "/characters":
                return self.send_bytes(page_characters(qs))
            if path.startswith("/character/"):
                return self.send_bytes(page_character(unquote(path.split("/", 2)[2])))
            if path.startswith("/album/"):
                return self.send_bytes(page_album(unquote(path.split("/", 2)[2])))
            if path == "/blind":
                return self.send_bytes(page_blind(qs))
            if path.startswith("/blind/"):
                return self.send_bytes(page_blind_character(
                    unquote(path.split("/", 2)[2]), qs))
            if path.startswith("/job/"):
                return self.send_bytes(page_job(unquote(path.split("/", 2)[2])))
            if path.startswith("/story/"):
                return self.send_bytes(page_story(unquote(path.split("/", 2)[2])))
            return self.send_bytes(layout("Not found", "<h1>404</h1>"), status=404)
        except Exception as exc:  # noqa: BLE001
            return self.send_bytes(layout("Error", f"<h1>Error</h1><pre>{e(exc)}</pre>"), status=500)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8", "replace")
        form = {k: v[0] if v else "" for k, v in parse_qs(body).items()}
        try:
            path = urlparse(self.path).path
            if path == "/blind/create":
                return self.handle_blind_create(form)
            if path == "/blind/bind":
                return self.handle_blind_bind(form)
            if path == "/blind/delete":
                return self.handle_blind_delete(form)
            return self.send_bytes(layout("Not found", "<h1>404</h1>"), status=404)
        except Exception as exc:  # noqa: BLE001
            return self.send_bytes(layout("Error", f"<h1>Error</h1><pre>{e(exc)}</pre>"), status=500)

    def handle_blind_create(self, form):
        character_id = form.get("character_id", "").strip()
        out = form.get("out", "reports/blind_profile.json").strip() or "reports/blind_profile.json"
        if not character_id:
            return self.send_bytes(page_blind({}, error="Thiếu character id.", form=form))
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = ROOT / out_path
        cmd = [sys.executable, cli("n2a_blind.py"), "--db", str(CONFIG["db"]), "create",
               "--character-id", character_id, "--out", str(out_path)]
        try:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=120)
        except Exception as exc:  # noqa: BLE001
            return self.send_bytes(page_blind({}, error=str(exc), form=form))
        if proc.returncode != 0:
            message = (proc.stdout or "") + (proc.stderr or "")
            return self.send_bytes(page_blind({}, error=message[-2000:], form=form))
        return self.redirect(f"/blind?{urlencode({'profile': str(out_path.resolve())})}")

    def handle_blind_bind(self, form):
        blind_id = form.get("blind_id", "").strip()
        if not blind_id:
            return self.send_bytes(page_blind({}, error="Thiếu blind id.", form=form))
        con = ro_connect()
        try:
            exists = con.execute("SELECT 1 FROM characters WHERE id=?", (blind_id,)).fetchone()
        finally:
            con.close()
        if not exists:
            return self.send_bytes(page_blind({}, error=f"Blind character not found: {blind_id}"))
        usage = blind_usage(blind_id)
        album = form.get("album", "").strip()
        story_id = form.get("story_id", "").strip()
        role_key = form.get("role_key", "").strip() or "LEAD"
        if not album and not story_id and not usage["active"]:
            return self.send_bytes(page_blind_character(
                blind_id, {}, error="Chọn album hoặc nhập story id + role để bind."))
        cmd = [sys.executable, cli("n2a_blind.py"), "--db", str(CONFIG["db"]),
               "bind", "--blind-character-id", blind_id]
        if story_id:
            cmd += ["--story-id", story_id, "--role-key", role_key]
        if album:
            target = album_by_name(album)
            if target is None:
                return self.send_bytes(page_blind_character(
                    blind_id, {}, error=f"Album not found: {album}"))
            if not target.get("story_id"):
                return self.send_bytes(page_blind_character(
                    blind_id, {}, error="Album chưa có story_id trong pipeline.state.json."))
            cmd += ["--album", str(target["dir"])]
        if form.get("keep") == "1":
            cmd.append("--keep-blind")
        if form.get("recompile") == "1":
            cmd.append("--recompile")
        if form.get("export") == "1":
            cmd.append("--export")
        if form.get("no_approve") == "1":
            cmd.append("--no-approve")
        jid = start_job(f"bind {blind_id}", [cmd],
                        back=f'/blind/{quote(blind_id, safe=":")}')
        return self.redirect(f"/job/{jid}")

    def handle_blind_delete(self, form):
        blind_id = form.get("blind_id", "").strip()
        if not blind_id:
            return self.send_bytes(page_blind({}, error="Thiếu blind id.", form=form))
        cmd = [sys.executable, cli("n2a_blind.py"), "--db", str(CONFIG["db"]),
               "delete", "--blind-character-id", blind_id]
        try:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=60)
        except Exception as exc:  # noqa: BLE001
            return self.send_bytes(page_blind_character(blind_id, {}, error=str(exc)))
        if proc.returncode != 0:
            message = (proc.stdout or "") + (proc.stderr or "")
            return self.send_bytes(page_blind_character(blind_id, {}, error=message[-1600:]))
        return self.redirect(f"/blind?{urlencode({'msg': 'Đã xoá blind character.'})}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Novel2Anima GUI (stories, characters, blind)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args(argv)
    CONFIG.update({"db": args.db, "port": args.port})
    url = f"http://127.0.0.1:{args.port}/"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Novel2Anima GUI: {url}")
    print("Ctrl+C to stop")
    if not args.no_browser:
        import threading
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())