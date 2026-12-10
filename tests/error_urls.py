"""500 화면을 보려고 일부러 오류를 내는 주소 하나를 앱의 URL 앞에 붙인다(테스트 전용)."""
from django.urls import path

from bakerydemo.urls import urlpatterns as _app_urlpatterns


def _boom(request):
    raise RuntimeError('500 화면 확인용 오류')


urlpatterns = [path('__test-500__/', _boom)] + list(_app_urlpatterns)
