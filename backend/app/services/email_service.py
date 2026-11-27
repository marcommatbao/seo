"""
GenSeo AI — Gửi email qua SMTP của Mắt Bão  ★ SaaS Phase 4
==========================================================
send_email(...) → True nếu đã giao cho máy chủ SMTP, False nếu chưa cấu hình / lỗi.
Không bao giờ ném lỗi ra luồng đăng ký: chưa gửi được mail thì link xác minh /
lời mời vẫn lấy được ở Console tài khoản khách (superadmin gửi tay).
Mẫu thư là bản nháp — BA duyệt câu chữ.
"""
from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

logger = logging.getLogger(__name__)


def smtp_configured() -> bool:
    from app.config import get_settings
    s = get_settings()
    return bool(s.SMTP_HOST and s.SMTP_FROM)


def _send_sync(to: str, subject: str, text: str, html: str) -> bool:
    from app.config import get_settings
    s = get_settings()
    if not smtp_configured():
        logger.warning("SMTP chưa cấu hình — không gửi được email '%s'", subject)
        return False
    msg = EmailMessage()
    msg["From"] = s.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    try:
        if s.SMTP_SSL:
            with smtplib.SMTP_SSL(s.SMTP_HOST, s.SMTP_PORT, timeout=20,
                                  context=ssl.create_default_context()) as c:
                if s.SMTP_USER:
                    c.login(s.SMTP_USER, s.SMTP_PASSWORD or "")
                c.send_message(msg)
        else:
            with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=20) as c:
                if s.SMTP_STARTTLS:
                    c.starttls(context=ssl.create_default_context())
                if s.SMTP_USER:
                    c.login(s.SMTP_USER, s.SMTP_PASSWORD or "")
                c.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Gửi email '%s' thất bại: %s", subject, type(exc).__name__)
        return False


async def send_email(to: str, subject: str, text: str, html: str) -> bool:
    return await asyncio.to_thread(_send_sync, to, subject, text, html)


def _layout(title: str, body_html: str, cta_text: str, cta_url: str) -> str:
    return f"""<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#1f2937">
<h2 style="color:#0f766e">{escape(title)}</h2>
{body_html}
<p style="margin:24px 0"><a href="{escape(cta_url)}" style="background:#14b8a6;color:#0f1115;padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:bold">{escape(cta_text)}</a></p>
<p style="font-size:12px;color:#6b7280">Nếu nút không bấm được, dán đường dẫn này vào trình duyệt:<br>{escape(cta_url)}</p>
<p style="font-size:12px;color:#6b7280">GenSeo AI — Công ty Cổ phần Mắt Bão</p></div>"""


async def send_verification_email(to: str, company: str, link: str) -> bool:
    text = (f"Chào bạn,\n\nCảm ơn bạn đã đăng ký dùng thử GenSeo AI cho {company}.\n"
            f"Mở đường dẫn sau để xác minh email (hiệu lực 72 giờ):\n{link}\n\n"
            "Nếu bạn không đăng ký, hãy bỏ qua email này.")
    html = _layout("Xác minh email để bắt đầu dùng thử",
                   f"<p>Cảm ơn bạn đã đăng ký dùng thử GenSeo AI cho <b>{escape(company)}</b>.</p>"
                   "<p>Đường dẫn có hiệu lực 72 giờ. Nếu bạn không đăng ký, hãy bỏ qua email này.</p>",
                   "Xác minh email", link)
    return await send_email(to, "Xác minh email — GenSeo AI", text, html)


async def send_already_registered_email(to: str, login_url: str) -> bool:
    text = (f"Email này đã có tài khoản GenSeo AI. Đăng nhập tại: {login_url}\n"
            "Nếu quên mật khẩu, liên hệ quản trị viên tài khoản của bạn.")
    html = _layout("Bạn đã có tài khoản GenSeo AI",
                   "<p>Ai đó (có thể là bạn) vừa đăng ký dùng thử bằng email này, nhưng email đã có tài khoản.</p>",
                   "Đăng nhập", login_url)
    return await send_email(to, "Bạn đã có tài khoản GenSeo AI", text, html)


async def send_invite_email(to: str, inviter: str, company: str, link: str) -> bool:
    text = (f"{inviter} mời bạn tham gia tài khoản GenSeo AI của {company}.\n"
            f"Mở đường dẫn sau để đặt mật khẩu (hiệu lực 72 giờ):\n{link}")
    html = _layout("Lời mời tham gia GenSeo AI",
                   f"<p><b>{escape(inviter)}</b> mời bạn tham gia tài khoản GenSeo AI của <b>{escape(company)}</b>.</p>"
                   "<p>Đường dẫn có hiệu lực 72 giờ.</p>",
                   "Nhận lời mời", link)
    return await send_email(to, f"Lời mời tham gia GenSeo AI — {company}", text, html)
