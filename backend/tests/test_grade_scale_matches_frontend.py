"""
Thang chấm hạng ở giao diện phải KHỚP thang của backend.

Trước bản vá có BA thang cùng chấm một loại điểm 0-100:

    nơi                         A+    A     B     C     D
    backend _score_to_grade     >=95  >=85  >=70  >=50  >=30
    audit/page.tsx (emoji)      >=90  >=70   -    >=50   -
    seo-audit/page.tsx (chữ)    >=90  >=80  >=70  >=50   -

Nên điểm 82 hiện "A" ở trang SEO Audit trong khi backend gọi là "B", còn ở
trang Audit thì emoji nói 🟡 Good cạnh chữ "B". Giao diện nay dùng chung
frontend/src/lib/score-grade.ts; test này giữ cho nó không lệch lại.

Đây là test ĐỌC MÃ chứ không gọi hàm — hai ngôn ngữ khác nhau, không có cách
nào chạy TypeScript từ pytest mà không kéo cả Node vào.

Run:
    cd backend && python -m pytest tests/test_grade_scale_matches_frontend.py -v
"""

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

FRONTEND_FILE = os.path.normpath(
    os.path.join(
        os.path.dirname(__file__), "..", "..",
        "frontend", "src", "lib", "score-grade.ts",
    )
)


def _frontend_thresholds() -> list[tuple[int, str]]:
    """Đọc [(mốc, hạng)] từ scoreToGrade() trong score-grade.ts."""
    with open(FRONTEND_FILE, encoding="utf-8") as fh:
        src = fh.read()
    body = src.split("export function scoreToGrade", 1)
    assert len(body) == 2, "không tìm thấy scoreToGrade trong score-grade.ts"
    body = body[1].split("\n}", 1)[0]
    pairs = re.findall(r'if \(s >= (\d+)\) return "([A-F+]+)";', body)
    return [(int(n), g) for n, g in pairs]


def _backend_grade(score: int) -> str:
    from app.services.technical_auditor import TechnicalAuditor
    return TechnicalAuditor._score_to_grade(score)


class TestFrontendUsesTheBackendScale:
    def test_the_file_still_exists_where_the_frontend_imports_it(self):
        # Đổi tên/di chuyển tệp mà quên test này thì phải đỏ, không im lặng bỏ qua.
        assert os.path.isfile(FRONTEND_FILE), FRONTEND_FILE

    def test_every_threshold_matches(self):
        fe = _frontend_thresholds()
        assert fe, "không đọc được mốc nào — có thể scoreToGrade đã đổi cách viết"
        for cutoff, grade in fe:
            assert _backend_grade(cutoff) == grade, (
                f"điểm {cutoff}: giao diện chấm {grade}, backend chấm "
                f"{_backend_grade(cutoff)}"
            )

    def test_the_frontend_covers_every_grade_the_backend_can_give(self):
        fe_grades = {g for _, g in _frontend_thresholds()}
        be_grades = {_backend_grade(s) for s in range(0, 101)}
        # F là nhánh mặc định (không có `if`), nên không nằm trong danh sách mốc.
        assert be_grades - fe_grades <= {"F"}, (
            f"backend còn chấm hạng mà giao diện không có: {be_grades - fe_grades}"
        )

    @pytest.mark.parametrize("score,expected", [
        (100, "A+"), (95, "A+"), (94, "A"), (85, "A"), (84, "B"),
        (82, "B"),   # <- chính điểm từng hiện "A" ở SEO Audit
        (70, "B"), (69, "C"), (50, "C"), (49, "D"), (30, "D"), (29, "F"), (0, "F"),
    ])
    def test_the_two_sides_agree_at_every_boundary(self, score, expected):
        assert _backend_grade(score) == expected
        fe = _frontend_thresholds()
        got = next((g for cut, g in fe if score >= cut), "F")
        assert got == expected, f"điểm {score}: giao diện chấm {got}"
