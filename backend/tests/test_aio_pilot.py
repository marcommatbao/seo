"""Offline M0 contract tests; never import app.main or use a database."""
import asyncio
import itertools
from types import SimpleNamespace
import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from app.schemas.aio_pilot import SourceObservation, PilotPreview
from app.services.aio_pilot import build_manifest, canonical_manifest_hash, canonical_url, match_reference


def test_cohort_and_immutable_content_version():
    m = build_manifest()
    assert len(m.core_prompts) == 48 and len(m.url_diagnostics) == 8
    assert len({p.id for p in m.core_prompts + m.url_diagnostics}) == 56
    assert len({p.text for p in m.core_prompts + m.url_diagnostics}) == 56
    assert sum(p.brand_class == 'branded' for p in m.core_prompts) == 16
    assert sum(p.brand_class == 'unbranded' for p in m.core_prompts) == 32
    assert {(p.service,p.audience,p.language,p.intent) for p in m.core_prompts} == set(itertools.product(
        [s.key for s in m.services], ['individual','business'], ['vi','en'],
        ['informational','commercial','branded_evaluation']))
    assert all(p.brand_class == 'url_seeded' for p in m.url_diagnostics)
    assert m == build_manifest()
    payload = m.model_dump(mode='json')
    assert canonical_manifest_hash(payload) == m.content_hash
    assert m.cohort_version == 'm0-proposal-' + m.content_hash
    payload['core_prompts'][0]['text'] += ' changed'
    assert canonical_manifest_hash(payload) != m.content_hash
    with pytest.raises(ValidationError):
        m.core_prompts[0].text = 'changed'
    assert build_manifest().core_prompts[0].text != payload['core_prompts'][0]['text']


def test_vibe_specificity_and_no_fake_measurements():
    m = build_manifest()
    for p in m.core_prompts:
        if p.service == 'vibe_hosting':
            assert ('AI' in p.text or 'Vibe Hosting' in p.text)
        if p.brand_class == 'unbranded':
            assert not any(b in p.text for b in ('Mắt Bão','Mat Bao','matbao.net'))
    assert m.source_observation.mention is None
    assert m.source_observation.citation is None
    assert m.source_observation.recommendation is None
    assert m.source_observation.status == 'missing'
    assert all(not c.execution_enabled and not c.consumer_parity for c in m.capabilities)
    assert len([c for c in m.capabilities if c.purpose == 'consumer_measurement' and c.access_status == 'unknown']) == 5
    assert len([c for c in m.capabilities if c.purpose == 'api_diagnostic']) == 3
    assert m.capabilities[-1].access_status == 'unsupported'
    assert m.approved_by is None and m.frozen_at is None


@pytest.mark.parametrize('status', ['missing','error','unsupported','unknown'])
def test_unmeasured_is_not_zero(status):
    base = dict(status=status, reason='fixture')
    assert SourceObservation(**base).mention is None
    with pytest.raises(ValidationError):
        SourceObservation(**base, mention=False)
    with pytest.raises(ValidationError):
        SourceObservation(**base, raw_references=('https://matbao.net/',))


def test_feature_absence_and_independent_signals():
    assert SourceObservation(status='observed', feature_present=False).mention is None
    with pytest.raises(ValidationError):
        SourceObservation(status='observed', feature_present=False, mention=False)
    o = SourceObservation(status='observed', feature_present=True, mention=True,
        citation=False, recommendation='negative', raw_references=('https://example.org',))
    assert o.mention and not o.citation and o.recommendation == 'negative'
    with pytest.raises(ValidationError):
        SourceObservation(status='missing', unexpected='PII')
    with pytest.raises(ValidationError):
        PilotPreview(workspace_id=True, manifest=build_manifest())


@pytest.mark.parametrize('url,expected', [
 ('https://evilmatbao.net/','unrelated'), ('https://matbao.net.evil.test/','unrelated'),
 ('https://evil.test/?url=matbao.net','unrelated'), ('https://matbao.net@evil.test/','invalid'),
 ('https://evil.test@matbao.net/','invalid'), ('https://www.matbao.net:444/','invalid'),
 ('javascript:matbao.net','invalid'), ('https://www.matbao.net\\@evil.test/','invalid'),
 ('https://www.matbao.net/other','allowed_host'), ('https://matbao.net/hosting/vibe-hosting','allowed_host'),
 ('https://www.matbao.net/hosting/vibe-hosting?x=1','allowed_host'),
 ('https://WWW.MATBAO.NET:443/hosting/vibe-hosting#source','exact_page'),
 ('https://ｍatbao.net/','allowed_host'), ('https://mátbao.net/','unrelated'),
 ('https://www.matbao.net/hosting/vibe-hosting/','allowed_host'),
])
def test_strict_reference_matching(url, expected):
    assert match_reference(url, 'https://www.matbao.net/hosting/vibe-hosting') == expected


def test_idna_normalization():
    assert canonical_url('https://mátbao.net/') == 'https://xn--mtbao-xqa.net/'


def test_router_auth_and_tenant_scope():
    # Isolate auth's DB dependency: unauthenticated request must reject before query.
    from app.api.routes.ai_visibility import router
    from app.middleware.auth_middleware import get_current_user_or_api_key
    from app.models.database import get_db
    app = FastAPI()
    app.include_router(router)
    class NoDatabase:
        def __getattr__(self, name):
            raise AssertionError('DB operations forbidden: ' + name)
    def no_db():
        yield NoDatabase()
    app.dependency_overrides[get_db] = no_db
    async def request(query):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            return await client.get('/api/v1/geo/visibility/pilot/manifest'+query)
    assert asyncio.run(request('?workspace_id=1')).status_code == 401
    # Main now checks tenant ownership in the request DB before workspace_ids.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from sqlalchemy.pool import StaticPool
    from app.models.account import Plan, Account
    from app.models.auth import User
    from app.models.workspace import Workspace
    tenant_engine = create_engine('sqlite:///:memory:', poolclass=StaticPool,
        connect_args={'check_same_thread': False})
    for model in (Plan, Account, User, Workspace):
        model.__table__.create(tenant_engine)
    def tenant_db():
        with Session(tenant_engine) as session:
            yield session
    app.dependency_overrides[get_db] = tenant_db
    app.dependency_overrides[get_current_user_or_api_key] = lambda: SimpleNamespace(
        id=99, role='viewer', workspace_ids=[1], is_active=True, email='private@example.test')
    assert asyncio.run(request('?workspace_id=2')).status_code == 403
    assert asyncio.run(request('')).status_code == 422
    response = asyncio.run(request('?workspace_id=1'))
    assert response.status_code == 200
    assert response.json()['workspace_id'] == 1
    assert 'private@example.test' not in response.text
    assert response.json()['manifest']['content_hash'] == build_manifest().content_hash
    tenant_engine.dispose()
