"""bcrypt 5 ném ValueError với mật khẩu > 72 byte. Schema cho tới 128 ký tự
(tiếng Việt có dấu 2-3 byte/ký tự) → trước đây đặt mật khẩu = 500, đăng nhập
bằng email không tồn tại = 500 trong khi email có thật = 401 (lộ email)."""
import pytest
from pydantic import ValidationError

from app.schemas.auth import ChangePasswordRequest, UserCreate, UserUpdate
from app.services.auth_service import AuthService

LONG = "Mật khẩu rất dài " * 5  # 85 ký tự, 120 byte


def test_verify_long_password_returns_false_not_raises():
    h = AuthService.get_password_hash("abcdefgh")
    assert AuthService.verify_password(LONG, h) is False


def test_login_unknown_and_known_email_behave_the_same():
    h = AuthService.get_password_hash("abcdefgh")
    assert AuthService.verify_password_or_dummy(LONG, None) is False
    assert AuthService.verify_password_or_dummy(LONG, h) is False


@pytest.mark.parametrize("build", [
    lambda: UserCreate(email="a@b.com", display_name="A", password=LONG),
    lambda: UserUpdate(password=LONG),
    lambda: ChangePasswordRequest(old_password="x", new_password=LONG),
])
def test_new_password_over_72_bytes_is_a_422_not_a_500(build):
    with pytest.raises(ValidationError):
        build()


def test_new_password_at_72_bytes_still_hashes():
    pw = "a" * 72
    UserCreate(email="a@b.com", display_name="A", password=pw)
    assert AuthService.verify_password(pw, AuthService.get_password_hash(pw))
