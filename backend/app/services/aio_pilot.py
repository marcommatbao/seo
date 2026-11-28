"""Offline pilot proposals; no DB, provider calls or mutable cache."""
import hashlib
import json
import re
from urllib.parse import urlsplit, urlunsplit
from app.schemas.aio_pilot import Capability, PilotManifest, PilotPreview, PilotPrompt, PilotService, SourceObservation

_PROMPT_ROWS = (('domain_registration',
  'individual',
  ('Đăng ký tên miền cá nhân cần gì?',
   'Nhà đăng ký nào nên cân nhắc cho blog cá nhân ở Việt Nam?',
   'Cần kiểm tra gì trước khi đăng ký tên miền Mắt Bão?'),
  ('What is needed to register a personal domain in Vietnam?',
   'Which registrars should a personal blogger in Vietnam consider?',
   'What should I check before registering a Mat Bao domain?')),
 ('domain_registration',
  'business',
  ('Doanh nghiệp quản lý vòng đời tên miền thế nào?',
   'Nhà đăng ký nào phù hợp doanh nghiệp Việt Nam?',
   'Cần hỏi gì về gia hạn tên miền Mắt Bão cho doanh nghiệp?'),
  ('How should a business manage its domain lifecycle?',
   'Which registrars should a Vietnamese business consider?',
   'What should a business ask about Mat Bao domain renewals?')),
 ('vibe_hosting',
  'individual',
  ('Đưa ứng dụng do AI tạo lên mạng cần chuẩn bị gì?',
   'Dịch vụ nào phù hợp triển khai ứng dụng AI-generated cho cá nhân tại Việt Nam?',
   'Cần kiểm tra runtime, dữ liệu bền và giới hạn nào của Vibe Hosting Mắt Bão?'),
  ('What is needed to deploy an AI-generated app?',
   'Which services should an individual in Vietnam consider for deploying an AI-generated app?',
   'Which runtimes, persistent storage and limits should I verify for Mat Bao Vibe Hosting?')),
 ('vibe_hosting',
  'business',
  ('Nhóm nghiệp vụ triển khai công cụ nội bộ do AI tạo cần kiểm soát gì?',
   'Dịch vụ nào phù hợp đưa công cụ nội bộ AI-generated lên web cho doanh nghiệp Việt Nam?',
   'Doanh nghiệp cần xác minh bảo mật, backup và điều kiện hỗ trợ nào của Vibe Hosting Mắt Bão?'),
  ('What controls does a business team need when deploying an AI-generated internal tool?',
   'Which services should a Vietnamese business consider for deploying an AI-generated internal web tool?',
   'What security, backup and support terms should a business verify for Mat Bao Vibe Hosting?')),
 ('cloud_hosting',
  'individual',
  ('Cloud hosting khác hosting thông thường thế nào cho website cá nhân?',
   'Cloud hosting nào nên cân nhắc cho dự án cá nhân ở Việt Nam?',
   'Cần kiểm tra gì trước khi dùng Cloud Hosting Mắt Bão cho dự án cá nhân?'),
  ('How does cloud hosting differ for a personal website?',
   'Which cloud hosting services should a personal project in Vietnam consider?',
   'What should I verify before using Mat Bao Cloud Hosting for a personal project?')),
 ('cloud_hosting',
  'business',
  ('Doanh nghiệp đánh giá tài nguyên cloud hosting thế nào?',
   'Nhà cung cấp cloud hosting nào nên cân nhắc cho doanh nghiệp Việt Nam?',
   'Cần đánh giá Cloud Hosting Mắt Bão theo tiêu chí vận hành nào?'),
  ('How should a business assess cloud hosting resources?',
   'Which cloud hosting providers should a Vietnamese business consider?',
   'Which operational criteria should be checked for Mat Bao Cloud Hosting?')),
 ('ssl',
  'individual',
  ('Website cá nhân cần loại SSL nào?',
   'Dịch vụ SSL nào nên cân nhắc cho website cá nhân ở Việt Nam?',
   'Cần hỏi gì trước khi mua SSL Mắt Bão cho website cá nhân?'),
  ('Which SSL certificate type does a personal website need?',
   'Which SSL services should a personal website owner in Vietnam consider?',
   'What should I ask before buying Mat Bao SSL for a personal website?')),
 ('ssl',
  'business',
  ('Doanh nghiệp chọn mức xác thực SSL thế nào?',
   'Dịch vụ SSL nào nên cân nhắc cho doanh nghiệp Việt Nam?',
   'Cần xác minh cấp và gia hạn SSL Mắt Bão thế nào?'),
  ('How should a business choose SSL validation levels?',
   'Which SSL services should a Vietnamese business consider?',
   'How should I verify Mat Bao SSL issuance and renewal?')))

_SERVICES = (
    ("domain_registration", "https://www.matbao.net/ten-mien/dang-ky-ten-mien"),
    ("vibe_hosting", "https://www.matbao.net/hosting/vibe-hosting"),
    ("cloud_hosting", "https://www.matbao.net/hosting/cloud-hosting"),
    ("ssl", "https://www.matbao.net/bao-mat-website/chung-chi-ssl"),
)


def canonical_url(raw: str) -> str:
    """Comparison only, NOT fetch/SSRF authorization.

    IDNA host, default ports and fragments normalized. Preserve query/path;
    no tracking stripping, redirects or aliases without verification in v1.
    """
    if not raw or re.search(r"[\s\\\x00-\x1f\x7f]", raw):
        raise ValueError("Invalid URL characters")
    parsed = urlsplit(raw)
    if parsed.scheme.lower() not in ("https", "http") or not parsed.hostname:
        raise ValueError("Absolute HTTP(S) URL required")
    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError("Credentials forbidden")
    host = parsed.hostname.encode("idna").decode("ascii").lower()
    if not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in host.split(".")):
        raise ValueError("Invalid DNS host")
    port = parsed.port
    scheme = parsed.scheme.lower()
    if port is not None and port != {"http": 80, "https": 443}[scheme]:
        raise ValueError("Nonstandard port")
    return urlunsplit((scheme, host, parsed.path or "/", parsed.query, ""))


def match_reference(raw: str, target: str) -> str:
    """Raw reference remains in observation; classify exact page separately."""
    try:
        reference, expected = canonical_url(raw), canonical_url(target)
    except (ValueError, UnicodeError):
        return "invalid"
    if urlsplit(reference).hostname not in ("matbao.net", "www.matbao.net"):
        return "unrelated"
    return "exact_page" if reference == expected else "allowed_host"


def canonical_manifest_hash(payload: dict) -> str:
    content = {k: v for k, v in payload.items() if k not in ("content_hash", "cohort_version")}
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def build_manifest() -> PilotManifest:
    prompts = []
    for service, audience, vi, en in _PROMPT_ROWS:
        for language, texts in (("vi", vi), ("en", en)):
            for intent, text in zip(("informational", "commercial", "branded_evaluation"), texts):
                prompts.append(PilotPrompt(
                    id=f"{service}.{audience}.{language}.{intent}", service=service,
                    audience=audience, language=language, intent=intent,
                    brand_class="branded" if intent == "branded_evaluation" else "unbranded", text=text))
    diagnostics = tuple(PilotPrompt(
        id=f"{key}.diagnostic.{language}", service=key, audience="diagnostic",
        language=language, intent="url_diagnostic", brand_class="url_seeded",
        text=(f"Với URL {url}, tóm tắt dữ kiện có nguồn và nêu điều chưa biết." if language == "vi"
              else f"For {url}, summarize sourced facts and state what is unknown."))
        for key, url in _SERVICES for language in ("vi", "en"))
    capabilities = tuple(Capability(
        surface=surface, method=method, purpose="consumer_measurement", access_status="unknown",
        gate="Verify method, access, locale, terms and budget before activation")
        for surface, method in (("google_ai_overviews", "serp_api"), ("google_ai_mode", "serp_api"),
                                ("chatgpt_consumer", "consumer_capture"), ("gemini_consumer", "consumer_capture"),
                                ("perplexity_consumer", "manual_capture")))
    capabilities += tuple(Capability(
        surface=surface, method="model_api", purpose="api_diagnostic", access_status="unknown",
        gate="Existing adapter only; access unverified; never consumer UI evidence")
        for surface in ("openai_api", "gemini_api", "perplexity_sonar_api"))
    capabilities += (Capability(surface="consumer_ui_via_model_api", method="model_api",
        purpose="consumer_measurement", access_status="unsupported",
        gate="Model API completion cannot establish consumer UI behavior"),)
    manifest = PilotManifest(
        cohort_version="pending", content_hash="pending",
        services=tuple(PilotService(key=k, target_url=u) for k, u in _SERVICES),
        core_prompts=tuple(prompts), url_diagnostics=diagnostics, capabilities=capabilities,
        source_observation=SourceObservation(status="missing", reason="No measurement executed"))
    digest = canonical_manifest_hash(manifest.model_dump(mode="json"))
    return manifest.model_copy(update={"content_hash": digest, "cohort_version": "m0-proposal-" + digest})


def preview(workspace_id: int) -> PilotPreview:
    return PilotPreview(workspace_id=workspace_id, manifest=build_manifest())
