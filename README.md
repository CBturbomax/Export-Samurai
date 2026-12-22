# 수출사무라이 (Export Samurai)

회사별 관세청 수출 월별 트래커 — https://cbturbomax.github.io/Export-Samurai/

- `index.html` 회사 목록 (카드는 파일 안 `const S=[...]`)
- `<회사>/` 회사 페이지: `python3 build.py data.json index.html` 로 생성
  - `inbody/` 인바디(041830) · 관세청 서울 강남구 HS 901819
  - `samyang/` 삼양식품(003230) · 관세청 밀양·원주·익산 HS 190230 (prep.py = 처음 데이터 만든 기록)

허브: https://shogun-cb.github.io

## 차트 모양 (2026-12-22 사용자 지정)

- 어두운 카드 안에는 제목·차트·자료만. 범례와 설명은 카드 밖 아래로.
- 선 끝에 이름, 점마다 선 색 숫자(가로), 최신 숫자는 더 크게.
- PC 막대·전년비는 `build.py` 의 `LJS` 안 `BC`, 여러 선은 `LC` 가 그림(폰 막대는 `bars_svg`). 세 회사 `build.py` 는 같은 파일이라 고치면 셋 다 바꿀 것.
- 기간: 날짜 줄을 왼→오로 끌면 확대, 오→왼은 이전, 두 번 누르면 전체.
