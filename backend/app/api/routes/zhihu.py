from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, require_csrf
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import SessionContext
from app.db.session import get_db
from app.services.consents import grant_zhihu_consent, revoke_zhihu_consent
from app.services.events import get_owned_event
from app.services.zhihu import build_zhihu_read, save_search
from app.zhihu.cache import get_cached, set_cached
from app.zhihu.factory import get_zhihu_client
from app.zhihu.limits import check_rate_limit
from app.zhihu.privacy import scrub_query
from app.zhihu.schemas import (
    ZhihuScrubRequest,
    ZhihuScrubResponse,
    ZhihuSearchRead,
    ZhihuSearchRequest,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["zhihu"])


@router.post(
    "/events/{event_id}/zhihu/scrub",
    response_model=ZhihuScrubResponse,
)
def scrub_zhihu_query(
    event_id: str,
    payload: ZhihuScrubRequest,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ZhihuScrubResponse:
    get_owned_event(db, context.user.id, event_id)
    return scrub_query(payload.query)


@router.get(
    "/events/{event_id}/zhihu-search",
    response_model=ZhihuSearchRead,
)
def read_zhihu_search(
    event_id: str,
    context: SessionContext = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> ZhihuSearchRead:
    get_owned_event(db, context.user.id, event_id)
    return build_zhihu_read(
        db,
        context.user.id,
        event_id,
        get_settings().zhihu_policy_version,
    )


@router.post(
    "/events/{event_id}/zhihu-search",
    response_model=ZhihuSearchRead,
)
async def search_zhihu(
    event_id: str,
    payload: ZhihuSearchRequest,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> ZhihuSearchRead:
    event = get_owned_event(db, context.user.id, event_id)
    settings = get_settings()
    scrub = scrub_query(payload.query)
    query = scrub.scrubbed_query
    if not query or len(query) < settings.zhihu_min_query_length:
        raise AppError(
            "ZHIHU_QUERY_EMPTY",
            "清理后没有可用的搜索关键词，请补充公开主题词。",
            status_code=400,
        )
    if len(query) > settings.zhihu_max_query_length:
        raise AppError(
            "ZHIHU_QUERY_TOO_LONG",
            f"搜索关键词请控制在 {settings.zhihu_max_query_length} 字以内。",
            status_code=400,
        )
    if not payload.consent:
        raise AppError(
            "ZHIHU_CONSENT_REQUIRED",
            "需要先确认脱敏后的关键词会发送给知乎搜索。",
            status_code=400,
        )

    retry_after = check_rate_limit(
        context.user.id,
        settings.zhihu_rate_limit_requests,
        settings.zhihu_rate_limit_window_seconds,
    )
    if retry_after:
        raise AppError(
            "ZHIHU_RATE_LIMITED",
            f"知乎搜索过于频繁，请在约 {retry_after} 秒后再试。",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )

    grant_zhihu_consent(
        db,
        context.user.id,
        event.id,
        settings.zhihu_policy_version,
    )

    count = settings.zhihu_result_count
    cache_key = f"{settings.zhihu_mode}|{count}|{query}"
    result = get_cached(cache_key)
    from_cache = result is not None

    if result is None:
        client = get_zhihu_client(settings)
        result = await client.search(query, count)
        set_cached(cache_key, result, settings.zhihu_cache_ttl_seconds)

    logger.info(
        "zhihu search event=%s mode=%s query_chars=%d results=%d cache=%s",
        event.id,
        result.mode,
        len(query),
        len(result.items),
        from_cache,
    )
    return save_search(
        db,
        context.user.id,
        event.id,
        query,
        result,
    )


@router.delete("/events/{event_id}/zhihu-consent", status_code=204)
def revoke_zhihu_search_consent(
    event_id: str,
    context: SessionContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> Response:
    get_owned_event(db, context.user.id, event_id)
    revoke_zhihu_consent(db, context.user.id, event_id)
    return Response(status_code=204)
