"""Build an engine-independent plan from a playlist and its analysis."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite, log10

from song_analysis import SongAnalysis
from song_order import SongID

PLAN_VERSION = 1


@dataclass(frozen=True)
class MixSettings:
    crossfade_seconds: float
    adaptive: bool = False


@dataclass(frozen=True)
class Transition:
    outgoing: SongID
    incoming: SongID
    seconds: float
    effect: str = "crossfade"


@dataclass(frozen=True)
class TransitionPlan:
    order: tuple[SongID, ...]
    transitions: tuple[Transition, ...]
    version: int = PLAN_VERSION


def edge_profile(song: SongAnalysis, *, tail: bool) -> tuple[float, float]:
    """Continuous boundary silence and RMS of audible frames within six seconds."""
    frames = reversed(song.end_segments or song.segments) if tail else iter(song.start_segments or song.segments)
    elapsed = silence = power = audible = 0.0
    for frame in frames:
        width = min(frame.end_seconds - frame.start_seconds, 6 - elapsed)
        if width <= 0:
            break
        if frame.rms >= 0.0031623:  # -50 dBFS
            power += frame.rms ** 2 * width
            audible += width
        elif audible == 0:
            silence += width
        elapsed += width
    return silence, (power / audible) ** 0.5 if audible else 0.0


def recommended_seconds(left: SongAnalysis, right: SongAnalysis, maximum: float) -> float:
    if not (left.end_segments or left.segments) or not (right.start_segments or right.segments):
        raise ValueError("곡별 추천에 필요한 음량 분석이 없습니다.")
    tail, a = edge_profile(left, tail=True)
    head, b = edge_profile(right, tail=False)
    # Loud boundaries need less audible overlap; leave room for quiet edges.
    db = 20 * log10(max(a, b, 0.00001))
    audible_overlap = 1 + min(1, max(0, (-10 - db) / 30)) * 3
    return min(maximum, left.duration / 2, right.duration / 2,
               round(tail + head + audible_overlap, 1))


def plan_transitions(
    order: Sequence[SongID], analysis: Mapping[SongID, SongAnalysis], settings: MixSettings,
) -> TransitionPlan:
    seconds = settings.crossfade_seconds
    if not isfinite(seconds) or seconds <= 0:
        raise ValueError("크로스페이드 길이는 0초보다 커야 합니다.")
    if len(order) < 2 or len(set(order)) != len(order):
        raise ValueError("서로 다른 곡 ID가 2개 이상 필요합니다.")
    for song_id in order:
        song = analysis.get(song_id)
        if song is None or song.song_id != song_id:
            raise ValueError(f"곡 분석 정보를 찾을 수 없습니다. ({song_id})")
        if not isfinite(song.duration) or song.duration <= 0 or (not settings.adaptive and song.duration <= seconds):
            raise ValueError("모든 곡의 재생 시간은 크로스페이드 길이보다 길어야 합니다.")
    transitions = tuple(Transition(a, b, recommended_seconds(analysis[a], analysis[b], seconds)
                                   if settings.adaptive else seconds) for a, b in zip(order, order[1:]))
    return TransitionPlan(tuple(order), transitions)
