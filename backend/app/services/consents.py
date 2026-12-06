from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Consent, utcnow

LLM_CONSENT_KIND = "llm_processing"
ZHIHU_CONSENT_KIND = "zhihu_search"
SHARE_DRAFT_CONSENT_KIND = "llm_share_draft"


def has_active_consent(
    db: Session,
    user_id: str,
    event_id: str,
    kind: str,
    policy_version: str,
) -> bool:
    consent = db.execute(
        select(Consent.id)
        .where(
            Consent.user_id == user_id,
            Consent.event_id == event_id,
            Consent.kind == kind,
            Consent.policy_version == policy_version,
            Consent.revoked_at.is_(None),
        )
        .limit(1)
    ).scalar_one_or_none()
    return consent is not None


def grant_consent(
    db: Session,
    user_id: str,
    event_id: str,
    kind: str,
    policy_version: str,
) -> None:
    if has_active_consent(db, user_id, event_id, kind, policy_version):
        return
    db.add(
        Consent(
            user_id=user_id,
            event_id=event_id,
            kind=kind,
            policy_version=policy_version,
        )
    )
    db.commit()


def revoke_consent(
    db: Session, user_id: str, event_id: str, kind: str
) -> int:
    consents = list(
        db.execute(
            select(Consent).where(
                Consent.user_id == user_id,
                Consent.event_id == event_id,
                Consent.kind == kind,
                Consent.revoked_at.is_(None),
            )
        ).scalars()
    )
    now = utcnow()
    for consent in consents:
        consent.revoked_at = now
        db.add(consent)
    db.commit()
    return len(consents)


def has_active_llm_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> bool:
    return has_active_consent(
        db, user_id, event_id, LLM_CONSENT_KIND, policy_version
    )


def grant_llm_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> None:
    grant_consent(
        db, user_id, event_id, LLM_CONSENT_KIND, policy_version
    )


def revoke_llm_consent(db: Session, user_id: str, event_id: str) -> int:
    return revoke_consent(db, user_id, event_id, LLM_CONSENT_KIND)


def has_active_share_draft_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> bool:
    return has_active_consent(
        db, user_id, event_id, SHARE_DRAFT_CONSENT_KIND, policy_version
    )


def grant_share_draft_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> None:
    grant_consent(
        db, user_id, event_id, SHARE_DRAFT_CONSENT_KIND, policy_version
    )


def has_active_zhihu_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> bool:
    return has_active_consent(
        db, user_id, event_id, ZHIHU_CONSENT_KIND, policy_version
    )


def grant_zhihu_consent(
    db: Session, user_id: str, event_id: str, policy_version: str
) -> None:
    grant_consent(
        db, user_id, event_id, ZHIHU_CONSENT_KIND, policy_version
    )


def revoke_zhihu_consent(db: Session, user_id: str, event_id: str) -> int:
    return revoke_consent(db, user_id, event_id, ZHIHU_CONSENT_KIND)

