# Dead Route (데드 루트)

막힌 길에서 트럭을 내려 대피소에 택배를 전하고, 좀비를 피해 트럭으로 돌아오는 2.5D 도트 게임

## Windows에서 실행

1. [게임 소스 ZIP 다운로드](https://github.com/yoon778/2D_project/archive/refs/heads/planning/first-presentation.zip) 또는 GitHub의 **Code → Download ZIP**
2. 압축을 풀고 `game` 폴더와 `README.md`가 보이는 폴더를 엶. 파일 탐색기 주소창에 `powershell`을 입력하고 **Enter**
3. [Windows용 Python 3.13](https://www.python.org/downloads/windows/) 설치 후 아래 명령을 한 줄씩 실행

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r game/requirements.txt
.\.venv\Scripts\python.exe game/main.py
```

두 번째 실행부터는 마지막 줄만 실행. 창으로 플레이하려면 마지막 줄 끝에 `--windowed` 추가

## 첫 배달

1. 오프닝이 끝나길 기다리거나 **Enter**로 건너뛰기
2. 트럭 정차 후 짐칸 앞에서 **E 0.5초**로 택배 수령
3. **M** 지도로 현재 위치와 대피소 확인. 보급실 배송함에서 **E 1초**로 전달
4. 복귀 트럭으로 돌아와 **E 0.7초**로 탑승. 출차 후 결과 화면에서 **Enter** 또는 **R**로 다시 시작

## 기존 계약

`./.venv/Scripts/python.exe game/main.py --contracts`로 기존 1~4번 실행. 운송장은 **1·2·3·4** 또는 카드 클릭으로 선택, **Enter**로 시작. 배송 뒤 트럭에 복귀해 **E 0.7초**로 탑승하고 출차하면 결과 표시

| 계약 | 배송지 | 기믹과 우회로 |
| --- | --- | --- |
| **1** 정비창 왕복 | 2곳 | 짧고 시끄러운 철문 또는 엄폐가 있는 서쪽 우회. 복귀 중 철문 닫기 가능. 예비 방망이는 철문 북쪽 |
| **2** 물류창고 왕복 | 2곳 | 방송으로 유인 또는 서쪽 통로 우회. 예비 방망이는 스위치 북동쪽 |
| **3** 대피소 실내 배달 | 1곳 | 보급실에 배달. 동쪽 실내 보급함이나 서쪽 우회로에서 예비 방망이 확보 |
| **4** 상점 왕복 | 3곳 | 회로로 다리 열기 또는 동쪽 골목 우회. 예비 방망이는 경비초소 남쪽 |

## 조작키

| 입력 | 행동 |
| --- | --- |
| **WASD** / **Shift** / **Ctrl** | 이동 / 달리기 / 조용히 걷기 |
| **마우스** / **좌클릭** | 손전등과 조준 / 근접 공격 |
| **E 길게** | 수령·전달·장치 작동·탑승. 진행 중 키를 떼거나 움직이거나 맞으면 취소 |
| **F** / **Q** | 빈 병 또는 무기 줍기 / 마우스 방향으로 병을 던져 좀비 유인 |
| **G** | 장착·예비 무기 교체 |
| **M** | 지도 열기·닫기. 파란 화살표는 내 위치, 노란 점은 지금 사용할 수 있는 장치 |
| **지도 좌클릭** / **우클릭** / **Space** | 경유지 추가 / 마지막 경유지 삭제 / 현재 경유지 건너뛰기 |
| **Tab** / **회로판 1·2·3** | 4번 지도 확대·전체 전환 / 회로 타일 회전 |
| **Esc** | 열린 지도·쪽지·회로 닫기 또는 일시정지. 일시정지 메뉴에 조작법·소리·화면 배율 설정 |
| **결과 화면 Enter** / **R** | 같은 배달 재도전. 기존 계약의 R은 계약 다시 선택 |

## 프로젝트 자료

- [상세 실행과 조작, 리소스 출처](SUBMISSION.md)
- [기획서](PRD.md) · [개발·검수 기록](plans/weekly-development-log.md) · [발표 자료](presentation/README.md)
- 제출용 ZIP 생성은 `py -3.13 tools/package_submission.py`. 결과는 `output/submit/Dead_Route.zip`
