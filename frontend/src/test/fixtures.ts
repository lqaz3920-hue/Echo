import type {
  AnalysisResponse,
  EventDetail,
  ExpressionCheckResponse,
  HypothesesResponse,
  MeResponse,
} from '../api/types';

export const mePayload: MeResponse = {
  user: { id: 'user-a', display_name: '匿名访客' },
  session: {
    expires_at: '2026-12-23T00:00:00+00:00',
    anonymous: true,
    cookie_secure: false,
    same_site: 'lax',
  },
  csrf_token: 'csrf-token-123',
  limits: {
    anonymous_session: true,
    recoverable_after_browser_clear: false,
    recoverable_after_device_change: false,
    local_development_only: true,
  },
  notices: ['清除浏览器数据后可能无法找回记录。'],
};

export const eventDetail: EventDetail = {
  id: 'event-1',
  title: '约好周末见面，对方临时取消',
  purpose: '想理解自己的失落，也想练习怎么表达。',
  feeling: '失落、有点生气，也有点不敢再约。',
  relationship_type: '友情',
  created_at: '2026-11-23T10:00:00+00:00',
  updated_at: '2026-11-23T10:00:00+00:00',
  self_card: {
    source: 'rules',
    is_ai_generated: false,
    label: '规则生成 · 非 AI 分析',
    summary: '你正在回看「约好周末见面，对方临时取消」。',
    prompts: ['你的回看目的是：想理解自己的失落。'],
    disclaimer: '这张回望卡由固定规则模板生成，不是 AI 分析。',
    next_step: '可以继续进入单人整理、可能世界、表达练习、知乎参考或双人邀请。',
  },
};

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

export const analysisPayload: AnalysisResponse = {
  run: {
    id: 'run-1',
    provider: 'local-mock',
    model: 'mock-rules-v1',
    mode: 'mock',
    is_ai_generated: false,
    label: '演示模式 · Mock 生成，非真实模型',
    prompt_version: 'stage3-v1',
    created_at: '2026-11-23T10:05:00+00:00',
  },
  items: [
    {
      id: 'item-fact',
      category: 'fact',
      text: '你在叙述中写到：周五晚上对方取消了见面。',
      source_excerpt: '周五晚上',
      user_edited: false,
      order_index: 0,
    },
    {
      id: 'item-inference',
      category: 'inference',
      text: '你可能在猜测对方的想法或动机。',
      source_excerpt: null,
      user_edited: false,
      order_index: 1,
    },
    {
      id: 'item-expectation',
      category: 'expectation',
      text: '你可能希望得到更明确的回应。',
      source_excerpt: null,
      user_edited: false,
      order_index: 2,
    },
    {
      id: 'item-unknown',
      category: 'unknown',
      text: '对方当时的想法仍然缺少信息。',
      source_excerpt: null,
      user_edited: false,
      order_index: 3,
    },
  ],
  stale: false,
  llm_consent: true,
  consent_policy_version: '2026-11-23',
  narrative_updated_at: '2026-11-23T10:00:00+00:00',
};

export const metaPayload = {
  app_name: 'unfinished-relations-api',
  project_name: '未完待续——在关系里，看见自己',
  api_version: 'v1',
  stage: 8,
  modes: { llm: 'mock', zhihu: 'mock', demo: true },
  features: {
    anonymous_session: true,
    event_capsule: true,
    csrf_protection: true,
    narrative_editor: true,
    llm_extraction: true,
    llm_consent: true,
    single_review: true,
    hypotheses: true,
    expression_check: true,
    zhihu_search: true,
    invite_flow: true,
    diff_view: true,
    experience_cards: true,
    zhihu_oauth: false,
  },
  storage: { database: 'sqlite', scope: 'local_development_only' },
  zhihu: {
    mode: 'mock',
    third_party: false,
    configured: true,
    result_count: 5,
    policy_version: '2026-11-24',
  },
  llm: {
    mode: 'mock',
    provider: 'OpenAI 兼容服务',
    model: 'mock-rules-v1',
    third_party: false,
    configured: true,
    policy_version: '2026-11-23',
  },
  disclaimers: ['示例免责声明'],
};

export const hypothesesPayload: HypothesesResponse = {
  run: {
    id: 'hyp-run-1',
    provider: 'local-mock',
    model: 'mock-rules-v1',
    mode: 'mock',
    is_ai_generated: false,
    label: '演示模式 · Mock 生成，非真实模型',
    prompt_version: 'stage4-worlds-v1',
    created_at: '2026-11-24T09:00:00+00:00',
  },
  items: [
    {
      id: 'hyp-1',
      name: '当时出现了你不知道的压力',
      description: '对方可能遇到了临时压力。',
      why_compatible: '叙述只说明临时有事，没有说明原因。',
      missing_info: '对方当天具体发生了什么。',
      gentle_question: '如果你愿意，可以方便说说当时的情况吗？',
      order_index: 0,
    },
    {
      id: 'hyp-2',
      name: '对这次见面的重视程度不同',
      description: '双方对见面的重要程度可能不同。',
      why_compatible: '叙述没有说明双方各自的期待。',
      missing_info: '双方是否愿意改约。',
      gentle_question: '这次见面对你来说意味着什么？',
      order_index: 1,
    },
    {
      id: 'hyp-3',
      name: '沟通方式出现错位',
      description: '双方可能都在意，但表达方式不同。',
      why_compatible: '叙述同时包含事实和猜测。',
      missing_info: '对方取消时的表达方式。',
      gentle_question: '下次遇到变动，你希望我怎么告诉你？',
      order_index: 2,
    },
  ],
  stale: false,
  llm_consent: true,
  consent_policy_version: '2026-11-23',
  narrative_updated_at: '2026-11-24T08:55:00+00:00',
};

export const expressionPayload: ExpressionCheckResponse = {
  check: {
    id: 'expr-1',
    draft_text: '你总是不在意我。',
    feedback: {
      summary: '这是一次表达练习，不是对错判断。',
      points: [
        {
          topic: 'accusation',
          quote: '你总是不在意我。',
          observation: '草稿里出现了概括性判断。',
          suggestion: '改成具体行为和你自己的感受。',
          hypothesis_name: null,
        },
        {
          topic: 'other_space',
          quote: '你总是不在意我。',
          observation: '草稿没有给对方解释空间。',
          suggestion: '可以询问对方是否方便说明。',
          hypothesis_name: null,
        },
        {
          topic: 'hypothesis_risk',
          quote: null,
          observation: '在沟通错位假设下，这句话可能让对方防御。',
          suggestion: '先说明这是你的感受和猜测。',
          hypothesis_name: '沟通方式出现错位',
        },
      ],
      rewrite_suggestion:
        '我感到有些失落，因为我期待这次见面。如果你愿意，可以告诉我当时发生了什么。',
    },
    provider: 'local-mock',
    model: 'mock-rules-v1',
    mode: 'mock',
    is_ai_generated: false,
    label: '演示模式 · Mock 生成，非真实模型',
    prompt_version: 'stage4-expression-v1',
    created_at: '2026-11-24T09:05:00+00:00',
    stale: false,
  },
  llm_consent: true,
  consent_policy_version: '2026-11-23',
};
