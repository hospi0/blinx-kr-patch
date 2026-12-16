# 블링크스: 더 타임 스위퍼 (Xbox 북미판 Rev 1) 한글 패치

BLiNX: the time sweeper 의 시험 단계 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Blinx - The Time Sweeper (USA) (En,Ja) (Rev 1).xiso.iso
- 원본 md5: `810AA992A008FD4BA37E87B2578EA6EF`

## 방식

화면 글이 모두 언어별 그림(DDS)이라, 영어 그림 165장을 같은 크기의 한글 그림으로 제자리에 바꿉니다.
실행 파일은 본체 언어와 상관없이 그 그림을 읽도록 분기 1바이트(와 구획 해시)만 바꿉니다. 번역 기준은 일본어판입니다.

## 폴더

- `data/kr_text.py` — 한글 글과 줄 자리
- `tools/` — 디스크 읽기(`xfs.py`)·글자 그림(`kimg.py`)·그림 위 글자(`kcomp.py`)·디스크 넣기(`build_iso.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

빌드: `xfs.py dump` → `kimg.py` → `kcomp.py` → `build_iso.py --write` (원본 경로는 환경 변수 `BLINX_ISO`)

원본 게임 데이터(디스크·그림·음성·영상)와 글꼴 파일은 들어 있지 않습니다.
