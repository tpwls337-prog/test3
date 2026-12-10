"""이름에 'elasticsearch'가 든 검색 백엔드 (테스트 전용).

`bakerydemo/search/views.py`는 백엔드 경로에 'elasticsearch'가 있으면 live 페이지 전체를 검색한다.
Elasticsearch 서버 없이 그 갈래를 돌리려고, 실제 검색은 기본 DB 백엔드에 맡긴다.
"""
try:
    from wagtail.search.backends.database import SearchBackend  # noqa: F401
except ImportError:  # 검색이 다른 패키지로 옮겨 간 판
    from modelsearch.backends.database import SearchBackend  # noqa: F401
