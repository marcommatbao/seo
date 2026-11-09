"""
GenSeo AI — Social Publisher Service
=====================================================
Handles auto-posting content to social platforms like Blogger, Tumblr, etc.
"""

from __future__ import annotations
import logging
import httpx
from typing import Dict, Any

from app.config import get_settings

logger = logging.getLogger(__name__)

class SocialPublisherService:
    @staticmethod
    async def post_to_blogger(title: str, content: str, oauth_token: str) -> Dict[str, Any]:
        """
        Creates a new post on Blogger via Blogger API v3.
        Uses OAuth2 access token passed securely from the frontend or GSC integration.
        """
        s = get_settings()
        if not s.BLOGGER_BLOG_ID:
            raise ValueError("Blogger Blog ID không được cấu hình trong .env (BLOGGER_BLOG_ID)")
            
        url = f"https://www.googleapis.com/blogger/v3/blogs/{s.BLOGGER_BLOG_ID}/posts/"
        
        payload = {
            "kind": "blogger#post",
            "title": title,
            "content": content
        }
        
        headers = {
            "Authorization": f"Bearer {oauth_token}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            if not resp.is_success:
                logger.error(f"Blogger API error: {resp.text}")  # TODO: verify no sensitive data in response body
                resp.raise_for_status()
            
            data = resp.json()
            return {"success": True, "platform": "blogger", "url": data.get("url")}
            
    @staticmethod
    async def post_to_tumblr(title: str, content: str, blog_identifier: str = "genseo-ai.tumblr.com") -> Dict[str, Any]:
        """
        Creates a new text post on Tumblr via Tumblr API v2.
        For simplicity, using OAuth2 bearer token if configured.
        """
        s = get_settings()
        
        token = s.TUMBLR_OAUTH_TOKEN 
        if not token:
            raise ValueError("Tumblr OAuth Token không được cấu hình (TUMBLR_OAUTH_TOKEN)")
            
        url = f"https://api.tumblr.com/v2/blog/{blog_identifier}/post"
        
        payload = {
            "type": "text",
            "title": title,
            "body": content
        }
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, json=payload, headers=headers)
            if not resp.is_success:
                logger.error(f"Tumblr API error: {resp.text}")  # TODO: verify no sensitive data in response body
                resp.raise_for_status()
                
            data = resp.json()
            return {"success": True, "platform": "tumblr", "post_id": data.get("response", {}).get("id")}
