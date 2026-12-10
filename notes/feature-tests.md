# 기능 중심 테스트 — keep.md 한 줄 = 테스트 하나

- 대상: `notes/keep.md`의 체크 줄 68개 + F절(원본 버그) 3줄 = 테스트 71개 (`tests/test_*.py`).
- 지키는 것은 「옳은 동작」이 아니라 「지금 동작」이다. 원본 버그도 그대로 지키고 docstring에 `[원본 버그 유지]`로 표시했다.
- 기대값: 원본(태그 `legacy-start` e6ce35a의 앱 코드 + `.venv` Python 3.10.22 · Django 4.0.10 · Wagtail 2.16.3)이 같은 요청에 실제로 낸 응답 그대로 (`tests/expected/<테스트>/<경우>.json` + `.body.*`).
- 비교: 유저가 보는 글 · 순서 · 링크(주소와 글) · 그림(원본 그림 이름 앞부분 | 렌디션 규격). 태그 이름, 클래스, 들여쓰기, 렌디션 파일 해시는 비교하지 않는다 (`tests/visible.py`, 표준 라이브러리 `html.parser`만 쓴다).
- API(★K7, L087, L088)는 「항목 이름과 값이 그대로」가 요구라 JSON 전체를 비교한다.
- 테스트 DB: 원본 서버와 같은 예제 데이터 (`load_initial_data` 그대로 실행). 그림은 실행마다 새 임시 MEDIA_ROOT에 복사한다(실제 `bakerydemo/media`와 `bakerydemodb`는 건드리지 않는다).
- 시각: 모든 테스트를 2022-04-11(월) 12:00으로 고정한다(`datetime.now()`와 `timezone.now()` 모두). 매장 테스트는 경계 시각을 따로 고정한다.
- 네트워크: 막는다. YouTube oEmbed 주소에만 정해진 응답(`tests/base.py` `YOUTUBE_OEMBED`, 입력 데이터)을 준다.

## 돌리는 법

| 하는 일 | 명령 (저장소 루트, PowerShell) |
|---|---|
| 테스트 | `.\.venv\Scripts\python.exe manage.py test` |
| 기대값 기록 (원본에서만, 한 번만) | `$env:BAKERYDEMO_CAPTURE_EXPECTED='1'; .\.venv\Scripts\python.exe manage.py test` |

- 기록 모드는 원본 판(3.10 · 4.0.10 · 2.16.3)이고, `bakerydemo/`가 `legacy-start`와 같을 때만 돈다. 아니면 RuntimeError.
- 이미 있는 기대값 파일은 덮어쓰지 않는다.
- `BAKERYDEMO_EXPECTED_DIR`로 기대값 폴더를 바꿀 수 있다(시험 기록용).

## 줄 끝 값을 드러내려고 더한 데이터 (테스트 안에서만, 끝나면 롤백)

| keep.md | 더한 데이터 | 이유 |
|---|---|---|
| 18 | 홈 아래 draft(in_menu) · live(메뉴 밖), About 아래 in_menu 자식 · draft · 메뉴 밖 | 예제에는 드롭다운도 draft도 없다 |
| 21 | FooterText 두 번째 / 전부 삭제 | 「첫 항목」, 「없으면 빈 값」 |
| 22 | Site `other.example`(루트 = 블로그 목록) | 도메인별 루트 |
| 26 | `de` 로캘 + 홈 번역본 | 언어별 트리 |
| 34 | 블로그 글 7번째 | 섹션 3 「최대 6개」의 경계(6개/7개) |
| 41 | Anpan에 재료 3개 · 본문 | 예제 빵 11개는 재료 · 본문이 모두 비어 있다 |
| 42 · 46 · 57 | draft 빵 · 글 · 매장 + 최신 것 하나 | live만, 순서 |
| 43 · 114 | 빵 12개 / 13개 | 12개씩의 경계 |
| 50 | 글 없는 블로그 목록 | 「Oh, snap」 |
| 52 | 부제 · 저자 2명 · 태그가 있는 글 | 상세 항목 |
| 77 | 'Zebra' 빵 10개 / 11개 | 10개씩의 경계 |
| 78 | 본문에 `sourdoughstarter`가 든 빵 | 예제 빵은 본문이 비어 있다 |
| 81 · 82 · 99 | 모든 블록(h2 · h3 · h4 · 크기 없음, 리치텍스트의 내부 링크 · 그림 embed, 그림, 인용, YouTube 임베드 2종)이 든 페이지 | 예제에는 임베드 · 내부 링크가 없다 |
| 88 · 89 · 94 | 텍스트 문서 1개 | 예제에는 문서가 없다 |

## 원본 버그 / keep.md와 다른 점 (지금 동작으로 지킴)

| 테스트 | 원본이 실제로 낸 것 |
|---|---|
| L055 | 화 · 목 12:00에 영업시간 안인데도 "currently closed". `is_open`의 요일 약어 `TUE`·`THU` ≠ 저장값 `TUES`·`THUR` (`bakerydemo/locations/models.py:188`, `bakerydemo/locations/choices.py`) |
| L034 | 추천 섹션 1(Breads)이 4개를 보인다. keep.md는 「최대 3개」, 템플릿은 `slice:"4"` (`bakerydemo/templates/base/home_page.html:43`) |
| L037 | 일반 페이지(About)에 소개문(introduction)이 나오지 않는다. keep.md는 「소개문」 표시 |
| L023 | 헤더 검색 폼 action이 `/search`(`bakerydemo/templates/includes/header.html:15`)라 `/search/?q=…`로 301을 한 번 거친다 |
| L009 | 블로그 태그 링크가 `/blog/tags/yeast`(끝 슬래시 없음)라 301을 한 번 거친다 |
| L050 | 글이 없는 태그(`pie`)는 목록으로 돌아가지 않고 "Oh, snap" 화면을 낸다 |
| L068 | 선택 칸(purpose)에만 HTML `required` 속성이 없다(화면의 `*`는 있다) |
| L069 | 빈 제출 때 오류 문구는 Subject의 "This field is required." 하나만 보인다 |
| L081 | 크기를 고르지 않은 제목 블록은 아무것도 출력되지 않는다. 도움말 형식(`/embed/…`)의 YouTube 주소는 임베드되지 않는다 |
| L114 | 페이지 번호 링크가 `?page=&page=2` |
| L115 | Elasticsearch 갈래에서 About 페이지가 "Bread About"으로 나온다 |
| L116 | `FormPage`에 `intro`가 없어 템플릿의 intro 부분이 비어 있다 |

## 테스트로 확인하지 못한 것

| keep.md | 이유 |
|---|---|
| 96 Elasticsearch · AWS 서명 | 원본 `.venv`에 elasticsearch · aws_requests_auth 없음, ES 서버 없음 → skip (사유 기록) |
| 98 오브젝트 스토리지 | 원본 `.venv`에 django-storages · boto3 · google-cloud-storage 없음 → skip |
| 27의 WhiteNoise | 운영 설정 전용이고 원본 `.venv`에 없음. 개발 서버 구성(DEBUG=True)의 정적 · 미디어 서빙만 본다 |
| 97의 운영 설정 | `production.py`가 원본 `.venv`에 없는 패키지를 불러와 import 불가. 개발 설정만 본다 |
| 8 · 19 ☰의 실제 열림/닫힘 | 브라우저가 필요하다. 단추 · 여는 영역 · bootstrap/jQuery 파일 내용(sha256)까지만 본다(동작은 추측) |
| 102 · 103 | 예제 데이터를 지금 스키마로 넣은 결과를 본다. 실제 DB 사본의 마이그레이션은 harness/CONTRACT.md D3에서 따로 본다 |

## 테스트를 위해 만든 보조 (앱 코드는 고치지 않음)

- `tests/dev_urls.py`: 앱의 `urls.py`를 DEBUG=True로 한 번 더 읽어 개발 서버와 같은 URL 구성을 만든다(테스트 러너는 DEBUG를 끈다).
- `tests/error_urls.py`: 500 화면을 보려고 일부러 오류를 내는 주소를 앞에 붙인다.
- `tests/fake_elasticsearch_backend.py`: 이름에 elasticsearch가 든 백엔드(실제 검색은 DB). 검색 view의 ES 갈래를 돈다.
- `tests/data.py`: `wagtail.models`/`wagtail.core.models`, `search_promotions`/`wagtail.search`의 `Query`처럼 판에 따라 옮겨 가는 import는 양쪽을 받는다.

## 업그레이드(Wagtail 8.1 · Django 6.0 · Python 3.12) 뒤 비교 규칙을 바꾼 곳

기대값 파일(`tests/expected/`)은 그대로다. 테스트가 원본 출력을 읽어 비교하는 규칙만 바꿨다.

| 무엇 | 왜 | 어디 |
|---|---|---|
| `bread` 검색의 Bagel 결과를 원본 출력에서만 뺀다 | 원본(Wagtail 2.16 SQLite 검색) 버그. 그림 39 「Rye Bread」의 색인 줄이 id가 같은 Bagel 페이지(39)에 붙어 나왔다. 8.1(modelsearch)에서 고쳐졌다 | `tests/views.py` `INDEX_LEAK_*`, K5 · L023 · L076 · L087 |
| API `?search=` 결과는 항목 · 값 · 건수만, 순서는 보지 않는다 | 검색 점수 계산이 2.16 SQLite에서 modelsearch로 바뀌었다 | `tests/views.py` `api_items_unordered`, L087 |
| 테스트용 ES 갈래의 결과는 순서를 보지 않는다 | 실제 검색은 DB 백엔드라 점수 순서는 기능이 아니다. 보는 것은 「일반 페이지까지 나오는지」 · 「Bread 라벨」 | `search_results_unordered`, L075 · L115 |
| 정적 파일의 Content-Type은 비교하지 않는다(주소 · 상태 · 내용 sha256은 본다) | Python 3.12의 mimetypes가 `.js`를 `text/javascript`로 낸다. 화면 뒤 부품이다 | `without_content_type`, K1 · L019 · L027 |
| 렌디션 이름의 저장소 꼬리를 첫 점 앞에서도 버린다 | Django 5.1+는 같은 이름을 피하는 꼬리를 첫 점 앞에 붙인다. 진짜 이름(`roberta_johnson`)은 예제 원본 그림 이름과 대조해 지킨다 | `tests/visible.py` `_without_storage_suffix` |

검색어 기록(3건)은 앱에 데이터 마이그레이션 `bakerydemo/base/migrations/0008_copy_search_queries.py`를 넣어 지켰다
(Wagtail 6.0부터 `wagtailsearchpromotions.0004_copy_queries`가 빈 마이그레이션이라, 2.16에서 한 번에 올리면 사라진다).
실제 DB 사본을 `migrate` 한 번으로 올려 페이지 31 · 이미지 37 · 문의 1 · 태그 13 · 검색어 3 · 일별 히트 3을 확인했다.
