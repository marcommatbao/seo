"""
GenSeo AI — Contact Finder Service
====================================
Scrapes basic contact info (email, phone, social links) from a given domain.
Used by GEO Monitor "Find Contacts" action to help users build outreach lists.
"""

import re
import logging
from typing import Optional
from app.services.web_scraper import block_private_targets

logger = logging.getLogger(__name__)


class ContactFinderService:
    """Lightweight contact info scraper."""

    # Common pages to check for contact info
    CONTACT_PATHS = [
        "/",
        "/contact",
        "/lien-he",
        "/about",
        "/gioi-thieu",
        "/about-us",
    ]

    # Regex patterns
    EMAIL_PATTERN = re.compile(
        r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}',
        re.IGNORECASE
    )
    PHONE_PATTERN = re.compile(
        r'(?:(?:\+84|0)[\s.\-]?(?:\d[\s.\-]?){8,10})',
    )
    SOCIAL_PATTERNS = {
        "facebook": re.compile(r'https?://(?:www\.)?facebook\.com/[a-zA-Z0-9._\-]+', re.I),
        "linkedin": re.compile(r'https?://(?:www\.)?linkedin\.com/(?:in|company)/[a-zA-Z0-9._\-]+', re.I),
        "twitter": re.compile(r'https?://(?:www\.)?(?:twitter|x)\.com/[a-zA-Z0-9._\-]+', re.I),
        "youtube": re.compile(r'https?://(?:www\.)?youtube\.com/(?:c/|channel/|@)[a-zA-Z0-9._\-]+', re.I),
    }

    # Emails to exclude (generic/spam)
    EMAIL_BLACKLIST = {
        "example@example.com", "email@example.com", "user@example.com",
        "noreply@", "no-reply@", "mailer-daemon@",
    }

    async def find_contacts(self, domain: str) -> dict:
        """
        Scrape contact information from a domain.
        Returns dict with emails, phones, social_links.
        """
        import httpx

        domain = domain.strip().lower()
        if domain.startswith("http"):
            base_url = domain.rstrip("/")
        else:
            base_url = f"https://{domain}"

        all_emails: set[str] = set()
        all_phones: set[str] = set()
        all_socials: dict[str, str] = {}
        pages_checked = 0

        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            event_hooks={"request": [block_private_targets]},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            },
            verify=False,
        ) as client:
            for path in self.CONTACT_PATHS:
                url = f"{base_url}{path}"
                try:
                    resp = await client.get(url)
                    if resp.status_code != 200:
                        continue

                    text = resp.text
                    pages_checked += 1

                    # Extract emails
                    emails = self.EMAIL_PATTERN.findall(text)
                    for email in emails:
                        email_lower = email.lower()
                        if not any(bl in email_lower for bl in self.EMAIL_BLACKLIST):
                            # Skip image file extensions
                            if not email_lower.endswith((".png", ".jpg", ".gif", ".svg", ".webp")):
                                all_emails.add(email_lower)

                    # Extract phones
                    phones = self.PHONE_PATTERN.findall(text)
                    for phone in phones:
                        cleaned = re.sub(r'[\s.\-]', '', phone)
                        if len(cleaned) >= 9:
                            all_phones.add(cleaned)

                    # Extract social links
                    for platform, pattern in self.SOCIAL_PATTERNS.items():
                        if platform not in all_socials:
                            match = pattern.search(text)
                            if match:
                                all_socials[platform] = match.group(0)

                except Exception as e:
                    logger.debug(f"Error fetching {url}: {e}")
                    continue

        return {
            "domain": domain,
            "emails": sorted(list(all_emails))[:10],
            "phones": sorted(list(all_phones))[:5],
            "social_links": all_socials,
            "pages_checked": pages_checked,
        }


contact_finder_service = ContactFinderService()
