"""Isolated HTTP and SQLite; actual existing workspace guard, no app startup."""
import pytest
from sqlalchemy import select, func
from app.backlink_catalog.draft_models import metadata, TABLES, DraftRevision, DraftEvent
from app.backlink_catalog.models import Entry, Batch, Reference
from app.backlink_catalog import draft_service
from app.backlink_catalog.draft_contracts import DraftWrite
from test_backlink_brand_profiles import env, put, data


@pytest.fixture
def workflow(env):
    metadata.create_all(env.engine, tables=TABLES)
    assert put(env).status_code == 200
    with env.sessions.begin() as db:
        db.add(Batch(id='batch', workspace_id=1, actor_id=7, revision=0,
            fingerprint='a'*64, payload=[], report={}, expires_at=9999999999, status='applied'))
        db.flush()
        db.add(Entry(id='entry', workspace_id=1, platform_id='test', normalized_url='https://directory.example.test/',
            batch_id='batch', payload={'reviewed':'fixture'}, fingerprint='a'*64, version=1))
    return env


def payload(expected=0):
    return dict(expected_version=expected, entry_id='entry', entry_version=1, brand_version=1,
        content=dict(title='Manual title', short_description='Manual short', body='Manual body',
            target_url='https://brand.example.test/', language='vi', claims=[], sources=[]))


def base(w=1): return f'/api/v1/backlink-catalog/{w}/drafts'


def create(e):
    r=e.client.post(base(),json=payload()); assert r.status_code==200,r.text
    return r.json()


def decision(e,p,kind='approved',sequence=1,token='decision_token_01'):
    return e.client.post(base()+'/'+p['id']+'/decisions',json=dict(version=1, expected_sequence=sequence,
        decision=kind, source='Manual review proposal', idempotency_key=token))


def action(e,p,sequence=2,token='action_token_0001'):
    return e.client.post(base()+'/'+p['id']+'/actions',json=dict(version=1,expected_sequence=sequence,
        action='manually_submitted',source='Operator report',source_url='https://directory.example.test/page',idempotency_key=token))


def test_exact_approval_edit_history_retry_and_readback(workflow):
    e=workflow; p=create(e)
    assert action(e,p,1).status_code==409
    approved=decision(e,p); assert approved.status_code==200,approved.text
    assert approved.json()['content_digest']==p['digest']
    first=action(e,p); assert first.status_code==200
    assert action(e,p).json()==first.json()
    assert action(e,p,3).status_code==409
    revised=e.client.put(base()+'/'+p['id'],json=payload(1)); assert revised.status_code==200
    assert revised.json()['decision']=='draft'
    assert action(e,p).json()==first.json()  # replay returns old event only
    assert action(e,p,4,'action_token_0002').status_code==409
    old=e.client.get(base()+'/'+p['id']+'/versions/1').json()
    assert old['content']==p['content'] and old['decision']=='historical'
    with e.sessions() as db:
        assert db.scalar(select(func.count()).select_from(DraftRevision))==2
        assert db.scalar(select(func.count()).select_from(Reference))==2
        assert db.scalar(select(func.count()).select_from(DraftEvent))==4
        assert draft_service.read(db,1,p['id'])['version']==2


@pytest.mark.parametrize('role',['viewer','editor','admin','superadmin'])
def test_roles_actor_tenant(workflow,role):
    e=workflow; p=create(e); e.state.user.role=role
    assert e.client.get(base()+'/'+p['id']).status_code==200
    assert e.client.post(base(),json=payload()).status_code==(200 if role in ('admin','superadmin') else 403)
    assert decision(e,p).status_code==(200 if role in ('admin','superadmin') else 403)
    assert e.client.get(base(2)+'/'+p['id']).status_code==(404 if role in ('admin','superadmin') else 403)
    spoof=payload(); spoof['actor_id']=99
    assert e.client.post(base(),json=spoof).status_code in (403,422)
    assert p['actor_id']==7


@pytest.mark.parametrize('change',['brand','catalog'])
def test_stale_dependencies_require_revision(workflow,change):
    e=workflow; p=create(e); assert decision(e,p).status_code==200
    if change=='brand': assert put(e,data(1)).status_code==200
    else:
        with e.sessions.begin() as db:
            entry=db.get(Entry,'entry'); entry.version=2
    assert e.client.get(base()+'/'+p['id']).json()['stale'] is True
    assert action(e,p).status_code==409
    assert decision(e,p,sequence=2,token='decision_token_02').status_code==409
    update=payload(1); update['brand_version' if change=='brand' else 'entry_version']=2
    assert e.client.put(base()+'/'+p['id'],json=update).status_code==200


def test_rejected_and_manual_evidence_never_verified(workflow):
    e=workflow; p=create(e); assert decision(e,p,'rejected').status_code==200
    assert action(e,p).status_code==409
    url=base()+'/'+p['id']
    r=e.client.post(url+'/observations',json=dict(expected_sequence=2,version=1,state='present',
        source='Operator inspected page',source_url='https://directory.example.test/page',idempotency_key='evidence_token_01'))
    assert r.status_code==200,r.text
    assert r.json()['method']=='operator_claimed' and r.json()['verification']=='unverified'
    assert e.client.get(url).json()['observation']=='unknown'
    assert len(e.client.get(url+'/history').json())==3
    assert e.client.get(url+'/history?limit=101').status_code==422


def test_transaction_ownership_and_immutable_history(workflow):
    e=workflow
    with e.sessions() as db:
        p=draft_service.write(db,1,7,DraftWrite.model_validate(payload())); db.rollback()
    assert e.client.get(base()+'/'+p['id']).status_code==404
    p=create(e)
    with e.sessions() as db:
        r=db.get(DraftRevision,(p['id'],1)); r.digest='b'*64
        with pytest.raises(ValueError,match='immutable'): db.flush()
        db.rollback()
    with e.sessions() as db:
        db.delete(db.get(Entry,'entry'))
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError): db.flush()
        db.rollback()


@pytest.mark.parametrize('field,value',[('title','<script>'),('body','x'*8001),('language','bad tag'),('claims',['x']*21),('target_url','http://127.0.0.1/')])
def test_strict_caps(workflow,field,value):
    d=payload(); d['content'][field]=value
    assert workflow.client.post(base(),json=d).status_code==422


def test_actual_catalog_rollback_reference_guard(workflow):
    from test_backlink_persistence import f
    from app.backlink_catalog import service as catalog
    from app.backlink_catalog.contracts import Apply
    from app.backlink_catalog.service import Conflict
    e=workflow
    with e.sessions.begin() as db:
        db.delete(db.get(Entry,'entry'))
        db.flush()
        batch=catalog.preview(db,1,7,[f.entry()])
        batch=catalog.apply(db,1,7,batch.id,Apply(expected_revision=batch.revision,
            fingerprint=batch.fingerprint,idempotency_token='real_catalog_001',selected_rows=[1]))
        entry=db.scalar(select(Entry).where(Entry.batch_id==batch.id))
        d=payload(); d['entry_id']=entry.id
        p=draft_service.write(db,1,7,DraftWrite.model_validate(d))
        batch_id=batch.id
    with e.sessions() as db:
        with pytest.raises(Conflict,match='entry_referenced'):
            catalog.rollback(db,1,7,batch_id,1)
        db.rollback()
    assert e.client.get(base()+'/'+p['id']).status_code==200


def test_cas_miss_rolls_back_every_append(workflow,monkeypatch):
    from app.backlink_catalog.service import Conflict
    e=workflow; p=create(e)
    def fail(*args,**kwargs): raise Conflict('stale_draft_sequence')
    monkeypatch.setattr(draft_service,'advance',fail)
    assert decision(e,p).status_code==409
    with e.sessions() as db:
        assert db.scalar(select(func.count()).select_from(DraftEvent))==1
    assert e.client.get(base()+'/'+p['id']).json()['decision']=='draft'
