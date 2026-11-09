"""
GenSeo AI — GA4 Analytics Service  ★  ROI Intelligence
=========================================================
Integrates Google Analytics 4 Data API for conversion tracking
and ROI analysis per workspace.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.database import SessionLocal
from app.models.workspace import Workspace

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════
#  SHARED GA4 CLIENT RESOLUTION — single source of truth
# ══════════════════════════════════════════════════════════════════════
#  Credential resolution order (do NOT diverge per-module):
#    1. workspace.ga4_credentials_json  → workspace's own service account
#    2. settings.GOOGLE_SERVICE_ACCOUNT_PATH → shared service account on disk
#  This logic used to live only in roi_service.py::_get_ga4_client, so ROI
#  Intelligence could read a GA4 property via the shared service account
#  while the dedicated GA4 tab (ga4_service.py) refused with "GA4 chưa cấu
#  hình" for the exact same property. Both now call this function.
# ══════════════════════════════════════════════════════════════════════

def get_ga4_client(workspace: Workspace):
    """Create a GA4 Analytics Data API client for `workspace`.

    Returns `(BetaAnalyticsDataClient, property_id)`.
    Raises ValueError when the library is missing, no credentials can be
    resolved, or the client cannot be built (never returns a partial client).
    """
    try:
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.oauth2 import service_account

        # SaaS Phase 3 — ưu tiên kết nối Google (OAuth chỉ đọc) của khách mà website trỏ tới.
        conn_id = getattr(workspace, "google_connection_id", None)
        if conn_id:
            from app.integrations.google_connection import SCOPE_GA4, get_credentials
            from app.models.database import SessionLocal
            from app.models.google_connection import GoogleConnection
            _s = SessionLocal()
            try:
                conn = _s.query(GoogleConnection).filter(GoogleConnection.id == conn_id).first()
                ok_owner = conn is not None and (conn.account_id or 1) == (workspace.account_id or 1)
                has_ga4 = ok_owner and conn.has_scope(SCOPE_GA4)
            finally:
                _s.close()
            if not ok_owner:
                raise ValueError("Kết nối Google không thuộc tài khoản của website này")
            if not has_ga4:
                raise ValueError("Kết nối Google chưa được cấp quyền Google Analytics — hãy kết nối lại")
            if not workspace.ga4_property_id:
                raise ValueError("Chưa chọn property GA4 cho website này")
            return BetaAnalyticsDataClient(credentials=get_credentials(conn_id)), workspace.ga4_property_id

        if workspace.ga4_credentials_json:
            creds_data = (
                json.loads(workspace.ga4_credentials_json)
                if isinstance(workspace.ga4_credentials_json, str)
                else workspace.ga4_credentials_json
            )
        else:
            from app.core.credentials import workspace_allows_platform
            if not workspace_allows_platform(getattr(workspace, "id", None)):
                # website của khách: không bao giờ đọc GA4 bằng service account của Mắt Bão
                raise ValueError("Website chưa kết nối Google Analytics — vào Cài đặt › Kết nối Google")
            sa_path = get_settings().GOOGLE_SERVICE_ACCOUNT_PATH
            if not sa_path:
                raise ValueError("GA4 Service Account chưa cấu hình")
            with open(sa_path) as f:
                creds_data = json.load(f)

        credentials = service_account.Credentials.from_service_account_info(
            creds_data,
            scopes=["https://www.googleapis.com/auth/analytics.readonly"],
        )
        return BetaAnalyticsDataClient(credentials=credentials), workspace.ga4_property_id
    except ImportError:
        raise ValueError("Cần cài google-analytics-data: pip install google-analytics-data")
    except Exception as e:
        raise ValueError(f"GA4 connection error: {e}")


class GA4Service:
    """Google Analytics 4 Data API integration."""

    def _get_ga4_client(self, workspace: Workspace):
        """Create GA4 BetaAnalyticsDataClient for a workspace.

        Thin wrapper over the shared `get_ga4_client()` so the dedicated GA4
        tab uses the SAME credential resolution (workspace JSON → shared
        service account) as ROI Intelligence.
        """
        client, _property_id = get_ga4_client(workspace)
        return client

    def _get_workspace(self, db: Session, workspace_id: int) -> Workspace:
        ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
        if not ws:
            raise ValueError(f"Workspace {workspace_id} không tồn tại")
        return ws

    async def test_connection(self, workspace_id: int) -> dict:
        """Test GA4 connection for a workspace."""
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {"success": False, "error": "GA4 chưa được cấu hình cho workspace này"}

            client = self._get_ga4_client(ws)

            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Metric,
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    metrics=[Metric(name="sessions")],
                    date_ranges=[DateRange(start_date="7daysAgo", end_date="today")],
                )
            )

            sessions = 0
            for row in response.rows:
                sessions += int(float(row.metric_values[0].value))

            return {
                "success": True,
                "property_id": ws.ga4_property_id,
                "sessions_7d": sessions,
                "message": f"✅ Kết nối GA4 thành công! ({sessions} sessions trong 7 ngày)",
            }
        except Exception as e:
            logger.error("GA4 test connection failed: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    async def get_overview(
        self,
        workspace_id: int,
        start_date: str = "30daysAgo",
        end_date: str = "today",
    ) -> dict:
        """
        Lấy overview metrics từ GA4:
        sessions, users, pageviews, bounce rate, avg session duration, conversions.
        """
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {"success": False, "error": "GA4 chưa cấu hình"}

            client = self._get_ga4_client(ws)

            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Metric,
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    metrics=[
                        Metric(name="sessions"),
                        Metric(name="totalUsers"),
                        Metric(name="screenPageViews"),
                        Metric(name="bounceRate"),
                        Metric(name="averageSessionDuration"),
                        Metric(name="conversions"),
                    ],
                    date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                )
            )

            data = {"sessions": 0, "users": 0, "pageviews": 0,
                     "bounce_rate": 0, "avg_session_duration": 0, "conversions": 0}

            if response.rows:
                row = response.rows[0]
                data = {
                    "sessions": int(float(row.metric_values[0].value)),
                    "users": int(float(row.metric_values[1].value)),
                    "pageviews": int(float(row.metric_values[2].value)),
                    "bounce_rate": round(float(row.metric_values[3].value) * 100, 1),
                    "avg_session_duration": round(float(row.metric_values[4].value), 1),
                    "conversions": int(float(row.metric_values[5].value)),
                }

            return {"success": True, "workspace_id": workspace_id, **data}

        except Exception as e:
            logger.error("GA4 overview error: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    async def get_top_pages(
        self,
        workspace_id: int,
        start_date: str = "30daysAgo",
        end_date: str = "today",
        limit: int = 20,
    ) -> dict:
        """Lấy top landing pages theo sessions + conversions."""
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {"success": False, "error": "GA4 chưa cấu hình"}

            client = self._get_ga4_client(ws)

            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Dimension, Metric,
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    dimensions=[Dimension(name="landingPage")],
                    metrics=[
                        Metric(name="sessions"),
                        Metric(name="conversions"),
                        Metric(name="bounceRate"),
                        Metric(name="averageSessionDuration"),
                    ],
                    date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                    limit=limit,
                )
            )

            pages = []
            for row in response.rows:
                pages.append({
                    "page": row.dimension_values[0].value,
                    "sessions": int(float(row.metric_values[0].value)),
                    "conversions": int(float(row.metric_values[1].value)),
                    "bounce_rate": round(float(row.metric_values[2].value) * 100, 1),
                    "avg_duration": round(float(row.metric_values[3].value), 1),
                })

            pages.sort(key=lambda p: p["sessions"], reverse=True)

            return {"success": True, "workspace_id": workspace_id, "pages": pages[:limit]}

        except Exception as e:
            logger.error("GA4 top pages error: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    async def get_traffic_by_channel(
        self,
        workspace_id: int,
        start_date: str = "30daysAgo",
        end_date: str = "today",
    ) -> dict:
        """Lấy traffic breakdown theo channel (Organic Search, Social, Direct, etc.)."""
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {"success": False, "error": "GA4 chưa cấu hình"}

            client = self._get_ga4_client(ws)

            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Dimension, Metric,
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    dimensions=[Dimension(name="sessionDefaultChannelGroup")],
                    metrics=[
                        Metric(name="sessions"),
                        Metric(name="totalUsers"),
                        Metric(name="conversions"),
                    ],
                    date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                )
            )

            channels = []
            for row in response.rows:
                channels.append({
                    "channel": row.dimension_values[0].value,
                    "sessions": int(float(row.metric_values[0].value)),
                    "users": int(float(row.metric_values[1].value)),
                    "conversions": int(float(row.metric_values[2].value)),
                })

            channels.sort(key=lambda c: c["sessions"], reverse=True)

            return {"success": True, "workspace_id": workspace_id, "channels": channels}

        except Exception as e:
            logger.error("GA4 traffic by channel error: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    async def get_organic_conversions(
        self,
        workspace_id: int,
        start_date: str = "30daysAgo",
        end_date: str = "today",
    ) -> dict:
        """
        Lấy Organic Search sessions + conversions + conversion rate từ GA4.
        Tương đương: Reports > Acquisition > Traffic acquisition > Organic Search row.
        """
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {"success": False, "error": "GA4 chưa cấu hình cho workspace này"}

            client = self._get_ga4_client(ws)

            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Dimension, Metric,
                FilterExpression, Filter,
            )

            # Filter: only Organic Search channel
            organic_filter = FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(
                        value="Organic Search",
                        match_type=Filter.StringFilter.MatchType.EXACT,
                    ),
                )
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    dimensions=[Dimension(name="sessionDefaultChannelGroup")],
                    metrics=[
                        Metric(name="sessions"),
                        Metric(name="conversions"),
                        Metric(name="totalRevenue"),
                        Metric(name="newUsers"),
                    ],
                    dimension_filter=organic_filter,
                    date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                )
            )

            sessions = conversions = new_users = 0
            revenue = 0.0
            if response.rows:
                row = response.rows[0]
                sessions  = int(float(row.metric_values[0].value))
                conversions = int(float(row.metric_values[1].value))
                revenue   = round(float(row.metric_values[2].value), 2)
                new_users = int(float(row.metric_values[3].value))

            conversion_rate = round((conversions / max(sessions, 1)) * 100, 2)

            return {
                "success": True,
                "workspace_id": workspace_id,
                "channel": "Organic Search",
                "sessions": sessions,
                "new_users": new_users,
                "conversions": conversions,
                "conversion_rate": conversion_rate,
                "revenue": revenue,
                "period": {"start": start_date, "end": end_date},
            }

        except Exception as e:
            logger.error("GA4 organic conversions error: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()

    async def get_wow_page_metrics(
        self,
        workspace_id: int,
        page_paths: list,
        current_start: str,
        current_end: str,
        previous_start: str,
        previous_end: str,
    ) -> dict:
        """
        Fetch week-over-week GA4 metrics for a list of page paths.
        Returns {"/path": {"sessions_current": N, "sessions_previous": N,
                           "users_current": N, "bounce_rate_current": F,
                           "bounce_rate_previous": F, "sessions_change_pct": F}}
        Uses a single RunReportRequest with two named DateRange objects.
        """
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            if not ws.ga4_property_id:
                return {}

            client = self._get_ga4_client(ws)

            # NOTE: `InListFilter` is NOT a top-level name in
            # google.analytics.data_v1beta.types — it is nested as
            # `Filter.InListFilter`. Importing it at top level raised
            # ImportError on every call, swallowed by the `except Exception`
            # below, so this method has always returned {} and week-over-week
            # page metrics never worked. Same usage as roi_service.py /
            # content_roi_service.py.
            from google.analytics.data_v1beta.types import (
                RunReportRequest, DateRange, Dimension, Metric,
                FilterExpression, Filter,
            )

            response = client.run_report(
                RunReportRequest(
                    property=f"properties/{ws.ga4_property_id}",
                    dimensions=[
                        Dimension(name="pagePath"),
                        Dimension(name="dateRange"),
                    ],
                    metrics=[
                        Metric(name="sessions"),
                        Metric(name="totalUsers"),
                        Metric(name="bounceRate"),
                    ],
                    date_ranges=[
                        DateRange(start_date=current_start, end_date=current_end, name="current"),
                        DateRange(start_date=previous_start, end_date=previous_end, name="previous"),
                    ],
                    dimension_filter=FilterExpression(
                        filter=Filter(
                            field_name="pagePath",
                            in_list_filter=Filter.InListFilter(values=page_paths[:250]),
                        )
                    ) if page_paths else None,
                    limit=500,
                )
            )

            result: dict = {}
            for row in response.rows:
                path = row.dimension_values[0].value
                period = row.dimension_values[1].value  # "current" or "previous"
                sessions = int(float(row.metric_values[0].value))
                users = int(float(row.metric_values[1].value))
                bounce = round(float(row.metric_values[2].value) * 100, 1)

                if path not in result:
                    result[path] = {}

                if period == "current":
                    result[path]["sessions_current"] = sessions
                    result[path]["users_current"] = users
                    result[path]["bounce_rate_current"] = bounce
                else:
                    result[path]["sessions_previous"] = sessions
                    result[path]["bounce_rate_previous"] = bounce

            # Calculate sessions_change_pct
            for path, data in result.items():
                prev = data.get("sessions_previous", 0)
                curr = data.get("sessions_current", 0)
                if prev > 0:
                    data["sessions_change_pct"] = round((curr - prev) / prev * 100, 1)
                else:
                    data["sessions_change_pct"] = 0.0

            return result

        except Exception as e:
            logger.error("GA4 wow_page_metrics error: %s", e)
            return {}
        finally:
            db.close()

    async def connect_ga4(
        self,
        workspace_id: int,
        ga4_property_id: str,
        credentials_json: str,
    ) -> dict:
        """
        Connect GA4 cho workspace.
        Lưu credentials + property ID vào DB.
        """
        db = SessionLocal()
        try:
            ws = self._get_workspace(db, workspace_id)
            ws.ga4_property_id = ga4_property_id
            # If __keep__, preserve existing credentials (batch mode)
            if credentials_json == "__reuse_existing__":
                # try to find another workspace with credentials
                # Chỉ chép từ website CÙNG KHÁCH (trước: website bất kỳ → khách B lấy được
                # service account GA4 của khách A).
                existing_ws = db.query(Workspace).filter(
                    Workspace.ga4_credentials_json.isnot(None), Workspace.ga4_credentials_json != "",
                    Workspace.id != ws.id,
                    (Workspace.account_id == ws.account_id) if ws.account_id is not None
                    else Workspace.account_id.is_(None),
                ).first()
                if existing_ws:
                    ws.ga4_credentials_json = existing_ws.ga4_credentials_json
                else:
                    raise Exception("Không tìm thấy credentials hiện có để tái sử dụng, vui lòng upload lại file JSON.")
            elif credentials_json != "__keep__":
                ws.ga4_credentials_json = credentials_json if isinstance(credentials_json, str) else json.dumps(credentials_json)
            db.commit()

            # Verify the connection
            test = await self.test_connection(workspace_id)
            return {
                "success": test["success"],
                "message": test.get("message", test.get("error", "")),
                "workspace_id": workspace_id,
            }

        except Exception as e:
            db.rollback()
            logger.error("GA4 connect error: %s", e)
            return {"success": False, "error": str(e)}
        finally:
            db.close()


# Module-level singleton
ga4_service = GA4Service()
