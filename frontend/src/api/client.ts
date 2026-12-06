import type {
  AnalysisItem,
  AnalysisResponse,
  EventDetail,
  EventListResponse,
  EventPayload,
  EventUpdatePayload,
  ExpressionCheckResponse,
  HealthResponse,
  HypothesesResponse,
  MeResponse,
  MetaResponse,
  NarrativeResponse,
  ZhihuScrubResponse,
  ZhihuSearchRead,
  InviteAcceptResponse,
  InviteCreated,
  InvitePreview,
  InviteStatus,
  ParticipantNarrative,
  TogetherRead,
  DiffRead,
  SharePrefill,
  ShareDraft,
  UnderstandingRead,
  UnderstandingDecision,
  HypothesisReflectionItem,
  HypothesisReflectionList,
  HypothesisDecision,
  DemoSeedResult,
  ExperienceCard,
  ExperienceCardListResponse,
  ExperienceCardPatch,
  LongTermObservation,
  ObservationListResponse,
  RememberDecision,
  RememberedAnswer,
  RememberedPromptList,
  FollowUpFeedback,
  FollowUpFeedbackPayload,
  ZhihuReference,
  ZhihuReferenceListResponse,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');
const DEFAULT_TIMEOUT_MS = 8000;

let csrfToken: string | null = null;
let sessionInFlight: Promise<MeResponse> | null = null;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status = 0, code = 'NETWORK_ERROR') {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

type RequestOptions = {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
  timeoutMs?: number;
};

async function rawRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(
    () => controller.abort(),
    options.timeoutMs ?? DEFAULT_TIMEOUT_MS,
  );

  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...options.headers,
  };

  let body: string | undefined;
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      method: options.method ?? 'GET',
      credentials: 'same-origin',
      headers,
      body,
      signal: controller.signal,
    });

    if (!response.ok) {
      let message = `请求失败（HTTP ${response.status}）`;
      let code = 'HTTP_ERROR';
      try {
        const payload = (await response.json()) as {
          error?: { code?: string; message?: string };
          detail?: string;
        };
        message = payload.error?.message ?? payload.detail ?? message;
        code = payload.error?.code ?? code;
      } catch {
        // 非 JSON 错误响应：保留通用提示，不把原始正文展示给用户。
      }
      throw new ApiError(message, response.status, code);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const text = await response.text();
    if (!text) {
      return undefined as T;
    }

    try {
      return JSON.parse(text) as T;
    } catch {
      throw new ApiError(
        '后端返回了无法解析的数据，请稍后重试。',
        502,
        'INVALID_RESPONSE',
      );
    }
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('请求超时，请稍后重试。', 0, 'TIMEOUT');
    }
    throw new ApiError('无法连接后端，请确认服务已启动。', 0, 'NETWORK_ERROR');
  } finally {
    window.clearTimeout(timer);
  }
}

/**
 * 建立或恢复匿名会话。身份只来自服务端 HttpOnly Cookie。
 * 不使用任何前端传入的 user_id。
 */
export async function ensureSession(): Promise<MeResponse> {
  if (sessionInFlight) return sessionInFlight;

  sessionInFlight = (async () => {
    // POST /session 是幂等的：已有有效 Cookie 时复用原用户，不会新建身份。
    // 直接调用它而不是先 GET /me，可以避免首次访问产生一条预期内的 401。
    const me = await rawRequest<MeResponse>('/api/v1/session', {
      method: 'POST',
    });
    csrfToken = me.csrf_token;
    return me;
  })();

  try {
    return await sessionInFlight;
  } finally {
    sessionInFlight = null;
  }
}

async function authedRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase();
  const isMutation = !['GET', 'HEAD', 'OPTIONS'].includes(method);

  if (isMutation && !csrfToken) {
    await ensureSession();
  }

  const send = (token: string | null) =>
    rawRequest<T>(path, {
      ...options,
      headers: {
        ...options.headers,
        ...(token ? { 'X-CSRF-Token': token } : {}),
      },
    });

  try {
    return await send(csrfToken);
  } catch (error) {
    if (error instanceof ApiError && error.code === 'CSRF_INVALID') {
      // 会话仍然有效，只是 CSRF 派生值需要刷新；重试一次是安全的，
      // 因为服务端在 CSRF 校验失败时不会执行任何状态修改。
      const me = await ensureSession();
      return send(me.csrf_token);
    }
    throw error;
  }
}

export function fetchHealth(): Promise<HealthResponse> {
  return rawRequest<HealthResponse>('/health');
}

export function fetchMeta(): Promise<MetaResponse> {
  return rawRequest<MetaResponse>('/api/v1/meta');
}

export function listEvents(): Promise<EventListResponse> {
  return authedRequest<EventListResponse>('/api/v1/events');
}

export function getEvent(eventId: string): Promise<EventDetail> {
  return authedRequest<EventDetail>(
    `/api/v1/events/${encodeURIComponent(eventId)}`,
  );
}

export function createEvent(payload: EventPayload): Promise<EventDetail> {
  return authedRequest<EventDetail>('/api/v1/events', {
    method: 'POST',
    body: payload,
  });
}

export function updateEvent(
  eventId: string,
  payload: EventUpdatePayload,
): Promise<EventDetail> {
  return authedRequest<EventDetail>(
    `/api/v1/events/${encodeURIComponent(eventId)}`,
    {
      method: 'PATCH',
      body: payload,
    },
  );
}

export function deleteEvent(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}`,
    { method: 'DELETE' },
  );
}

export async function logout(): Promise<void> {
  await authedRequest<{ ok: boolean }>('/api/v1/session/logout', {
    method: 'POST',
  });
  csrfToken = null;
}

export function getNarrative(eventId: string): Promise<NarrativeResponse> {
  return authedRequest<NarrativeResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/narrative`,
  );
}

export function saveNarrative(
  eventId: string,
  content: string,
): Promise<NarrativeResponse> {
  return authedRequest<NarrativeResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/narrative`,
    {
      method: 'PUT',
      body: { content },
    },
  );
}

export function getAnalysis(eventId: string): Promise<AnalysisResponse> {
  return authedRequest<AnalysisResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/analysis`,
  );
}

export function generateAnalysis(
  eventId: string,
  consent: boolean,
): Promise<AnalysisResponse> {
  return authedRequest<AnalysisResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/analysis`,
    {
      method: 'POST',
      body: { consent },
      timeoutMs: 90_000,
    },
  );
}

export function updateAnalysisItem(
  itemId: string,
  text: string,
): Promise<AnalysisItem> {
  return authedRequest<AnalysisItem>(
    `/api/v1/analysis-items/${encodeURIComponent(itemId)}`,
    {
      method: 'PATCH',
      body: { text },
    },
  );
}

export function deleteAnalysisItem(itemId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/analysis-items/${encodeURIComponent(itemId)}`,
    { method: 'DELETE' },
  );
}

export function revokeLlmConsent(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/llm-consent`,
    { method: 'DELETE' },
  );
}

export function getHypotheses(eventId: string): Promise<HypothesesResponse> {
  return authedRequest<HypothesesResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/hypotheses`,
  );
}

export function generateHypotheses(
  eventId: string,
  consent: boolean,
): Promise<HypothesesResponse> {
  return authedRequest<HypothesesResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/hypotheses`,
    {
      method: 'POST',
      body: { consent },
      timeoutMs: 90_000,
    },
  );
}

export function getExpressionCheck(
  eventId: string,
): Promise<ExpressionCheckResponse> {
  return authedRequest<ExpressionCheckResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/expression-check`,
  );
}

export function generateExpressionCheck(
  eventId: string,
  draft: string,
  consent: boolean,
): Promise<ExpressionCheckResponse> {
  return authedRequest<ExpressionCheckResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/expression-check`,
    {
      method: 'POST',
      body: { draft, consent },
      timeoutMs: 90_000,
    },
  );
}

export function scrubZhihuQuery(
  eventId: string,
  query: string,
): Promise<ZhihuScrubResponse> {
  return authedRequest<ZhihuScrubResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu/scrub`,
    {
      method: 'POST',
      body: { query },
    },
  );
}

export function getZhihuSearch(eventId: string): Promise<ZhihuSearchRead> {
  return authedRequest<ZhihuSearchRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu-search`,
  );
}

export function searchZhihu(
  eventId: string,
  query: string,
  consent: boolean,
): Promise<ZhihuSearchRead> {
  return authedRequest<ZhihuSearchRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu-search`,
    {
      method: 'POST',
      body: { query, consent },
      timeoutMs: 30_000,
    },
  );
}

export function revokeZhihuConsent(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu-consent`,
    { method: 'DELETE' },
  );
}

export function createInvite(
  eventId: string,
  estimatedMinutes: number,
  expiresInDays: number,
): Promise<InviteCreated> {
  return authedRequest<InviteCreated>(
    `/api/v1/events/${encodeURIComponent(eventId)}/invite`,
    {
      method: 'POST',
      body: {
        estimated_minutes: estimatedMinutes,
        expires_in_days: expiresInDays,
      },
    },
  );
}

export function getInviteStatus(eventId: string): Promise<InviteStatus> {
  return authedRequest<InviteStatus>(
    `/api/v1/events/${encodeURIComponent(eventId)}/invite`,
  );
}

export function revokeInvite(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/invite`,
    { method: 'DELETE' },
  );
}

export function previewInvite(token: string): Promise<InvitePreview> {
  return rawRequest<InvitePreview>('/api/v1/invites/preview', {
    method: 'POST',
    body: { token },
  });
}

export function acceptInvite(token: string): Promise<InviteAcceptResponse> {
  return authedRequest<InviteAcceptResponse>('/api/v1/invites/accept', {
    method: 'POST',
    body: { token },
  });
}

export function declineInvite(token: string): Promise<void> {
  return authedRequest<void>('/api/v1/invites/decline', {
    method: 'POST',
    body: { token },
  });
}

export function deferInvite(token: string): Promise<void> {
  return authedRequest<void>('/api/v1/invites/defer', {
    method: 'POST',
    body: { token },
  });
}

export function getTogether(eventId: string): Promise<TogetherRead> {
  return authedRequest<TogetherRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/together`,
  );
}

export function getSharePrefill(eventId: string): Promise<SharePrefill> {
  return authedRequest<SharePrefill>(
    `/api/v1/events/${encodeURIComponent(eventId)}/share-prefill`,
  );
}

export function generateShareDraft(
  eventId: string,
  consent: boolean,
): Promise<ShareDraft> {
  return authedRequest<ShareDraft>(
    `/api/v1/events/${encodeURIComponent(eventId)}/share-draft`,
    { method: 'POST', body: { consent } },
  );
}

export function getUnderstanding(
  eventId: string,
): Promise<UnderstandingRead> {
  return authedRequest<UnderstandingRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/understanding`,
  );
}

export function saveUnderstandingDecision(
  eventId: string,
  decision: UnderstandingDecision,
  note: string,
  revision?: string | null,
): Promise<UnderstandingRead> {
  return authedRequest<UnderstandingRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/understanding`,
    { method: 'PUT', body: { decision, note, ...(revision ? { expected_revision: revision } : {}) } },
  );
}

export function deleteUnderstandingDecision(
  eventId: string,
): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/understanding`,
    { method: 'DELETE' },
  );
}

export function listHypothesisReflections(
  eventId: string,
): Promise<HypothesisReflectionList> {
  return authedRequest<HypothesisReflectionList>(
    `/api/v1/events/${encodeURIComponent(eventId)}/hypothesis-reflections`,
  );
}

export function saveHypothesisReflection(
  eventId: string,
  hypothesisId: string,
  decision: HypothesisDecision,
  note = '',
): Promise<HypothesisReflectionItem> {
  return authedRequest<HypothesisReflectionItem>(
    `/api/v1/events/${encodeURIComponent(eventId)}/hypothesis-reflections/${encodeURIComponent(hypothesisId)}`,
    { method: 'PUT', body: { decision, note } },
  );
}

export function deleteHypothesisReflection(
  eventId: string,
  hypothesisId: string,
): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/hypothesis-reflections/${encodeURIComponent(hypothesisId)}`,
    { method: 'DELETE' },
  );
}

export function saveParticipantNarrative(
  eventId: string,
  payload: Pick<
    ParticipantNarrative,
    'memory' | 'known_info' | 'feelings' | 'hope'
  >,
): Promise<ParticipantNarrative> {
  return authedRequest<ParticipantNarrative>(
    `/api/v1/events/${encodeURIComponent(eventId)}/participant-narrative`,
    {
      method: 'PUT',
      body: payload,
    },
  );
}

export function saveSharing(
  eventId: string,
  payload: Pick<
    ParticipantNarrative,
    'share_memory' | 'share_known_info' | 'share_feelings' | 'share_hope'
  >,
): Promise<ParticipantNarrative> {
  return authedRequest<ParticipantNarrative>(
    `/api/v1/events/${encodeURIComponent(eventId)}/sharing`,
    {
      method: 'PUT',
      body: payload,
    },
  );
}

export function revokeSharing(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/sharing`,
    { method: 'DELETE' },
  );
}

export function leaveTogether(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/leave`,
    { method: 'POST' },
  );
}

export function endSharedFlow(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/end-shared`,
    { method: 'POST' },
  );
}

export function getDiff(eventId: string): Promise<DiffRead> {
  return authedRequest<DiffRead>(
    `/api/v1/events/${encodeURIComponent(eventId)}/diff`,
  );
}

export function seedDemo(
  variant: 'candidate' | 'insufficient',
): Promise<DemoSeedResult> {
  return authedRequest<DemoSeedResult>('/api/v1/demo/seed', {
    method: 'POST',
    body: { variant },
  });
}

export function createGuidedDemo(
  payload: EventPayload,
  caseType: 'guided' | 'follow_up' = 'guided',
): Promise<EventDetail> {
  const path = caseType === 'follow_up' ? '/api/v1/demo/events?case=follow_up' : '/api/v1/demo/events';
  return authedRequest<EventDetail>(path, {
    method: 'POST',
    body: payload,
  });
}

export function acceptAsDemoPartner(eventId: string, token: string): Promise<InviteAcceptResponse> {
  return authedRequest<InviteAcceptResponse>(`/api/v1/demo/events/${encodeURIComponent(eventId)}/partner`, {
    method: 'POST',
    body: { token },
  });
}

export function shareAsDemoPartner(
  eventId: string,
  payload: Pick<ParticipantNarrative, 'share_memory' | 'share_known_info' | 'share_feelings' | 'share_hope'>,
): Promise<TogetherRead> {
  return authedRequest<TogetherRead>(`/api/v1/demo/events/${encodeURIComponent(eventId)}/partner/sharing`, {
    method: 'PUT',
    body: payload,
  });
}

export function createExperienceCardDraft(
  eventId: string,
  source: 'analysis' | 'understanding' = 'analysis',
): Promise<ExperienceCard> {
  return authedRequest<ExperienceCard>(
    `/api/v1/events/${encodeURIComponent(eventId)}/experience-cards/draft`,
    { method: 'POST', body: { source } },
  );
}

export function listEventExperienceCards(
  eventId: string,
): Promise<ExperienceCardListResponse> {
  return authedRequest<ExperienceCardListResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/experience-cards`,
  );
}

export function listExperienceCards(): Promise<ExperienceCardListResponse> {
  return authedRequest<ExperienceCardListResponse>('/api/v1/experience-cards');
}

export function getExperienceCard(cardId: string): Promise<ExperienceCard> {
  return authedRequest<ExperienceCard>(
    `/api/v1/experience-cards/${encodeURIComponent(cardId)}`,
  );
}

export function updateExperienceCard(
  cardId: string,
  payload: ExperienceCardPatch,
): Promise<ExperienceCard> {
  return authedRequest<ExperienceCard>(
    `/api/v1/experience-cards/${encodeURIComponent(cardId)}`,
    { method: 'PATCH', body: payload },
  );
}

export function saveExperienceCard(
  cardId: string,
  allowLongTerm: boolean,
): Promise<ExperienceCard> {
  return authedRequest<ExperienceCard>(
    `/api/v1/experience-cards/${encodeURIComponent(cardId)}/save`,
    { method: 'POST', body: { allow_long_term: allowLongTerm } },
  );
}

export function deleteExperienceCard(cardId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/experience-cards/${encodeURIComponent(cardId)}`,
    { method: 'DELETE' },
  );
}

export function listObservations(): Promise<ObservationListResponse> {
  return authedRequest<ObservationListResponse>('/api/v1/insights/observations');
}

export function updateObservation(
  observationId: string,
  status: LongTermObservation['status'],
): Promise<LongTermObservation> {
  return authedRequest<LongTermObservation>(
    `/api/v1/insights/observations/${encodeURIComponent(observationId)}`,
    { method: 'PATCH', body: { status } },
  );
}

export function deleteObservation(observationId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/insights/observations/${encodeURIComponent(observationId)}`,
    { method: 'DELETE' },
  );
}

export function saveZhihuReference(
  eventId: string,
  title: string,
  url: string,
): Promise<ZhihuReference> {
  return authedRequest<ZhihuReference>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu-references`,
    { method: 'POST', body: { title, url } },
  );
}

export function listZhihuReferences(
  eventId: string,
): Promise<ZhihuReferenceListResponse> {
  return authedRequest<ZhihuReferenceListResponse>(
    `/api/v1/events/${encodeURIComponent(eventId)}/zhihu-references`,
  );
}

export function deleteZhihuReference(refId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/zhihu-references/${encodeURIComponent(refId)}`,
    { method: 'DELETE' },
  );
}

export function listRememberedPrompts(
  eventId: string,
): Promise<RememberedPromptList> {
  return authedRequest<RememberedPromptList>(
    `/api/v1/events/${encodeURIComponent(eventId)}/remembered-prompts`,
  );
}

export function answerRememberedPrompt(
  eventId: string,
  observationId: string,
  decision: RememberDecision,
  note = '',
): Promise<RememberedAnswer> {
  return authedRequest<RememberedAnswer>(
    `/api/v1/events/${encodeURIComponent(eventId)}/remembered-prompts/${encodeURIComponent(observationId)}`,
    { method: 'POST', body: { decision, note } },
  );
}

export function listRememberedAnswers(
  eventId: string,
): Promise<RememberedAnswer[]> {
  return authedRequest<RememberedAnswer[]>(
    `/api/v1/events/${encodeURIComponent(eventId)}/remembered-prompts/answers`,
  );
}

export function getFollowUp(eventId: string): Promise<FollowUpFeedback | null> {
  return authedRequest<FollowUpFeedback | null>(
    `/api/v1/events/${encodeURIComponent(eventId)}/follow-up`,
  );
}

export function saveFollowUp(
  eventId: string,
  payload: FollowUpFeedbackPayload,
): Promise<FollowUpFeedback> {
  return authedRequest<FollowUpFeedback>(
    `/api/v1/events/${encodeURIComponent(eventId)}/follow-up`,
    { method: 'PUT', body: payload },
  );
}

export function deleteFollowUp(eventId: string): Promise<void> {
  return authedRequest<void>(
    `/api/v1/events/${encodeURIComponent(eventId)}/follow-up`,
    { method: 'DELETE' },
  );
}
