"""Contract for a playlist recommender consuming shared analysis."""

from collections.abc import Callable, Mapping, Sequence

from song_analysis import SegmentFeatures, SongAnalysis
from song_order import SongID, UploadedSong

# Mapping iteration follows the current playlist order. Return each ID once.
RecommendationProvider = Callable[[Mapping[SongID, SongAnalysis]], Sequence[SongID]]
recommendation_provider: RecommendationProvider | None = None

def analyzed_tracks(songs: Mapping[SongID, UploadedSong], cache: dict) -> dict:
    from melolink.analysis import AudioAnalysisError, analyze_audio

    tracks = {}
    for song_id, song in songs.items():
        # The uploader assigns one immutable path per distinct file in this session.
        path = song["path"]
        if path not in cache:
            try:
                analysis = analyze_audio(path)
            except (AudioAnalysisError, OSError) as error:
                raise ValueError(f'{song["name"]} 분석에 실패했습니다. {error}') from error
            cache[path] = {key: analysis[key] for key in ("track_id", "sample_rate_hz", "start", "end")}
        tracks[song_id] = cache[path]
    return tracks


def transition_analysis(songs: Mapping[SongID, UploadedSong], cache: dict) -> dict:
    def segments(region, rate):
        values = region["rms"]["values"]
        # Part A's centered frames are spaced by one hop. Older session entries
        # used librosa's default hop of 512 and didn't carry hop_samples.
        hop = region["rms"].get("hop_samples", 512) / rate
        duration = region["duration_seconds"]
        result = []
        start = 0.0
        for i, value in enumerate(values):
            end = duration if i == len(values) - 1 else min(duration, (i + 0.5) * hop)
            if end > start:
                result.append(SegmentFeatures(start, end, value))
            start = end
        return tuple(result)

    return {
        key: SongAnalysis(key, songs[key]["duration"],
                          start_segments=segments(track["start"], track["sample_rate_hz"]),
                          end_segments=segments(track["end"], track["sample_rate_hz"]))
        for key, track in analyzed_tracks(songs, cache).items()
    }


def recommend_uploaded_songs(songs: Mapping[SongID, UploadedSong], cache: dict) -> list[SongID]:
    from melolink.analysis import recommend_playlist

    tracks = analyzed_tracks(songs, cache)
    ids = list(tracks)
    indices = recommend_playlist(list(tracks.values()))["track_indices"]
    if any(type(i) is not int for i in indices) or sorted(indices) != list(range(len(ids))):
        raise ValueError("추천 결과의 곡 번호가 업로드 목록과 일치하지 않습니다.")
    return [ids[i] for i in indices]
