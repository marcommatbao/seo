"""GSC opportunity queue (P2) — chỉ tính từ dữ liệu Search Console THẬT đã lưu.

Mọi ngưỡng so sánh lấy từ CHÍNH website (trung vị CTR theo nhóm vị trí), không dùng
đường cong CTR "chuẩn ngành" tự đặt. Không có dữ liệu → status no_data, không trả số 0.

Run:
    cd backend && DATABASE_URL=sqlite:///./p2test.db JWT_SECRET_KEY=test \
        python -m pytest tests/test_gsc_opportunities.py -v
"""
from datetime import datetime, timedelta

import pytest


@pytest.fixture()
def db(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.models.database import Base
    from app.models.gsc_command_center import KeywordSnapshot
    from app.models.workspace import Workspace

    engine = create_engine(f"sqlite:///{tmp_path}/opp.db")
    Base.metadata.create_all(bind=engine, tables=[Workspace.__table__, KeywordSnapshot.__table__])
    session = sessionmaker(bind=engine)()
    session.add(Workspace(id=1, name="MB", site_url="https://www.matbao.net"))
    session.add(Workspace(id=2, name="Other", site_url="https://other.vn"))
    session.commit()
    yield session
    session.close()


NOW = datetime(2026, 11, 9, 9, 0, 0)


def add(db, keyword, url, *, ctr, position, impressions=100, clicks=1, ws=1, when=NOW):
    from app.models.gsc_command_center import KeywordSnapshot
    db.add(KeywordSnapshot(workspace_id=ws, keyword=keyword, url=url, clicks=clicks,
                           impressions=impressions, ctr=ctr, position=position, snapshot_date=when))
    db.commit()


def build(db, ws=1):
    from app.services.gsc_opportunities import build_opportunities
    return build_opportunities(db, ws)


def test_no_data_is_reported_as_no_data_not_zeros(db):
    out = build(db)
    assert out["status"] == "no_data"
    assert out["snapshot_date"] is None
    assert out["low_ctr"] == out["striking_distance"] == out["cannibalization"] == []
    assert out["message"]


def test_low_ctr_flags_only_rows_below_the_sites_own_median(db):
    # Nhóm vị trí 1–3, 5 dòng, CTR 2/4/6/8/10 → trung vị 6 → chỉ 2 và 4 bị gắn cờ.
    for i, ctr in enumerate([2.0, 4.0, 6.0, 8.0, 10.0]):
        add(db, f"kw{i}", f"https://www.matbao.net/p{i}", ctr=ctr, position=2.0)
    out = build(db)
    flagged = sorted(r["ctr"] for r in out["low_ctr"])
    assert flagged == [2.0, 4.0]
    for r in out["low_ctr"]:
        assert r["data_source"] == "gsc_search_analytics"
        assert r["snapshot_date"] == NOW.date().isoformat()
        assert "trung vị" in r["reason"]


def test_bucket_with_fewer_than_five_rows_is_skipped_and_reported(db):
    for i, ctr in enumerate([1.0, 9.0, 9.0, 9.0]):  # chỉ 4 dòng ở nhóm 4–6
        add(db, f"kw{i}", f"https://www.matbao.net/p{i}", ctr=ctr, position=5.0)
    out = build(db)
    assert out["low_ctr"] == []
    skipped = {tuple(s["bucket"]): s["rows"] for s in out["skipped_buckets"]}
    assert skipped[(4, 6)] == 4


def test_rows_below_impression_threshold_are_ignored(db):
    from app.services.gsc_opportunities import IMPRESSION_THRESHOLD
    for i, ctr in enumerate([2.0, 4.0, 6.0, 8.0, 10.0]):
        add(db, f"kw{i}", f"https://www.matbao.net/p{i}", ctr=ctr, position=2.0,
            impressions=IMPRESSION_THRESHOLD - 1)
    out = build(db)
    assert out["low_ctr"] == []


def test_striking_distance_boundaries(db):
    add(db, "at10", "https://www.matbao.net/a", ctr=1, position=10.0)
    add(db, "at10_1", "https://www.matbao.net/b", ctr=1, position=10.1)
    add(db, "at20", "https://www.matbao.net/c", ctr=1, position=20.0)
    add(db, "at20_1", "https://www.matbao.net/d", ctr=1, position=20.1)
    names = {r["keyword"] for r in build(db)["striking_distance"]}
    assert names == {"at10_1", "at20"}


def test_cannibalization_groups_normalized_keyword(db):
    add(db, "Hosting  Giá Rẻ", "https://www.matbao.net/hosting", ctr=1, position=4)
    add(db, "hosting giá rẻ", "https://www.matbao.net/blog/hosting", ctr=1, position=9)
    add(db, "tên miền", "https://www.matbao.net/ten-mien", ctr=1, position=3)
    groups = build(db)["cannibalization"]
    assert len(groups) == 1
    assert groups[0]["keyword"] == "hosting giá rẻ"
    assert {u["url"] for u in groups[0]["urls"]} == {
        "https://www.matbao.net/hosting", "https://www.matbao.net/blog/hosting"}


def test_only_the_latest_batch_is_used(db):
    old = NOW - timedelta(days=3)
    add(db, "dup", "https://www.matbao.net/old", ctr=1, position=15, when=old)
    add(db, "dup", "https://www.matbao.net/new", ctr=1, position=15)
    out = build(db)
    assert out["snapshot_date"] == NOW.date().isoformat()
    assert out["rows_in_batch"] == 1
    assert out["cannibalization"] == []  # URL cũ thuộc lô cũ, không được trộn
    assert [r["url"] for r in out["striking_distance"]] == ["https://www.matbao.net/new"]


def test_other_workspaces_rows_never_leak(db):
    add(db, "x", "https://other.vn/x", ctr=1, position=15, ws=2)
    assert build(db, ws=1)["status"] == "no_data"
