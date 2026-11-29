"""Listening comparison on the original three local reference tracks."""

from pathlib import Path

import streamlit as st

from audio_io import validate_audio
from recommendation import transition_analysis
from song_analysis import AnalysisSettings, analyze_song
from transition_planner import MixSettings, plan_transitions
from web_preview import render_preview


@st.cache_data(show_spinner=False)
def compare_reference_tracks(files):
    catalog = {Path(path).stem: validate_audio(path) for path, _, _ in files}
    old = {k: analyze_song(k, song, AnalysisSettings(0.1)) for k, song in catalog.items()}
    new = transition_analysis(catalog, {})
    settings = MixSettings(10, adaptive=True)
    return catalog, plan_transitions(list(catalog), old, settings), plan_transitions(list(catalog), new, settings)


def render_demo():
    st.title("음량 분석 전후 비교")
    st.caption("song1 → song2 → song3 · 두 방식 모두 추천 상한 10초")
    folder = Path(__file__).parent / "data" / "songs"
    try:
        files = []
        for name in ("song1.mp3", "song2.mp3", "song3.mp3"):
            path = folder / name
            stat = path.stat()
            files.append((str(path), stat.st_size, stat.st_mtime_ns))
        with st.spinner("원본 세 곡의 전환을 비교하고 있습니다…"):
            catalog, old, new = compare_reference_tracks(tuple(files))
    except (ValueError, OSError) as error:
        st.error(f"비교 음원을 준비하지 못했습니다. {error}")
        return
    idx = st.radio("들을 전환", [0, 1], format_func=lambda i: f"song{i+1} → song{i+2}", horizontal=True)
    a, b = old.transitions[idx], new.transitions[idx]
    st.write(f"이전 추천 **{a.seconds:g}초** · A 파트 추천 **{b.seconds:g}초** · 변화 **{b.seconds-a.seconds:+.1f}초**")
    st.caption("아래 A/B 버튼을 누르면 같은 원본 구간의 시작점부터 들을 수 있습니다.")
    render_preview(new, catalog, comparison=dict(pair=(a.outgoing, a.incoming), fixed=a.seconds,
                   recommended=b.seconds, labels=["A · 이전 추천", "B · A 파트 추천"]))
