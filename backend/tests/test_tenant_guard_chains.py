"""Offline HTTP coverage of the exact 47 preexisting T2 helper false negatives."""
import re
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from test_tenant_isolation import (db, _app, _req, _api_routes, _main_app,
    _has_guard, _explicit_helper_guard, ADMIN_B)
from app.models.workspace import Workspace
from app.models.content_planner import CPItem
from app.middleware.auth_middleware import assert_workspace_access

FLAGGED = (
    'GET /api/v1/backlink-catalog/{workspace_id}/brand-profile',
    'GET /api/v1/backlink-catalog/{workspace_id}/brand-profile/versions/{version}',
    'GET /api/v1/backlink-catalog/{workspace_id}/drafts',
    'GET /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}',
    'GET /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}/history',
    'GET /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}/versions/{version}',
    'GET /api/v1/backlink-catalog/{workspace_id}/entries',
    'GET /api/v1/backlink-catalog/{workspace_id}/entries/{entry_id}',
    'GET /api/v1/backlink-catalog/{workspace_id}/evidence/captures',
    'GET /api/v1/backlink-catalog/{workspace_id}/evidence/captures/{capture_id}',
    'GET /api/v1/backlink-catalog/{workspace_id}/evidence/jobs',
    'GET /api/v1/backlink-catalog/{workspace_id}/evidence/jobs/{job_id}',
    'GET /api/v1/backlink-catalog/{workspace_id}/evidence/schedules',
    'GET /api/v1/backlink-catalog/{workspace_id}/previews/{preview_id}',
    'GET /api/v1/content-planner/items/{item_id}/evidence-review',
    'GET /api/v1/content-planner/items/{item_id}/measurement-baseline',
    'GET /api/v1/content-planner/items/{item_id}/review-state',
    'GET /api/v1/geo/visibility/cdp/content-performance',
    'GET /api/v1/geo/visibility/cdp/issues',
    'GET /api/v1/geo/visibility/cdp/needs',
    'GET /api/v1/geo/visibility/cdp/needs-map',
    'GET /api/v1/geo/visibility/cdp/schema',
    'GET /api/v1/geo/visibility/cdp/search-pages',
    'GET /api/v1/geo/visibility/cdp/search-queries',
    'GET /api/v1/geo/visibility/cdp/status',
    'GET /api/v1/geo/visibility/evaluations',
    'GET /api/v1/geo/visibility/evaluations/sources',
    'GET /api/v1/geo/visibility/evaluations/{report_id}',
    'PATCH /api/v1/backlink-catalog/{workspace_id}/evidence/schedules/{schedule_id}',
    'POST /api/v1/backlink-catalog/{workspace_id}/drafts',
    'POST /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}/actions',
    'POST /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}/decisions',
    'POST /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}/observations',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/analyze',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/jobs',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/jobs/dispatch-pending',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/jobs/{job_id}/cancel',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/jobs/{job_id}/revoke-terms',
    'POST /api/v1/backlink-catalog/{workspace_id}/evidence/schedules',
    'POST /api/v1/backlink-catalog/{workspace_id}/previews',
    'POST /api/v1/backlink-catalog/{workspace_id}/previews/{preview_id}/apply',
    'POST /api/v1/backlink-catalog/{workspace_id}/previews/{preview_id}/rollback',
    'POST /api/v1/content-planner/items/{item_id}/measurement-baseline',
    'POST /api/v1/content-planner/items/{item_id}/review',
    'PUT /api/v1/backlink-catalog/{workspace_id}/brand-profile',
    'PUT /api/v1/backlink-catalog/{workspace_id}/drafts/{pack_id}',
    'PUT /api/v1/content-planner/items/{item_id}/evidence-review',
)


@pytest.fixture
def guarded_db(db):
    db.add(Workspace(id=2, account_id=1, name='Internal fixture',
                     site_url='https://matbao.net', is_active=True))
    db.add(CPItem(id=987, workspace_id=2, title='Offline guard fixture'))
    db.commit()
    from app.backlink_catalog.models import metadata
    metadata.create_all(db.get_bind())
    return db


def test_all_47_flagged_routes_deny_foreign_tenant(guarded_db, monkeypatch):
    real = _main_app()
    # Preserve the production router/dependency graph; replace only identity and DB.
    app = _app([], ADMIN_B, guarded_db)
    monkeypatch.setattr(real, "dependency_overrides", app.dependency_overrides)
    app = real
    # Only this test owns the temporary identity/DB overrides; monkeypatch restores them.
    from test_content_evidence_review import payload
    from app.schemas.draft_review import ReviewChecklist
    checked = []
    actual = {f'{sorted(r.methods)[0]} {path}': r for path, r in _api_routes(real.routes)}
    for key in FLAGGED:
        assert key in actual and _has_guard(actual[key]), key
        method, path = key.split(' ', 1)
        path = path.replace('{workspace_id}', '2')
        path = re.sub(r'\{[^}]+\}', '987', path)
        query = {'workspace_id': 2, 'start': '2026-12-01', 'end': '2026-12-02'}
        body = None
        if path.endswith('/evidence-review') and method == 'PUT':
            body = payload()
        elif path.endswith('/measurement-baseline') and method == 'POST':
            body = {'report_id': 'offline'}
        elif path.endswith('/review') and method == 'POST':
            body = dict(expected_hash='a'*64, decision='needs_changes', human_confirmed=True,
                        reason='Offline guard test', checklist={k: True for k in ReviewChecklist.model_fields},
                        public_sources=[{'url': 'https://matbao.net/test', 'last_checked': '2026-12-01'}])
        response = _req(app, method, path, params=query, json=body)
        assert response.status_code in (403, 404), (key, response.status_code, response.text)
        checked.append(key)
    assert len(checked) == 47


@pytest.mark.parametrize('family', ['cdp', 'evaluation', 'evidence', 'review', 'baseline'])
def test_helper_leaf_bypass_is_detected(guarded_db, monkeypatch, family):
    from app.cdp import routes as cdp
    from app.geo_evaluations import service as evaluation
    from app.api.routes import content_planner as planner
    helpers = {'cdp': cdp.scope, 'evaluation': evaluation.access,
               'evidence': planner._evidence_item, 'review': planner._draft_review_item,
               'baseline': planner._measurement_item}
    helper = helpers[family]
    # Use a permitted internal admin, so independent pilot restrictions cannot
    # mask removal of the guard. Inject a denying leaf at the actual guard seam.
    user = SimpleNamespace(id=99, role='admin', account_id=1, workspace_ids=[], is_active=True)
    args = ([2], user, guarded_db) if family == 'evaluation' else (
        (guarded_db, user, 2) if family == 'cdp' else (guarded_db, user, 2, 987))
    assert _explicit_helper_guard(helper)
    helper(*args)
    owner = evaluation if family == 'evaluation' else cdp
    def deny(*args):
        raise HTTPException(403, 'isolated guard negative control')
    monkeypatch.setattr(owner, 'assert_workspace_access', deny)
    with pytest.raises(HTTPException) as error:
        helper(*args)
    assert error.value.status_code == 403
    monkeypatch.setattr(owner, 'assert_workspace_access', lambda *a: None)
    assert not _explicit_helper_guard(helper)
    helper(*args)


def test_catalog_closure_bypass_is_detected(guarded_db):
    from app.backlink_catalog.router import create_router
    from app.models.database import get_db
    from app.middleware.auth_middleware import get_current_user_or_api_key
    def check(guard):
        router = create_router(get_db, get_current_user_or_api_key, guard)
        app = _app([(router, '')], ADMIN_B, guarded_db)
        route = next(r for path, r in _api_routes(app.routes) if path.endswith('/entries'))
        return _has_guard(route), _req(app, 'GET', '/api/v1/backlink-catalog/2/entries')
    recognized, response = check(assert_workspace_access)
    assert recognized and response.status_code == 404
    recognized, response = check(lambda *a: None)
    assert not recognized and response.status_code == 200


def test_helper_ast_requires_real_unconditional_call(monkeypatch):
    from app.cdp import routes as cdp
    import inspect
    original = inspect.getsource
    source = original(cdp.scope)
    for replacement in ("# assert_workspace_access(workspace_id, user, db)",
                        "if False: assert_workspace_access(workspace_id, user, db)",
                        "assert_workspace_access(1, user, db)"):
        altered = source.replace('assert_workspace_access(workspace_id, user, db)', replacement)
        monkeypatch.setattr(inspect, 'getsource', lambda obj: altered if obj is cdp.scope else original(obj))
        assert not _explicit_helper_guard(cdp.scope)
