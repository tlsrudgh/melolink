# melolink 프로젝트 구조

프로젝트 루트에서 `streamlit run app.py`로 실행하는 데 필요한 파일입니다.

```text
melolink_pr/
├── app.py                   (앱 소스)           
├── audio_io.py              (오디오 파일 정보 확인)
├── song_analysis.py         ()
├── recommendation.py        (분석 패키지 결과 앱과 연동)
├── song_order.py            (순서 추천 연동 규격 정의)    
├── transition_planner.py    (전환 계혹 수립)   
├── mix_engine.py            (믹서에 곡 목록, 전환 길이 전달)
├── mixer.py                 (믹스 파일 생성)
├── web_preview.py           (브라우저 플레이어에 전달 / 재생화면, 버튼들 구성)
├── requirements.txt         # Python 의존성 설치
├── melolink/                (분석 패키지 A)
│   ├── __init__.py           
│   └── analysis/
│       ├── __init__.py      
│       ├── analyzer.py      (특징 추출)
│       └── playlist.py      (음원 분석 명령)
└── poc/                     (브라우저 재생 폴더)
    ├── howler/              (howler 오픈소스, 아직 사용 여부 검토중)
    │   ├── howler.core.min.js
    │   └── playlist.js
    └── web_audio/           
        ├── compare.js       (전환 길이 설정별 비교)
        ├── player.js        (Web audio API)
        └── transport.js     (재생 위치, 이전/다음곡 이동 & 진행시간/제목/커버 표시)
```

- 테스트 파일들은 제외

음원 처리를 위해 시스템에 `ffmpeg`와 `ffprobe`가 필요합니다.
