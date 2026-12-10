"""개발 서버(runserver, DEBUG=True)가 보는 URL 구성.

테스트 러너는 DEBUG를 끄므로 `bakerydemo/urls.py`의 `if settings.DEBUG:` 부분(정적 파일 · /media/ 서빙)이
빠진다. 원본 서버와 같은 구성을 보려고, 앱의 urls.py를 고치지 않고 DEBUG=True로 한 번 더 읽는다.
"""
import importlib.util

from django.test.utils import override_settings

import bakerydemo.urls as _app_urls


def _load_with_debug():
    # bakerydemo 패키지 아래 이름이어야 urls.py의 상대 import(from .api import ...)가 풀린다
    spec = importlib.util.spec_from_file_location('bakerydemo._urls_as_dev_server', _app_urls.__file__)
    module = importlib.util.module_from_spec(spec)
    with override_settings(DEBUG=True):
        spec.loader.exec_module(module)
    return module


urlpatterns = _load_with_debug().urlpatterns
