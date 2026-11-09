"""
GenSeo AI — Policy Preset Library  (Phase 7)
============================================
Built-in presets: static Python dicts, no DB.
Users can "materialize" a preset into a WorkspaceTemplate for editing and reuse.

Policy structure (used in WorkspaceTemplate.policy):
{
  "discovery": {
    "robots_required": bool,
    "sitemap_required": bool,
    "link_headers":          "required" | "optional" | "off",
    "markdown_negotiation":  "required" | "optional" | "off",
  },
  "content_signal": {
    "ai_train": "yes" | "no",
    "search":   "yes" | "no",
    "ai_input": "yes" | "no",
  },
  "api_auth": {
    "api_catalog":      "required" | "optional" | "off",
    "oauth_discovery":  "required" | "optional" | "off",
    "oauth_protected":  "required" | "optional" | "off",
    "auth_md":          "required" | "optional" | "off",
  },
  "agent_platform": {
    "agent_skills": "required" | "optional" | "off",
    "mcp_card":     "required" | "optional" | "off",
    "web_bot_auth": "required" | "optional" | "off",
  },
  "monitoring": {
    "scan_frequency":   "30min" | "hourly" | "6h" | "daily" | "weekly",
    "alert_severity":   "low" | "medium" | "high",
    "baseline_on_audit": bool,
  },
  "apply": {
    "mode": "generate_only" | "assisted_apply" | "dev_task_only",
  },
}
"""
from __future__ import annotations

# ─── Issue key → which policy path controls its priority ────────────────────
# Used by rollout engine to decide which issues are "in scope" for a given template.
ISSUE_POLICY_PATH: dict[str, tuple[str, str]] = {
    "robots_content_signal":      ("discovery",       "robots_required"),
    "sitemap":                    ("discovery",       "sitemap_required"),
    "link_headers":               ("discovery",       "link_headers"),
    "markdown_negotiation":       ("discovery",       "markdown_negotiation"),
    "api_catalog":                ("api_auth",        "api_catalog"),
    "openid_config":              ("api_auth",        "oauth_discovery"),
    "oauth_as":                   ("api_auth",        "oauth_discovery"),
    "oauth_protected":            ("api_auth",        "oauth_protected"),
    "auth_md":                    ("api_auth",        "auth_md"),
    "agent_skills":               ("agent_platform",  "agent_skills"),
    "mcp_server_card":            ("agent_platform",  "mcp_card"),
    "http_msg_sig":               ("agent_platform",  "web_bot_auth"),
}

# Issue key → generator key (used by rollout engine to generate files)
ISSUE_GENERATOR_KEY: dict[str, str | None] = {
    "robots_content_signal": None,           # special: use patch_robots_content_signal()
    "api_catalog":           "api_catalog",
    "openid_config":         "openid_config",
    "oauth_as":              "oauth_as",
    "oauth_protected":       "oauth_protected",
    "auth_md":               "auth_md",
    "agent_skills":          "agent_skills",
    "mcp_server_card":       "mcp_server_card",
    "link_headers":          "link_headers",
    "markdown_negotiation":  "markdown_negotiation",
    "http_msg_sig":          "http_msg_sig",
}

# Connector operation that applies each issue type
ISSUE_CONNECTOR_OP: dict[str, str] = {
    "robots_content_signal": "patch_robots",
    "api_catalog":           "create_wellknown",
    "openid_config":         "create_wellknown",
    "oauth_as":              "create_wellknown",
    "oauth_protected":       "create_wellknown",
    "auth_md":               "create_auth_md",
    "agent_skills":          "create_wellknown",
}

# ─── Preset library ──────────────────────────────────────────────────────────

PRESET_LIBRARY: dict[str, dict] = {
    "content_minimal": {
        "key":         "content_minimal",
        "label":       "Content Site — Minimal",
        "site_type":   "content_site",
        "icon":        "📄",
        "description": "Yêu cầu cơ bản nhất cho trang nội dung. robots.txt + Content-Signal. Không thêm file phức tạp.",
        "tags":        ["blog", "news", "portfolio", "simple"],
        "use_when":    "Trang blog, tin tức, portfolio cơ bản — chưa có API hoặc tính năng agent.",
        "policy": {
            "discovery":      {"robots_required": True, "sitemap_required": True,
                               "link_headers": "optional", "markdown_negotiation": "optional"},
            "content_signal": {"ai_train": "no", "search": "yes", "ai_input": "no"},
            "api_auth":       {"api_catalog": "off", "oauth_discovery": "off",
                               "oauth_protected": "off", "auth_md": "optional"},
            "agent_platform": {"agent_skills": "off", "mcp_card": "off", "web_bot_auth": "off"},
            "monitoring":     {"scan_frequency": "daily", "alert_severity": "medium", "baseline_on_audit": True},
            "apply":          {"mode": "assisted_apply"},
        },
    },

    "content_ai_friendly": {
        "key":         "content_ai_friendly",
        "label":       "Content Site — AI-Friendly",
        "site_type":   "content_site",
        "icon":        "🤖",
        "description": "Mở cho AI search + summarization. Khuyến khích auth.md, markdown negotiation, ai_input.",
        "tags":        ["blog", "media", "docs", "ai-optimized"],
        "use_when":    "Trang muốn được AI index và trích dẫn. Phù hợp content marketing hướng AI.",
        "policy": {
            "discovery":      {"robots_required": True, "sitemap_required": True,
                               "link_headers": "optional", "markdown_negotiation": "optional"},
            "content_signal": {"ai_train": "no", "search": "yes", "ai_input": "yes"},
            "api_auth":       {"api_catalog": "off", "oauth_discovery": "off",
                               "oauth_protected": "off", "auth_md": "optional"},
            "agent_platform": {"agent_skills": "off", "mcp_card": "off", "web_bot_auth": "off"},
            "monitoring":     {"scan_frequency": "daily", "alert_severity": "medium", "baseline_on_audit": True},
            "apply":          {"mode": "assisted_apply"},
        },
    },

    "saas_api": {
        "key":         "saas_api",
        "label":       "SaaS / API Site",
        "site_type":   "saas_api",
        "icon":        "⚙️",
        "description": "Ứng dụng có API, OAuth, và service endpoint. Ưu tiên api-catalog, OIDC discovery, auth.",
        "tags":        ["saas", "api", "app", "oauth", "b2b"],
        "use_when":    "SaaS, web app có đăng nhập, REST/GraphQL API public hoặc có docs.",
        "policy": {
            "discovery":      {"robots_required": True, "sitemap_required": True,
                               "link_headers": "optional", "markdown_negotiation": "optional"},
            "content_signal": {"ai_train": "no", "search": "yes", "ai_input": "yes"},
            "api_auth":       {"api_catalog": "required", "oauth_discovery": "required",
                               "oauth_protected": "optional", "auth_md": "optional"},
            "agent_platform": {"agent_skills": "optional", "mcp_card": "off", "web_bot_auth": "off"},
            "monitoring":     {"scan_frequency": "6h", "alert_severity": "high", "baseline_on_audit": True},
            "apply":          {"mode": "assisted_apply"},
        },
    },

    "ai_tool": {
        "key":         "ai_tool",
        "label":       "AI Tool / Agent Platform",
        "site_type":   "ai_tool",
        "icon":        "🧠",
        "description": "MCP server, agent platform, LLM product. Ưu tiên agent-skills, MCP card, auth.md, api-catalog.",
        "tags":        ["ai", "mcp", "agent", "llm", "copilot"],
        "use_when":    "AI product, MCP server, chatbot platform, công cụ LLM-powered.",
        "policy": {
            "discovery":      {"robots_required": True, "sitemap_required": True,
                               "link_headers": "optional", "markdown_negotiation": "optional"},
            "content_signal": {"ai_train": "no", "search": "yes", "ai_input": "yes"},
            "api_auth":       {"api_catalog": "required", "oauth_discovery": "optional",
                               "oauth_protected": "optional", "auth_md": "required"},
            "agent_platform": {"agent_skills": "required", "mcp_card": "optional", "web_bot_auth": "optional"},
            "monitoring":     {"scan_frequency": "30min", "alert_severity": "high", "baseline_on_audit": True},
            "apply":          {"mode": "assisted_apply"},
        },
    },

    "conservative": {
        "key":         "conservative",
        "label":       "Conservative / Low-Risk",
        "site_type":   "conservative",
        "icon":        "🛡️",
        "description": "Tối thiểu nhất. robots.txt + sitemap cơ bản. Content-Signal bảo thủ. Không protocol nâng cao.",
        "tags":        ["minimal", "safe", "legacy", "unknown", "client"],
        "use_when":    "Site mới, stack chưa rõ, hoặc khách hàng ngại thay đổi. An toàn nhất.",
        "policy": {
            "discovery":      {"robots_required": True, "sitemap_required": True,
                               "link_headers": "off", "markdown_negotiation": "off"},
            "content_signal": {"ai_train": "no", "search": "yes", "ai_input": "no"},
            "api_auth":       {"api_catalog": "off", "oauth_discovery": "off",
                               "oauth_protected": "off", "auth_md": "off"},
            "agent_platform": {"agent_skills": "off", "mcp_card": "off", "web_bot_auth": "off"},
            "monitoring":     {"scan_frequency": "daily", "alert_severity": "low", "baseline_on_audit": True},
            "apply":          {"mode": "generate_only"},
        },
    },
}


def all_presets() -> list[dict]:
    return list(PRESET_LIBRARY.values())


def get_preset(key: str) -> dict | None:
    return PRESET_LIBRARY.get(key)


def suggest_preset(issues: list[dict], stack: str | None = None) -> dict:
    """
    Heuristic site-type detection → recommended preset.
    Returns {"recommended": key, "reason": str, "alternatives": [key, ...]}
    """
    keys = {(i.get("key") or i.get("issue_key") or "") for i in issues}

    has_agent   = bool(keys & {"agent_skills", "mcp_server_card", "http_msg_sig"})
    has_api     = bool(keys & {"api_catalog", "openid_config", "oauth_as", "oauth_protected"})
    has_auth_md = "auth_md" in keys
    has_content = bool(keys & {"robots_content_signal", "sitemap", "link_headers"})
    is_wp       = (stack or "").lower() in ("wordpress", "wp")

    if has_agent and has_api:
        return {"recommended": "ai_tool",
                "reason": "Phát hiện agent-skills + API checks — AI Tool preset phù hợp nhất",
                "alternatives": ["saas_api", "content_ai_friendly"]}
    if has_agent:
        return {"recommended": "ai_tool",
                "reason": "Phát hiện agent-skills / MCP checks",
                "alternatives": ["saas_api", "content_ai_friendly"]}
    if has_api:
        return {"recommended": "saas_api",
                "reason": "Phát hiện API/OAuth discovery checks",
                "alternatives": ["ai_tool", "content_ai_friendly"]}
    if has_content and is_wp:
        return {"recommended": "content_ai_friendly",
                "reason": "WordPress + content site — AI-Friendly preset tối ưu cho SEO",
                "alternatives": ["content_minimal", "conservative"]}
    if has_content:
        return {"recommended": "content_minimal",
                "reason": "Trang nội dung — Minimal preset là điểm bắt đầu tốt nhất",
                "alternatives": ["content_ai_friendly", "conservative"]}
    return {"recommended": "conservative",
            "reason": "Không đủ thông tin — Conservative preset an toàn nhất",
            "alternatives": ["content_minimal", "content_ai_friendly"]}


def policy_priority_for_issue(issue_key: str, policy: dict) -> str:
    """Return 'required' | 'optional' | 'off' for a given issue under a policy."""
    path = ISSUE_POLICY_PATH.get(issue_key)
    if not path:
        return "optional"
    group, field = path
    val = (policy.get(group) or {}).get(field)
    if val is True or val == "required":
        return "required"
    if val is False or val == "off" or val is None:
        return "off"
    return "optional"
