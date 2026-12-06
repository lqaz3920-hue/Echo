from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy.engine import make_url

from app.core.config import get_settings

router = APIRouter(tags=["system"])


@router.get("/meta")
def meta() -> dict:
    """公开的运行时模式与能力声明。

    这里只返回模式名和布尔能力，不返回任何 URL、Key、Secret 或用户数据。
    """
    settings = get_settings()
    db_backend = make_url(settings.database_url).get_backend_name()
    return {
        "app_name": settings.app_name,
        "project_name": settings.project_name,
        "api_version": "v1",
        "stage": settings.stage,
        "modes": {
            "llm": settings.llm_mode,
            "zhihu": settings.zhihu_mode,
            "demo": settings.demo_mode,
        },
        "features": {
            "anonymous_session": True,
            "event_capsule": True,
            "csrf_protection": True,
            "narrative_editor": True,
            "llm_extraction": True,
            "llm_consent": True,
            "single_review": True,
            "hypotheses": True,
            "expression_check": True,
            "zhihu_search": True,
            "invite_flow": True,
            "diff_view": True,
            "experience_cards": True,
            "share_prefill": True,
            "share_draft": True,
            "understanding_card": True,
            "hypothesis_reflections": True,
            "remembered_prompts": True,
            "zhihu_oauth": False,
            "demo_seeded_results": settings.seeded_demo_available,
        },
        "llm": {
            "mode": settings.llm_mode,
            "provider": settings.llm_provider_label,
            "model": settings.llm_model if settings.llm_mode == "real" else "mock-rules-v1",
            "third_party": settings.llm_mode == "real",
            "configured": bool(settings.llm_api_key.strip())
            if settings.llm_mode == "real"
            else True,
            "max_output_tokens": settings.llm_max_output_tokens,
            "policy_version": settings.llm_policy_version,
        },
        "storage": {
            "database": db_backend,
            "scope": (
                ("production_single_instance_sqlite" if db_backend == "sqlite" else "production_database")
                if settings.is_production
                else "local_development_only"
            ),
            "environment": settings.app_env,
        },
        "zhihu": {
            "mode": settings.zhihu_mode,
            "third_party": settings.zhihu_mode == "real",
            "configured": bool(settings.zhihu_access_secret.strip())
            if settings.zhihu_mode == "real"
            else True,
            "result_count": settings.zhihu_result_count,
            "policy_version": settings.zhihu_policy_version,
        },
        "disclaimers": [
            "每段关系的经历，都可以成为更了解自己的机会。",
            "AI 生成内容只用于帮助思考和练习表达，不代表对方的真实想法。",
            "本产品不提供心理诊断、治疗或危机干预，也不判断谁对谁错。",
            "默认私密；未经明确同意，不会向对方或公众展示你的内容。",
            "Mock 模式不会调用真实模型；真实模型结果也会明确标注，只用于帮助思考。",
            "邀请由你自行复制发送，系统不会自动联系或催促对方；对方可以拒绝、暂停或退出。",
            "双人差异只在双方明确分享的字段上做规则对照，不是 AI 判断，也不判断谁对谁错。",
            "当前为黑客松评委体验版本：公网可访问，但仅接受虚构内容演示；匿名会话只绑定当前浏览器，不提供账号找回或跨设备恢复。",
        ],
    }
