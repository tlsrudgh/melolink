import hashlib
from dataclasses import replace
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from web_preview import render_preview
from audio_io import save_uploaded_audio
from mix_engine import FFmpegMixEngine
from recommendation import recommend_uploaded_songs, recommendation_provider, transition_analysis
from song_analysis import AnalysisCache, AnalysisSettings, SongAnalysis
from transition_planner import MixSettings, plan_transitions
from song_order import (
    UploadedSong,
    optimizer_provider,
    validate_song_order,
)


def set_song_order(order: list[str]) -> None:
    if order != st.session_state.get("song_order", []):
        st.session_state.song_order = order
        st.session_state.mix_settings = None


def move_song(song_id: str, offset: int) -> None:
    order = list(st.session_state.song_order)
    if song_id not in order:
        return
    index = order.index(song_id)
    target = index + offset
    if 0 <= target < len(order):
        order[index], order[target] = order[target], order[index]
        set_song_order(order)


def apply_recommendation(
    propose_order: Callable[[], Sequence[str]],
    songs_by_id: dict[str, UploadedSong],
) -> bool:
    try:
        proposed_order = propose_order()
    except Exception as error:
        st.error(f"곡 순서를 가져오지 못했습니다. {error}")
        return False
    try:
        set_song_order(validate_song_order(proposed_order, songs_by_id))
    except ValueError as error:
        st.error(f"곡 순서를 반영하지 못했습니다. {error}")
        return False
    return True


st.set_page_config(page_title="MeloLink", page_icon="🎵")
if st.query_params.get("compare") == "rms":
    from rms_demo import render_demo
    render_demo()
    st.markdown("[MeloLink로 돌아가기](./)")
    st.stop()
st.title("MeloLink")
st.html("""<style>
.st-key-main_nav [role="tablist"] {width:100%}
.st-key-main_nav [role="tab"]:nth-of-type(2) {margin-left:auto}
</style>""")
with st.container(key="main_nav"):
    library, player, preferences = st.tabs(["업로드 · 곡 순서", "스트리밍", "설정"])

if "work_dir" not in st.session_state:
    st.session_state.work_dir = TemporaryDirectory(prefix="melolink-")
    st.session_state.upload_cache = {}
    st.session_state.mix_settings = None

if "analysis_cache" not in st.session_state:
    st.session_state.analysis_cache = AnalysisCache()

work_dir = Path(st.session_state.work_dir.name)
upload_cache = st.session_state.upload_cache
with library:
    st.subheader("음악 업로드")
    uploaded_files = st.file_uploader(
        "음악 파일",
        type=["mp3", "wav"],
        accept_multiple_files=True,
        help="업로드 후 아래의 위로·아래로 버튼으로 연결 순서를 바꿀 수 있습니다.",
    )

songs_by_id: dict[str, UploadedSong] = {}
content_keys: dict[str, tuple[str, bytes]] = {}
for uploaded_file in uploaded_files:
    name = Path(uploaded_file.name).name
    key = (Path(name).suffix.lower(), hashlib.sha256(uploaded_file.getbuffer()).digest())

    if key in upload_cache and not Path(upload_cache[key]["path"]).is_file():
        del upload_cache[key]

    try:
        if key not in upload_cache:
            upload_cache[key] = save_uploaded_audio(uploaded_file, str(work_dir / "uploads"))
        songs_by_id[uploaded_file.file_id] = {**upload_cache[key], "name": name}
        content_keys[uploaded_file.file_id] = key
    except FileNotFoundError as error:
        if error.filename == "ffprobe":
            st.error("ffprobe를 찾을 수 없습니다. FFmpeg가 설치되어 있고 실행 경로에 있는지 확인하세요.")
            break
        st.error(f"{name} 파일을 검사하는 중 필요한 파일을 찾지 못했습니다.")
    except ValueError:
        st.error(f"{name} 파일을 읽을 수 없습니다. 재생 가능한 MP3 또는 WAV 파일을 올려 주세요.")
    except OSError as error:
        st.error(f"{name} 파일을 저장하거나 검사하지 못했습니다. {error.strerror or error}")

previous_order = st.session_state.get("song_order", [])
upload_ids = {uploaded_file.file_id for uploaded_file in uploaded_files}
order = [file_id for file_id in previous_order if file_id in songs_by_id]
order.extend(file_id for file_id in songs_by_id if file_id not in previous_order)
if upload_ids != st.session_state.get("upload_ids", set()):
    st.session_state.mix_settings = None
set_song_order(order)
st.session_state.upload_ids = upload_ids

can_mix_uploads = len(songs_by_id) >= 2 and len(songs_by_id) == len(uploaded_files)
with preferences.expander("음악 분석 설정"):
    st.markdown("[실제 음악 3곡 · 이전 추천과 A 파트 추천 비교](?compare=rms)")
    use_rms = st.checkbox("믹스 생성 시 구간별 RMS 분석")
    window_seconds = st.selectbox("RMS 분석 구간(초)", (1, 5, 10), index=1)
analysis_settings = AnalysisSettings(window_seconds)


def playlist_analysis(order: list[str], *, include_rms: bool) -> dict[str, SongAnalysis]:
    return {
        song_id: st.session_state.analysis_cache.get(
            song_id, songs_by_id[song_id], content_keys[song_id], analysis_settings,
            analyze=include_rms,
        )
        for song_id in order
    }


def catalog_in_playback_order() -> dict[str, UploadedSong]:
    return {song_id: songs_by_id[song_id].copy() for song_id in order}


def recommended_order() -> Sequence[str]:
    if recommendation_provider is not None:
        return recommendation_provider(playlist_analysis(order, include_rms=True))
    catalog = catalog_in_playback_order()
    if optimizer_provider is not None:
        return optimizer_provider(catalog)
    return recommend_uploaded_songs(catalog, st.session_state.setdefault("part_a_cache", {}))


with library:
    if songs_by_id:
        st.subheader("내 플레이리스트")
        if st.button("자동 추천 순서 적용", disabled=not can_mix_uploads):
            with st.spinner("곡의 시작과 끝을 비교하고 있습니다…"):
                if apply_recommendation(recommended_order, songs_by_id):
                    st.success("자동 추천 순서를 적용했습니다.")
        order = st.session_state.get("song_order", [])

    songs = [songs_by_id[file_id] for file_id in order]
    if songs:
        for index, (file_id, song) in enumerate(zip(order, songs)):
            details, up, down = st.columns([5, 1, 1])
            details.text(f'{index + 1}. {song["name"]} ({song["duration"]:.2f}초)')
            up.button(
                "위로", key=f"up_{file_id}", disabled=index == 0,
                on_click=move_song, args=(file_id, -1),
            )
            down.button(
                "아래로", key=f"down_{file_id}", disabled=index == len(order) - 1,
                on_click=move_song, args=(file_id, 1),
            )

preferences.subheader("크로스페이드")
adaptive = preferences.checkbox("곡별 크로스페이드 길이 추천", help="전환마다 고정 길이와 추천 길이를 비교하고 적용할 수 있습니다.")
fade = preferences.slider("추천 길이 상한(초)" if adaptive else "크로스페이드 길이(초)", 0.1, 30.0, 15.0 if adaptive else 5.0, 0.1)
short_tracks = [song["name"] for song in songs if not adaptive and song["duration"] <= fade]
if len(songs) < 2:
    player.info("업로드 화면에서 음악 파일을 두 곡 이상 추가하세요.")
elif short_tracks:
    player.warning("설정 화면에서 크로스페이드 길이를 각 곡의 재생 시간보다 짧게 설정하세요. "
               + ", ".join(short_tracks))

preview_plan = None
comparison = None
if can_mix_uploads and not short_tracks:
    try:
        with preferences:
            if adaptive:
                with st.spinner("전환 구간의 음량과 무음을 분석하고 있습니다…"):
                    edges = transition_analysis(songs_by_id, st.session_state.setdefault("part_a_cache", {}))
                    preview_plan = plan_transitions(order, edges, MixSettings(fade, adaptive=True))
                st.subheader("전환 A/B 비교")
                fixed = st.slider("A · 비교할 고정 길이(초)", 0.1, 30.0, 5.0, 0.1)
                transitions = preview_plan.transitions
                def pair_name(i):
                    edge = transitions[i]
                    return f'{i + 1}. {songs_by_id[edge.outgoing]["name"]} → {songs_by_id[edge.incoming]["name"]}'
                idx = st.selectbox("비교할 전환", range(len(transitions)), format_func=pair_name)
                choices = st.session_state.setdefault("edge_choices", {})
                drafts = st.session_state.setdefault("edge_drafts", {})
                applied = st.session_state.setdefault("edge_adjustments", {})
                selected_edges = []
                for i, edge in enumerate(transitions):
                    pair = (edge.outgoing, edge.incoming)
                    valid = fixed < min(songs_by_id[k]["duration"] for k in pair)
                    if i == idx:
                        limit = min(30.0, *(songs_by_id[k]["duration"] / 2 for k in pair))
                        draft = st.number_input(f"이 전환의 조정 길이(초) · 원래 추천 {edge.seconds:g}초",
                            min_value=min(0.1, limit), max_value=limit, step=0.1, format="%.3f",
                            value=drafts.get(pair, edge.seconds), key=f"draft_{pair[0]}_{pair[1]}")
                        drafts[pair] = draft
                        modes = ["추천", "고정", "조정"] if valid else ["추천", "조정"]
                        if not valid:
                            st.info("고정 길이를 두 곡보다 짧게 줄이면 A도 들을 수 있어요.")
                        previous = choices.get(pair)
                        choices[pair] = st.radio("이 전환에 실제 적용", modes,
                            index=modes.index(choices[pair]) if choices.get(pair) in modes else 0,
                            horizontal=True, key=f"edge_mode_{pair[0]}_{pair[1]}")
                        if choices[pair] == "조정":
                            if previous != "조정" or pair not in applied:
                                applied[pair] = draft
                            elif draft != applied[pair] and st.button("새 조정값 적용", key=f"apply_{pair}"):
                                applied[pair] = draft
                        comparison = dict(pair=pair, fixed=fixed if valid else None,
                                          recommended=edge.seconds, adjusted=draft)
                    lengths = {"추천": edge.seconds}
                    if valid:
                        lengths["고정"] = fixed
                    if pair in applied:
                        lengths["조정"] = applied[pair]
                    mode = choices.get(pair, "추천")
                    if mode not in lengths:
                        mode = "추천"
                    selected_edges.append(replace(edge, seconds=lengths[mode]))
                    st.caption(f'{pair_name(i)} · {mode} {lengths[mode]:.2f}초 적용')
                preview_plan = replace(preview_plan, transitions=tuple(selected_edges))
            else:
                preview_plan = plan_transitions(order, playlist_analysis(order, include_rms=False), MixSettings(fade))

    except (ValueError, OSError) as error:
        player.error(f"전환 계획을 만들지 못했습니다. {error}")
if preview_plan is not None:
    howler = preferences.checkbox("Howler 재생 테스트", value=False)
    with player:
        st.subheader("지금 재생")
        render_preview(preview_plan, songs_by_id, howler=howler, comparison=comparison)

settings = (tuple(song["path"] for song in songs), fade, adaptive,
            tuple(e.seconds for e in preview_plan.transitions) if preview_plan else ())
output = work_dir / "melolink_mix.wav"
export = preferences.expander("WAV 파일로 내보내기")
if export.button(
    "믹스 만들기",
    disabled=preview_plan is None,
):
    pending = work_dir / "pending.wav"
    try:
        with st.spinner("곡을 연결하는 중입니다…"):
            try:
                analysis = playlist_analysis(order, include_rms=use_rms and not adaptive)
            except (ValueError, OSError) as error:
                st.warning(f"RMS 분석에 실패하여 재생 시간으로 전환을 계획합니다. {error}")
                analysis = playlist_analysis(order, include_rms=False)
            plan = preview_plan if adaptive else plan_transitions(order, analysis, MixSettings(fade))
            FFmpegMixEngine().render(plan, songs_by_id, pending)
            pending.replace(output)
        st.session_state.mix_settings = settings
    except FileNotFoundError as error:
        if error.filename in {"ffmpeg", "ffprobe"}:
            st.error("FFmpeg와 ffprobe가 설치되어 있고 실행 경로에 있는지 확인하세요.")
        else:
            st.error("믹스에 필요한 파일을 찾을 수 없습니다.")
    except subprocess.CalledProcessError:
        st.error("FFmpeg가 믹스를 만들지 못했습니다. 원본 파일이 재생되는지 확인해 주세요.")
    except (ValueError, OSError) as error:
        st.error(f"믹스를 만들지 못했습니다. {error}")
    finally:
        try:
            pending.unlink(missing_ok=True)
        except OSError:
            st.warning("임시 믹스 파일을 정리하지 못했습니다.")

if st.session_state.mix_settings is not None and output.is_file():
    export.subheader("최근 생성한 믹스")
    if settings != st.session_state.mix_settings or len(songs) != len(uploaded_files):
        export.info("아래 WAV는 이전 설정으로 생성했습니다. 현재 설정으로 만들려면 믹스 만들기를 누르세요.")
    try:
        wav = output.read_bytes()
    except OSError:
        st.error("생성된 WAV 파일을 읽지 못했습니다.")
    else:
        export.audio(wav, format="audio/wav")
        export.download_button("WAV 다운로드", wav, file_name=output.name, mime="audio/wav")
