import json
from html import escape
from dataclasses import asdict
from pathlib import Path

import streamlit as st
from streamlit import runtime

from song_order import UploadedSong
from transition_planner import TransitionPlan


def render_preview(plan: TransitionPlan, catalog: dict[str, UploadedSong], *, howler: bool = False,
                   comparison: dict | None = None) -> None:
    media = runtime.get_instance().media_file_mgr
    tracks = {}
    for song_id in plan.order:
        song = catalog[song_id]
        mime = "audio/mpeg" if Path(song["path"]).suffix.lower() == ".mp3" else "audio/wav"
        url = media.add(str(song["path"]), mime, f"web-preview-{song_id}")
        prefix = st.get_option("server.baseUrlPath").strip("/")
        base = f"/{prefix}" if prefix else ""
        cover = song.get("cover")
        art = base + media.add(cover, "image/jpeg", f"cover-{song_id}") if cover else ""
        tracks[song_id] = {"name": song.get("title") or Path(song["name"]).stem,
                           "url": base + url, "cover": art, "duration": song["duration"]}
    payload = json.dumps({"plan": asdict(plan), "tracks": tracks}).replace("<", r"\u003c")
    poc = Path(__file__).parent / "poc"
    if howler:
        script = (poc / "howler/howler.core.min.js").read_text() + "\n" + (poc / "howler/playlist.js").read_text()
    else:
        script = (poc / "web_audio/player.js").read_text()
    script = (poc / "web_audio/transport.js").read_text() + "\n" + script
    compare_controls = ""
    if comparison:
        fixed, recommended = comparison["fixed"], comparison["recommended"]
        labels = comparison.get("labels", ["A · 고정", "B · 추천"])
        first = f'{escape(labels[0])} {fixed:g}초' if fixed is not None else 'A · 길이 초과'
        adjusted = (f'<button id="ab-c" type="button">C · 직접 조정 {comparison["adjusted"]:g}초</button>'
                    if "adjusted" in comparison else "")
        compare_controls = f"""<div><button id="ab-a" type="button" {'disabled' if fixed is None else ''}>{first}</button>
<button id="ab-b" type="button">{escape(labels[1])} {recommended:g}초</button>{adjusted}
<button id="ab-stop" type="button" disabled>비교 정지</button></div><small id="ab-status" aria-live="polite">같은 전환 구간부터 비교 재생</small>"""
        script += "\n;(() => {\nconst comparison = " + json.dumps(comparison).replace("<", r"\u003c") + ";\n"
        script += (poc / "web_audio/compare.js").read_text() + "\n})();"
    st.iframe(f"""<!doctype html><html lang="ko"><meta charset="utf-8">
<style>*{{box-sizing:border-box}}body{{font:16px system-ui;margin:0;color:#fff}}
form{{background:#17332f;border-radius:14px;padding:16px;display:grid;gap:8px}}
strong,small{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
#progress{{width:100%;margin:0;min-height:24px;accent-color:#87dfbd;cursor:pointer}}button{{font:inherit;padding:5px 14px;border-radius:16px;border:0}}
small,time{{color:#cdf1e6}}time{{font-variant-numeric:tabular-nums}}
form{{text-align:center;padding:20px;gap:10px;background:linear-gradient(145deg,#213c44,#0c2224)}}
#cover{{display:grid;place-items:center;margin:auto;width:min(60vw,210px);aspect-ratio:1;border-radius:14px;
background:linear-gradient(140deg,hsl(var(--h,170) 44% 48%),hsl(var(--h,170) 48% 18%));overflow:hidden;font-size:56px}}
#cover>*{{grid-area:1/1}}#art{{width:100%;height:100%;object-fit:cover}}#title{{font-size:clamp(24px,5vw,34px)}}
.transport{{display:flex;justify-content:center;align-items:center;gap:10px}}button{{cursor:pointer;min-height:38px}}
#play,#pause{{background:#a4e4c7;color:#103a32;min-width:100px;font-weight:700}}#play:disabled,#play:not(:disabled)+#pause{{display:none}}
</style>
<form id="controls"><fieldset id="settings" hidden></fieldset>
<div id="cover"><span id="initial" aria-hidden="true">♪</span><img id="art" alt="앨범 커버" hidden></div>
<strong id="title"></strong><small id="next"></small>
<input id="progress" type="range" min="0" max="1" step="0.0001" value="0" aria-label="현재 곡 재생 위치" title="클릭·드래그로 이동, 휠·방향키로 5초 이동">
<time id="clock">0:00</time><div class="transport"><button id="prev-track" type="button" aria-label="이전 곡">⏮</button><button id="play">▶ 재생</button>
<button type="button" id="pause" disabled>일시정지</button>
<button id="next-track" type="button" aria-label="다음 곡">⏭</button></div>
<div><button type="button" id="stop" disabled>정지</button></div>
<output id="status" aria-live="polite">재생 준비</output>{compare_controls}</form>
<script type="application/json" id="preview-data">{payload}</script><script>{script}</script></html>""",
              height=585 if comparison else 510, alt="플레이리스트 재생")
