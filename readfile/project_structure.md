# melolink 프로젝트 구조

프로젝트 루트에서 `streamlit run app.py`로 실행하는 데 필요한 파일입니다.

```text
melolink_pr/
├── app.py
├── audio_io.py
├── song_analysis.py
├── recommendation.py          [연동]
├── song_order.py
├── transition_planner.py
├── mix_engine.py
├── mixer.py
├── web_preview.py
├── requirements.txt           # Python 의존성 설치
├── melolink/
│   ├── __init__.py             [A]
│   └── analysis/
│       ├── __init__.py         [A]
│       ├── analyzer.py         [A]
│       └── playlist.py         [A]
└── poc/
    ├── howler/
    │   ├── howler.core.min.js
    │   └── playlist.js
    └── web_audio/
        ├── compare.js
        ├── player.js
        └── transport.js
```

- `[A]`는 팀원 A의 원본에서 가져온 파일입니다.
- `[연동]`은 A의 분석·순서 추천을 앱에 연결하는 파일입니다.

음원 처리를 위해 시스템에 `ffmpeg`와 `ffprobe`가 필요합니다.
