from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def new_id() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    """返回不带时区信息的 UTC 时间，便于 SQLite 稳定存储与比较。"""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    display_name: Mapped[str] = mapped_column(
        String(64), nullable=False, default="匿名访客"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )

    sessions: Mapped[list["AuthSession"]] = relationship(
        back_populates="user", passive_deletes=True
    )
    events: Mapped[list["Event"]] = relationship(
        back_populates="owner", passive_deletes=True
    )


class AuthSession(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint(
            "length(title) BETWEEN 1 AND 120", name="ck_events_title_length"
        ),
        CheckConstraint(
            "length(purpose) BETWEEN 1 AND 2000", name="ck_events_purpose_length"
        ),
        CheckConstraint(
            "length(feeling) BETWEEN 1 AND 2000", name="ck_events_feeling_length"
        ),
        CheckConstraint(
            "relationship_type IS NULL OR length(relationship_type) <= 40",
            name="ck_events_relationship_length",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    feeling: Mapped[str] = mapped_column(Text, nullable=False)
    relationship_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    demo_case: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    owner: Mapped[User] = relationship(back_populates="events")


class Narrative(Base):
    __tablename__ = "narratives"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_narratives_event_user"),
        CheckConstraint(
            "length(content) BETWEEN 1 AND 5000", name="ck_narratives_content_length"
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class Consent(Base):
    __tablename__ = "consents"
    __table_args__ = (
        Index(
            "ix_consents_lookup",
            "user_id",
            "event_id",
            "kind",
            "revoked_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id: Mapped[str | None] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"
    __table_args__ = (
        CheckConstraint("mode IN ('mock', 'real')", name="ck_analysis_runs_mode"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_id: Mapped[str] = mapped_column(
        ForeignKey("narratives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class AnalysisItem(Base):
    __tablename__ = "analysis_items"
    __table_args__ = (
        CheckConstraint(
            "category IN ('fact', 'inference', 'expectation', 'unknown')",
            name="ck_analysis_items_category",
        ),
        CheckConstraint(
            "length(text) BETWEEN 1 AND 1000", name="ck_analysis_items_text_length"
        ),
        Index("ix_analysis_items_run_order", "run_id", "order_index"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    user_edited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class HypothesisRun(Base):
    __tablename__ = "hypothesis_runs"
    __table_args__ = (
        CheckConstraint("mode IN ('mock', 'real')", name="ck_hypothesis_runs_mode"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_id: Mapped[str] = mapped_column(
        ForeignKey("narratives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    analysis_fingerprint: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class Hypothesis(Base):
    __tablename__ = "hypotheses"
    __table_args__ = (
        CheckConstraint(
            "length(name) BETWEEN 1 AND 120", name="ck_hypotheses_name_length"
        ),
        CheckConstraint(
            "length(description) BETWEEN 1 AND 2000",
            name="ck_hypotheses_description_length",
        ),
        Index("ix_hypotheses_run_order", "run_id", "order_index"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("hypothesis_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    why_compatible: Mapped[str] = mapped_column(Text, nullable=False)
    missing_info: Mapped[str] = mapped_column(Text, nullable=False)
    gentle_question: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class ExpressionCheck(Base):
    __tablename__ = "expression_checks"
    __table_args__ = (
        CheckConstraint("mode IN ('mock', 'real')", name="ck_expression_checks_mode"),
        CheckConstraint(
            "length(draft_text) BETWEEN 1 AND 3000",
            name="ck_expression_checks_draft_length",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_id: Mapped[str] = mapped_column(
        ForeignKey("narratives.id", ondelete="CASCADE"), nullable=False, index=True
    )
    narrative_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    analysis_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    analysis_fingerprint: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    hypotheses_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("hypothesis_runs.id", ondelete="SET NULL"), nullable=True
    )
    draft_text: Mapped[str] = mapped_column(Text, nullable=False)
    feedback_json: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class ZhihuSearchRun(Base):
    __tablename__ = "zhihu_search_runs"
    __table_args__ = (
        CheckConstraint(
            "length(query_scrubbed) BETWEEN 1 AND 100",
            name="ck_zhihu_search_runs_query_length",
        ),
        CheckConstraint(
            "result_count >= 0", name="ck_zhihu_search_runs_result_count"
        ),
        Index(
            "ix_zhihu_search_runs_event_created",
            "event_id",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    query_scrubbed: Mapped[str] = mapped_column(String(100), nullable=False)
    results_json: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    from_cache: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )


class Invite(Base):
    __tablename__ = "invites"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_invites_event"),
        CheckConstraint(
            "status IN ('active', 'deferred', 'accepted', 'declined', "
            "'revoked', 'left')",
            name="ck_invites_status",
        ),
        CheckConstraint(
            "estimated_minutes BETWEEN 5 AND 120",
            name="ck_invites_estimated_minutes",
        ),
        Index("ix_invites_event_status", "event_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active"
    )
    estimated_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    accepted_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    declined_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    deferred_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class EventParticipant(Base):
    __tablename__ = "event_participants"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_participants_event_user"),
        Index("ix_participants_event_left", "event_id", "left_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invite_id: Mapped[str | None] = mapped_column(
        ForeignKey("invites.id", ondelete="SET NULL"), nullable=True, index=True
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ParticipantNarrative(Base):
    __tablename__ = "participant_narratives"
    __table_args__ = (
        UniqueConstraint(
            "event_id", "user_id", name="uq_participant_narratives_event_user"
        ),
        CheckConstraint(
            "length(memory) <= 3000 AND length(known_info) <= 3000 "
            "AND length(feelings) <= 3000 AND length(hope) <= 3000",
            name="ck_participant_narratives_lengths",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    memory: Mapped[str] = mapped_column(Text, nullable=False, default="")
    known_info: Mapped[str] = mapped_column(Text, nullable=False, default="")
    feelings: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hope: Mapped[str] = mapped_column(Text, nullable=False, default="")
    share_memory: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    share_known_info: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    share_feelings: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    share_hope: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    shared_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    shared_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class ExperienceCard(Base):
    __tablename__ = "experience_cards"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'saved')", name="ck_experience_cards_status"
        ),
        CheckConstraint(
            "generation_mode IN ('rules', 'manual', 'llm')",
            name="ck_experience_cards_generation_mode",
        ),
        CheckConstraint(
            "length(title) BETWEEN 1 AND 120",
            name="ck_experience_cards_title_length",
        ),
        CheckConstraint(
            "length(noticed) <= 4000 AND length(inference) <= 4000 "
            "AND length(feeling_expectation) <= 4000 "
            "AND length(new_info) <= 4000 "
            "AND length(open_questions) <= 4000 "
            "AND length(helpful_action) <= 4000 "
            "AND length(takeaway) <= 4000 "
            "AND length(next_action) <= 4000 "
            "AND length(shared_reflection_note) <= 4000",
            name="ck_experience_cards_text_lengths",
        ),
        Index("ix_experience_cards_event_user", "event_id", "user_id"),
        Index(
            "ix_experience_cards_user_status", "user_id", "status"
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="draft"
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    noticed: Mapped[str] = mapped_column(Text, nullable=False, default="")
    inference: Mapped[str] = mapped_column(Text, nullable=False, default="")
    feeling_expectation: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    new_info: Mapped[str] = mapped_column(Text, nullable=False, default="")
    open_questions: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    helpful_action: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    takeaway: Mapped[str] = mapped_column(Text, nullable=False, default="")
    next_action: Mapped[str] = mapped_column(Text, nullable=False, default="")
    field_sources_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="{}"
    )
    shared_refs_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]"
    )
    shared_reflection_decision: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    shared_reflection_note: Mapped[str] = mapped_column(
        Text, nullable=False, default=""
    )
    allow_long_term: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    generation_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="rules"
    )
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    label: Mapped[str] = mapped_column(
        String(80), nullable=False, default="规则草稿 · 非 AI 分析"
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    saved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class LongTermObservation(Base):
    __tablename__ = "long_term_observations"
    __table_args__ = (
        UniqueConstraint("user_id", "theme_key", name="uq_observations_user_theme"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'watching', 'dismissed')",
            name="ck_observations_status",
        ),
        CheckConstraint(
            "sample_count >= 0", name="ck_observations_sample_count"
        ),
        Index("ix_observations_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    theme_key: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source_card_ids_json: Mapped[str] = mapped_column(
        Text, nullable=False, default="[]"
    )
    sample_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending"
    )
    generated_by: Mapped[str] = mapped_column(
        String(16), nullable=False, default="rules"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class FollowUpFeedback(Base):
    """沟通后的轻量反馈。可跳过，不记录“是否和好”，也不生成改善结论。

    一个事件一条；用户随时可删除。字段设计刻意保持最少：
    是否沟通过、是否得到新信息、此刻感受、是否有帮助、以及可选的补充。
    """

    __tablename__ = "follow_up_feedback"
    __table_args__ = (
        UniqueConstraint("user_id", "event_id", name="uq_follow_up_user_event"),
        CheckConstraint(
            "communicated IN ('yes', 'no', 'planned')",
            name="ck_follow_up_communicated",
        ),
        CheckConstraint(
            "got_new_info IN ('yes', 'no', 'unclear')",
            name="ck_follow_up_new_info",
        ),
        CheckConstraint(
            "helpfulness IN ('helpful', 'neutral', 'not_helpful')",
            name="ck_follow_up_helpfulness",
        ),
        Index("ix_follow_up_feedback_user_id", "user_id"),
        Index("ix_follow_up_feedback_event_id", "event_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    communicated: Mapped[str] = mapped_column(String(16), nullable=False)
    got_new_info: Mapped[str] = mapped_column(String(16), nullable=False)
    helpfulness: Mapped[str] = mapped_column(String(16), nullable=False)
    feeling_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class RememberedObservation(Base):
    """用户对“跨事件提示”的回答记录。

    一条提示绑定到一个已确认的长期观察和当前事件。用户对同一条提示可以：
      similar  这次相似
      different 这次不同
      unsure   不确定
      muted    不要再使用这条记忆

    muted 是用户级开关，会写入 long_term_observation.status='dismissed'，
    之后任何新事件都不再基于该观察生成提示。
    """

    __tablename__ = "remembered_observations"
    __table_args__ = (
        UniqueConstraint(
            "observation_id", "event_id", name="uq_remembered_observation_event"
        ),
        CheckConstraint(
            "decision IN ('similar', 'different', 'unsure', 'muted')",
            name="ck_remembered_observations_decision",
        ),
        Index("ix_remembered_observations_user_id", "user_id"),
        Index("ix_remembered_observations_event_id", "event_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    observation_id: Mapped[str] = mapped_column(
        ForeignKey("long_term_observations.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class UnderstandingReflection(Base):
    __tablename__ = "understanding_reflections"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "event_id", name="uq_understanding_user_event"
        ),
        CheckConstraint(
            "decision IN ('adjust', 'unsure', 'different', 'skip')",
            name="ck_understanding_decision",
        ),
        Index(
            "ix_understanding_reflections_event_id",
            "event_id",
        ),
        Index(
            "ix_understanding_reflections_user_id",
            "user_id",
        ),
        Index(
            "ix_understanding_reflections_hypothesis_id",
            "hypothesis_id",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    hypothesis_id: Mapped[str | None] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), nullable=True
    )
    partner_field: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    partner_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class HypothesisReflection(Base):
    __tablename__ = "hypothesis_reflections"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "hypothesis_id",
            name="uq_hypothesis_reflection_user_hypothesis",
        ),
        CheckConstraint(
            "decision IN ('more_understandable', 'still_possible', "
            "'less_fit', 'insufficient', 'no_judgment')",
            name="ck_hypothesis_reflection_decision",
        ),
        Index("ix_hypothesis_reflections_event_id", "event_id"),
        Index("ix_hypothesis_reflections_user_id", "user_id"),
        Index(
            "ix_hypothesis_reflections_hypothesis_id", "hypothesis_id"
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    hypothesis_id: Mapped[str] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class SavedZhihuReference(Base):
    __tablename__ = "saved_zhihu_references"
    __table_args__ = (
        UniqueConstraint(
            "event_id", "user_id", "url", name="uq_zhihu_refs_event_user_url"
        ),
        Index("ix_zhihu_refs_event_user", "event_id", "user_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    event_id: Mapped[str] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("zhihu_search_runs.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    author: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    content_type: Mapped[str] = mapped_column(
        String(40), nullable=False, default=""
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow
    )
