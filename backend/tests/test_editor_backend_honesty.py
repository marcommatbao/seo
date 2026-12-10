import asyncio
from types import SimpleNamespace
import pytest
from app.services import content_scoring as scoring, content_quality_free as quality, web_scraper
from app.api.routes import content_ai
from app.core.credentials import current_account_id, tenant_scope


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize('mode', ['missing', 'empty', 'failure', 'partial', 'zero'])
def test_benchmark_measurements(monkeypatch, mode):
    async def serp(*a, **kw):
        if mode == 'failure':
            raise RuntimeError('provider failure')
        if mode == 'missing':
            return {'_no_provider': True}
        return {'organic_results': [] if mode == 'empty' else [{'url': 'https://a'}, {'url': 'https://b'}]}
    async def scrape(url, **kw):
        return {'scrape_status': 'done', 'word_count': 0 if mode == 'zero' else 200} if url.endswith('a') else {'scrape_status': 'failed'}
    monkeypatch.setattr(web_scraper, 'get_serp_data', serp)
    monkeypatch.setattr(web_scraper, 'scrape_url', scrape)
    result = run(scoring._fetch_serp_benchmark('kw'))
    assert result['avg_word_count'] == (200 if mode == 'partial' else 0 if mode == 'zero' else None)
    assert result['provenance']['successpages'] == (1 if mode in ('partial', 'zero') else 0)
    assert all(r['estimated_word_count'] is None for r in result['results'])


def test_metadata_and_unavailable_score(monkeypatch):
    async def benchmark(*a):
        return {'avg_word_count': None, 'results': [], 'provenance': {'status': 'unavailable'}}
    monkeypatch.setattr(scoring, '_fetch_serp_benchmark', benchmark)
    result = run(scoring.score_content('<h2>Keyword heading</h2><p>Keyword text.</p>', 'keyword', title='Keyword real article metadata title', meta_title=''))
    assert result['total_score'] is None and result['grade'] is None
    assert result['local_heuristic_score'] >= 0
    meta = next(r for r in result['breakdown'] if r['metric'] == 'Meta Tags')
    assert 'Title: 35' in meta['details']
    assert result['topic_coverage']['score'] is None
    assert not any('Thêm tiêu đề chính' in x for x in result['suggestions'])


def test_quality_never_calls_detector(monkeypatch):
    async def forbidden(*a, **kw):
        raise AssertionError('provider called')
    monkeypatch.setattr(quality, 'check_with_gptzero', forbidden)
    monkeypatch.setattr(quality, 'check_with_gemini', forbidden)
    result = run(quality.run_full_quality_check('A fairly simple sentence for local readability checks.'))
    assert result['ai_score'] is result['human_score'] is None
    assert result['internal_similarity'] is None
    assert result['flagged_sentences'] == []
    result = run(quality.run_full_quality_check('one two three four five six', [{'content': 'seven eight nine ten eleven twelve'}]))
    assert result['internal_similarity'] == 0


def test_image_stream_concurrent_and_close():
    seen = []
    async def source(owner):
        try:
            assert current_account_id() == owner
            await asyncio.sleep(0)
            assert current_account_id() == owner
            yield 'first'
            raise RuntimeError('provider failed')
        finally:
            seen.append(current_account_id())
    async def one(owner):
        with tenant_scope(account_id=99):
            stream = content_ai._workspace_image_stream(owner, source(owner))
            assert await anext(stream) == 'first'
            assert current_account_id() == 99
            if owner == 1:
                await stream.aclose()
            else:
                with pytest.raises(RuntimeError):
                    await anext(stream)
            assert current_account_id() == 99
    async def both():
        await asyncio.gather(one(1), one(2))
    run(both())
    assert sorted(seen) == [1, 2]


def test_image_scope_permission_before_owner(monkeypatch):
    from fastapi import HTTPException
    def deny(*a):
        raise HTTPException(403)
    def forbidden(*a):
        raise AssertionError('must not resolve unauthorized owner')
    monkeypatch.setattr(content_ai, 'assert_workspace_access', deny)
    monkeypatch.setattr(content_ai, 'scan_account_id', forbidden)
    with pytest.raises(HTTPException) as error:
        content_ai._image_account_id(1, SimpleNamespace())
    assert error.value.status_code == 403
    with pytest.raises(HTTPException) as error:
        content_ai._image_account_id(0, SimpleNamespace())
    assert error.value.status_code == 400

@pytest.mark.parametrize('route', ['section', 'enhance', 'thumbnail'])
@pytest.mark.parametrize('failure', ['missing_key', 'provider_failure'])
def test_image_routes_actual_iteration_scoped(monkeypatch, route, failure):
    import inspect
    from starlette.requests import Request
    from app.services import imagen_service
    from fastapi import HTTPException
    monkeypatch.setattr(content_ai, '_image_account_id', lambda ws, user: 42)
    async def prompt(*a):
        assert current_account_id() == 42
        return 'fake prompt'
    monkeypatch.setattr(content_ai, '_article_to_thumbnail_prompt', prompt)
    async def generate(**kw):
        assert current_account_id() == 42
        return SimpleNamespace(error=failure)
    monkeypatch.setattr(imagen_service, 'generate_image', generate)
    request = Request({'type': 'http', 'path': '/', 'headers': [], 'client': ('127.0.0.1', 1)})
    async def exercise():
        with tenant_scope(account_id=99):
            if route == 'thumbnail':
                with pytest.raises(HTTPException):
                    await inspect.unwrap(content_ai.generate_thumbnail)(request, keyword='kw', article_text='text', workspace_id=1, current_user=SimpleNamespace())
            else:
                fn = content_ai.generate_section_image if route == 'section' else content_ai.enhance_article_images
                payload = content_ai.SectionImageRequest(workspace_id=1, heading_text='heading', img_prompt='fake') if route == 'section' else content_ai.EnhanceImagesRequest(workspace_id=1, headings=['heading'], img_prompts_map={'heading': 'fake'})
                response = await inspect.unwrap(fn)(request, payload=payload, current_user=SimpleNamespace())
                assert current_account_id() == 99
                chunks = [chunk async for chunk in response.body_iterator]
                events = [__import__('json').loads(chunk.split('data: ', 1)[1]) for chunk in chunks if chunk.startswith('data: ')]
                assert any(event['event'] in ('error', 'image_error') for event in events)
                assert all('private' not in str(event).lower() for event in events)
            assert current_account_id() == 99
    run(exercise())


def test_image_client_missing_key_does_not_open_sdk(monkeypatch):
    from app.services import imagen_service
    from app.core.gemini import GeminiNotConfigured
    monkeypatch.setattr(imagen_service, 'get_settings', lambda: SimpleNamespace(GEMINI_API_KEY=None, IMAGE_MODEL_SECTION=None))
    def forbidden(**kw):
        raise AssertionError('SDK must not read environment fallback')
    monkeypatch.setattr(imagen_service.genai, 'Client', forbidden)
    with pytest.raises(GeminiNotConfigured):
        imagen_service._get_client()


def test_score_endpoint_authorized_metadata_and_no_fake_history(monkeypatch):
    from app.api.routes import content
    from app.models import database
    article = SimpleNamespace(workspace_id=3, title='Actual article title', meta_title='Actual meta title', meta_description='Actual description')
    closed = []
    class DB:
        def query(self, *a): return self
        def filter(self, *a): return self
        def first(self): return article
        def close(self): closed.append(True)
    monkeypatch.setattr(database, 'SessionLocal', DB)
    authorized = []
    monkeypatch.setattr(content, 'assert_workspace_access', lambda ws, user, db=None: authorized.append(ws))
    async def scorer(**kw):
        assert authorized and closed
        assert kw['title'] == article.title
        assert kw['meta_title'] == article.meta_title
        assert kw['meta_description'] == article.meta_description
        return {'total_score': None, 'grade': None}
    monkeypatch.setattr(scoring, 'score_content', scorer)
    monkeypatch.setattr(content, 'scan_account_id', lambda ws, db: 1)
    result = run(content.content_score(content.ContentScoreRequest(html='<p>body</p>', keyword='kw', article_id='article'), SimpleNamespace(), workspace_id=3, db=DB()))
    assert result['success'] and result['total_score'] is None


def test_score_zero_average_not_unknown_average(monkeypatch):
    async def benchmark(*a):
        return {'avg_word_count': 0, 'results': [], 'provenance': {'status': 'observed', 'successpages': 2}}
    monkeypatch.setattr(scoring, '_fetch_serp_benchmark', benchmark)
    result = run(scoring.score_content('<p>body</p>', 'keyword'))
    assert result['serp_benchmark']['avg_word_count'] == 0
    assert result['serp_benchmark']['provenance']['successpages'] == 2
    assert result['total_score'] is None


def test_image_owner_resolution_and_session_close(monkeypatch):
    calls = []
    db = SimpleNamespace(close=lambda: calls.append('closed'))
    monkeypatch.setattr(content_ai, 'assert_workspace_access', lambda *a: calls.append('authorized'))
    monkeypatch.setattr(content_ai, 'SessionLocal', lambda: db)
    def resolve(ws, session):
        assert calls == ['authorized'] and session is db and ws == 7
        calls.append('resolved')
        return 42
    monkeypatch.setattr(content_ai, 'scan_account_id', resolve)
    assert content_ai._image_account_id(7, SimpleNamespace(role='superadmin')) == 42
    assert calls == ['authorized', 'resolved', 'closed']


def test_nullable_pipeline_schema_preserves_contract(monkeypatch):
    from app.schemas.content import NLPContentScore
    async def benchmark(*a):
        return {'avg_word_count': None, 'results': [], 'provenance': {'status': 'unavailable'}}
    monkeypatch.setattr(scoring, '_fetch_serp_benchmark', benchmark)
    raw = run(scoring.score_content('<p>some body</p>', 'kw'))
    parsed = NLPContentScore(**raw).model_dump()
    assert parsed['total_score'] is None
    assert parsed['serp_benchmark']['avg_word_count'] is None
    assert parsed['topic_coverage']['score_pct'] is None
    from app.services.content_engine import ContentEngine
    response = ContentEngine._parse_response({"nlp_content_score": raw}, "kw")
    assert response.nlp_content_score is not None
    assert response.nlp_content_score.total_score is None
    assert response.nlp_content_score.serp_benchmark["avg_word_count"] is None
