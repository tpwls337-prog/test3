"""기능 테스트의 바탕: 예제 데이터, 고정 시각, 막힌 네트워크, 원본 출력(기대값) 기록과 비교.

두 가지 방식으로 돈다.

* 보통 (`manage.py test`): 지금 코드에 요청을 보내고, 같은 요청에 원본이 낸 출력(`tests/expected/`)과
  「유저가 보는 글 · 순서 · 링크」를 비교한다.
* 기록 (`BAKERYDEMO_CAPTURE_EXPECTED=1`): 원본(태그 legacy-start의 앱 코드 + 원본 .venv)에서만 허락된다.
  같은 요청의 응답을 그대로 `tests/expected/`에 쓴다. 이미 있는 파일은 덮어쓰지 않는다.
"""
import datetime as _dt
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack, contextmanager, redirect_stdout
from pathlib import Path
from unittest import mock
from urllib.error import URLError

import django
import wagtail
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase, override_settings

from . import visible

TESTS_DIR = Path(__file__).resolve().parent
REPO_DIR = TESTS_DIR.parent
# 기본은 tests/expected/. 테스트를 만드는 동안 시험 기록을 다른 곳에 두려면 BAKERYDEMO_EXPECTED_DIR로 바꾼다.
EXPECTED_DIR = Path(os.environ.get('BAKERYDEMO_EXPECTED_DIR') or TESTS_DIR / 'expected').resolve()
CAPTURE = os.environ.get('BAKERYDEMO_CAPTURE_EXPECTED') == '1'

# 원본: 이 판에서만 기대값을 기록할 수 있다.
ORIGINAL_TAG = 'legacy-start'
ORIGINAL_VERSIONS = {'python': (3, 10), 'django': '4.0.10', 'wagtail': '2.16.3'}

# 모든 테스트의 기본 시각 (서버 로컬 시각, 시간대 없음).
# 2022-04-11은 원본 커밋(64a1021) 날짜이고 월요일이다. 시간대 설정은 UTC라 aware 시각도 같은 값이다.
DEFAULT_NOW = _dt.datetime(2022, 4, 11, 12, 0, 0)


# ---- 시각 고정 ----------------------------------------------------------------------

class _FrozenDatetime(_dt.datetime):
    _frozen = DEFAULT_NOW

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls._frozen
        return cls._frozen.replace(tzinfo=_dt.timezone.utc).astimezone(tz)

    @classmethod
    def today(cls):
        return cls._frozen

    @classmethod
    def utcnow(cls):
        return cls._frozen


_FROZEN_STACK = [DEFAULT_NOW]


@contextmanager
def frozen_time(naive):
    """`datetime.now()`(매장의 is_open이 쓴다)과 `django.utils.timezone.now()`를 `naive` 시각으로 고정한다."""
    import bakerydemo.locations.models as location_models

    aware = naive.replace(tzinfo=_dt.timezone.utc)
    frozen_cls = type('FrozenDatetime', (_FrozenDatetime,), {'_frozen': naive})
    with ExitStack() as stack:
        stack.enter_context(mock.patch('django.utils.timezone.now', lambda: aware))
        target = getattr(location_models, 'datetime', None)
        if isinstance(target, type):  # from datetime import datetime
            stack.enter_context(mock.patch.object(location_models, 'datetime', frozen_cls))
        elif target is not None:  # import datetime
            stack.enter_context(mock.patch.object(target, 'datetime', frozen_cls))
        _FROZEN_STACK.append(naive)
        try:
            yield
        finally:
            _FROZEN_STACK.pop()


def current_frozen_time():
    return _FROZEN_STACK[-1].isoformat()


# ---- 네트워크 ------------------------------------------------------------------------
# 테스트는 밖으로 나가지 않는다. YouTube oEmbed 요청에만 아래 정해진 응답을 준다(입력 데이터다).

YOUTUBE_OEMBED = {
    'type': 'video',
    'title': 'Wagtail bakery demo video',
    'author_name': 'Wagtail',
    'provider_name': 'YouTube',
    'thumbnail_url': 'https://i.ytimg.com/vi/SGJFWirQ3ks/hqdefault.jpg',
    'width': 480,
    'height': 270,
    'html': ('<iframe width="480" height="270" src="https://www.youtube.com/embed/SGJFWirQ3ks?feature=oembed" '
             'frameborder="0" allowfullscreen title="Wagtail bakery demo video"></iframe>'),
}
NETWORK_CALLS = []


def _answer(url):
    NETWORK_CALLS.append(url)
    if url.startswith('https://www.youtube.com/oembed'):
        return json.dumps(YOUTUBE_OEMBED).encode('utf-8')
    return None


def _fake_urlopen(request, *args, **kwargs):
    url = request.full_url if hasattr(request, 'full_url') else str(request)
    body = _answer(url)
    if body is None:
        raise URLError('network is disabled in tests: %s' % url)
    return io.BytesIO(body)


@contextmanager
def fake_network():
    with ExitStack() as stack:
        stack.enter_context(mock.patch('urllib.request.urlopen', _fake_urlopen))
        try:
            import requests
        except ImportError:  # pragma: no cover
            requests = None
        if requests is not None:
            def fake_request(session, method, url, *args, **kwargs):
                params = kwargs.get('params')
                full = requests.Request(method, url, params=params).prepare().url
                body = _answer(full)
                if body is None:
                    raise requests.ConnectionError('network is disabled in tests: %s' % full)
                response = requests.models.Response()
                response.status_code = 200
                response._content = body
                response.headers['Content-Type'] = 'application/json'
                response.url = full
                response.encoding = 'utf-8'
                return response
            stack.enter_context(mock.patch('requests.sessions.Session.request', fake_request))
        yield


# ---- 원본 환경 확인 (기록할 때만) ----------------------------------------------------

_ORIGINAL_CHECKED = []


def _git(*args):
    return subprocess.run(['git', *args], cwd=REPO_DIR, capture_output=True, text=True)


def assert_original_environment():
    if _ORIGINAL_CHECKED:
        return _ORIGINAL_CHECKED[0]
    problems = []
    if sys.version_info[:2] != ORIGINAL_VERSIONS['python']:
        problems.append('python %s' % sys.version.split()[0])
    if django.get_version() != ORIGINAL_VERSIONS['django']:
        problems.append('django %s' % django.get_version())
    if wagtail.__version__ != ORIGINAL_VERSIONS['wagtail']:
        problems.append('wagtail %s' % wagtail.__version__)
    tag = _git('rev-parse', '--short', ORIGINAL_TAG + '^{commit}')
    if tag.returncode != 0:
        problems.append('태그 %s 없음' % ORIGINAL_TAG)
    elif _git('diff', '--quiet', ORIGINAL_TAG, '--', 'bakerydemo').returncode != 0:
        problems.append('앱 코드(bakerydemo/)가 %s와 다름' % ORIGINAL_TAG)
    untracked = _git('ls-files', '--others', '--exclude-standard', '--', 'bakerydemo/*.py', 'bakerydemo/templates')
    if untracked.stdout.strip():
        problems.append('앱 코드에 새 파일: %s' % untracked.stdout.split())
    if problems:
        raise RuntimeError('기대값은 원본에서만 기록한다. 지금 환경이 원본이 아니다: ' + ', '.join(problems))
    info = {
        'python': sys.version.split()[0], 'django': django.get_version(),
        'wagtail': wagtail.__version__, 'app_code': '%s (%s)' % (ORIGINAL_TAG, tag.stdout.strip()),
    }
    _ORIGINAL_CHECKED.append(info)
    return info


# ---- 응답 ---------------------------------------------------------------------------

TEXT_TYPES = ('text/html', 'application/json', 'application/xml', 'text/xml', 'text/plain')
KEPT_HEADERS = ('Content-Type', 'Location', 'Content-Disposition')


class Output:
    """응답 하나 (지금 것이든 원본 것이든)."""

    def __init__(self, status, headers, body_text, body_sha256, redirects):
        self.status = status
        self.headers = headers
        self.text = body_text
        self.sha256 = body_sha256
        self.redirects = redirects
        self._doc = None

    @property
    def doc(self):
        if self._doc is None:
            self._doc = visible.parse(self.text or '')
        return self._doc

    def json(self):
        return json.loads(self.text)

    @property
    def location(self):
        loc = self.headers.get('Location')
        return visible.local_url(loc) if loc else None

    @classmethod
    def from_response(cls, response):
        if getattr(response, 'streaming', False):
            body = b''.join(response.streaming_content)
        else:
            body = response.content
        response.close()
        headers = {h: response[h] for h in KEPT_HEADERS if response.has_header(h)}
        ctype = headers.get('Content-Type', '').split(';')[0].strip()
        body_text = body.decode('utf-8') if ctype in TEXT_TYPES else None
        redirects = [[visible.local_url(url), code] for url, code in getattr(response, 'redirect_chain', [])]
        return cls(response.status_code, headers, body_text, hashlib.sha256(body).hexdigest(), redirects)


def _ext(headers):
    ctype = headers.get('Content-Type', '')
    if 'json' in ctype:
        return '.json'
    if 'xml' in ctype:
        return '.xml'
    if 'text/plain' in ctype:
        return '.txt'
    return '.html'


# ---- 기반 테스트 클래스 ----------------------------------------------------------------

class BakeryTestCase(TestCase):
    """원본 서버와 같은 예제 데이터(`load_initial_data`)를 넣은 테스트 DB에서 돈다.

    그림 파일은 실행마다 새 임시 MEDIA_ROOT에 복사한다(실제 bakerydemo/media는 건드리지 않는다).
    """

    maxDiff = None

    @classmethod
    def setUpClass(cls):
        if CAPTURE:
            assert_original_environment()
        cls._media_dir = tempfile.mkdtemp(prefix='bakerydemo-media-')
        cls._class_stack = ExitStack()
        cls._class_stack.enter_context(override_settings(MEDIA_ROOT=cls._media_dir))
        cls._class_stack.enter_context(frozen_time(DEFAULT_NOW))
        cls._class_stack.enter_context(fake_network())
        try:
            super().setUpClass()
        except Exception:
            cls._class_stack.close()
            shutil.rmtree(cls._media_dir, ignore_errors=True)
            raise

    @classmethod
    def tearDownClass(cls):
        try:
            super().tearDownClass()
        finally:
            cls._class_stack.close()
            shutil.rmtree(cls._media_dir, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        # 원본 서버의 데이터를 만든 바로 그 명령 (readme: ./manage.py load_initial_data)
        with redirect_stdout(io.StringIO()):
            call_command('load_initial_data')

    def setUp(self):
        cache.clear()  # Wagtail이 캐시해 두는 사이트 루트 경로 등
        NETWORK_CALLS.clear()

    # -- 기대값 ----------------------------------------------------------------------

    @property
    def expected_dir(self):
        name = self._testMethodName
        return EXPECTED_DIR / (name[len('test_'):] if name.startswith('test_') else name)

    def _check_new(self, path):
        if path.exists():
            raise RuntimeError('기대값을 덮어쓰지 않는다: %s' % path)

    def fetch(self, case, path, method='get', data=None, host=None, follow=False, client=None, **extra):
        """요청을 보내고 (지금 출력, 원본 출력)을 돌려준다."""
        client = client or self.client
        if host:
            extra['HTTP_HOST'] = host
        response = getattr(client, method)(path, data=data, follow=follow, **extra)
        current = Output.from_response(response)
        request = {'method': method.upper(), 'path': path, 'data': data, 'host': host, 'follow': follow,
                   'frozen_time': current_frozen_time()}
        meta_path = self.expected_dir / (case + '.json')
        if CAPTURE:
            self._check_new(meta_path)
            self.expected_dir.mkdir(parents=True, exist_ok=True)
            meta = {'request': request, 'captured_with': assert_original_environment(),
                    'status': current.status, 'headers': current.headers,
                    'redirects': current.redirects, 'body_sha256': current.sha256, 'body_file': None}
            if current.text is not None:
                body_name = case + '.body' + _ext(current.headers)
                body_path = self.expected_dir / body_name
                self._check_new(body_path)
                body_path.write_bytes(current.text.encode('utf-8'))
                meta['body_file'] = body_name
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            return current, current
        if not meta_path.exists():
            self.fail('원본 출력이 없다: %s — 원본에서 기록하지 않은 요청이다' % meta_path)
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        self.assertEqual(meta['request'], request, '기대값을 받은 요청과 지금 요청이 다르다: ' + case)
        body = None
        if meta['body_file']:
            body = (self.expected_dir / meta['body_file']).read_bytes().decode('utf-8')
        original = Output(meta['status'], meta['headers'], body, meta['body_sha256'], meta['redirects'])
        return current, original

    def observe(self, case, value):
        """HTTP 응답이 아닌 원본 출력(DB 조회 결과, 검증 메시지, 보낸 메일 등)을 (지금 값, 원본 값)으로."""
        value = json.loads(json.dumps(value, ensure_ascii=False, default=str))
        path = self.expected_dir / (case + '.json')
        if CAPTURE:
            self._check_new(path)
            self.expected_dir.mkdir(parents=True, exist_ok=True)
            record = {'observed': case, 'frozen_time': current_frozen_time(),
                      'captured_with': assert_original_environment(), 'value': value}
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            return value, value
        if not path.exists():
            self.fail('원본 출력이 없다: %s' % path)
        record = json.loads(path.read_text(encoding='utf-8'))
        return value, record['value']

    # -- 비교 도우미 -------------------------------------------------------------------

    def same(self, current, original, msg=None):
        """지금 값이 원본 값과 같다."""
        self.assertEqual(current, original, msg)
        return original

    def same_view(self, case, path, view, known_change=None, **kwargs):
        """같은 요청을 보내 `view(output)`(보이는 글 · 순서 · 링크)가 원본과 같은지 보고 원본의 값을 돌려준다.

        known_change: 원본의 보기에서 「알고 받아들인 차이」를 빼는 함수 (예: 고쳐진 원본 버그). 기대값 파일은 그대로다.
        """
        current, original = self.fetch(case, path, **kwargs)
        self.assertEqual(current.status, original.status, '%s 상태 코드' % case)
        self.assertEqual(current.location, original.location, '%s 이동 주소' % case)
        self.assertEqual(current.redirects, original.redirects, '%s 이동 경로' % case)
        expected = view(original)
        if known_change is not None:
            expected = known_change(expected)
        return self.same(view(current), expected, case)

    def original_has(self, condition, what):
        """원본 출력이 이 줄 끝의 값을 실제로 보여 줬는지 (데이터가 그 값을 건드렸는지) 확인한다."""
        self.assertTrue(condition, '원본 출력에서 확인할 값이 안 나왔다(데이터를 다시 볼 것): ' + what)


def logged_in_client():
    from django.contrib.auth import get_user_model
    client = Client()
    client.force_login(get_user_model().objects.filter(is_superuser=True).order_by('pk').first())
    return client
