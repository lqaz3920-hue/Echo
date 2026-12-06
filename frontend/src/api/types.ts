export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  stage: number;
  checks: Record<string, string>;
  timestamp: string;
}

export interface MetaResponse {
  app_name: string;
  project_name: string;
  api_version: string;
  stage: number;
  modes: {
    llm: string;
    zhihu: string;
    demo: boolean;
  };
  features: Record<string, boolean>;
  storage?: {
    database: string;
    scope: string;
  };
  llm?: {
    mode: 'mock' | 'real';
    provider: string;
    model: string;
    third_party: boolean;
    configured: boolean;
    max_output_tokens?: number;
    policy_version: string;
  };
  zhihu?: {
    mode: 'mock' | 'real';
    third_party: boolean;
    configured: boolean;
    result_count: number;
    policy_version: string;
  };
  disclaimers: string[];
}

export interface SessionLimits {
  anonymous_session: boolean;
  recoverable_after_browser_clear: boolean;
  recoverable_after_device_change: boolean;
  local_development_only: boolean;
}

export interface MeResponse {
  user: {
    id: string;
    display_name: string;
  };
  session: {
    expires_at: string;
    anonymous: boolean;
    cookie_secure: boolean;
    same_site: string;
  };
  csrf_token: string;
  limits: SessionLimits;
  notices: string[];
}

export interface SelfCard {
  source: 'rules';
  is_ai_generated: boolean;
  label: string;
  summary: string;
  prompts: string[];
  disclaimer: string;
  next_step: string;
}

export interface EventItem {
  id: string;
  title: string;
  relationship_type: string | null;
  purpose_preview: string;
  created_at: string;
  updated_at: string;
}

export interface EventListResponse {
  items: EventItem[];
  total: number;
}

export interface EventDetail {
  id: string;
  title: string;
  purpose: string;
  feeling: string;
  relationship_type: string | null;
  created_at: string;
  updated_at: string;
  self_card: SelfCard;
  demo_case?: string | null;
}

export interface EventPayload {
  title: string;
  purpose: string;
  feeling: string;
  relationship_type?: string | null;
}

export type EventUpdatePayload = Partial<EventPayload>;

export type AnalysisCategory =
  | 'fact'
  | 'inference'
  | 'expectation'
  | 'unknown';

export interface NarrativeResponse {
  content: string;
  exists: boolean;
  updated_at: string | null;
}

export interface AnalysisItem {
  id: string;
  category: AnalysisCategory;
  text: string;
  source_excerpt: string | null;
  user_edited: boolean;
  order_index: number;
}

export interface AnalysisRun {
  id: string;
  provider: string;
  model: string;
  mode: 'mock' | 'real';
  is_ai_generated: boolean;
  label: string;
  prompt_version: string;
  created_at: string;
}

export interface AnalysisResponse {
  run: AnalysisRun | null;
  items: AnalysisItem[];
  stale: boolean;
  llm_consent: boolean;
  consent_policy_version: string;
  narrative_updated_at: string | null;
}

export interface Hypothesis {
  id: string;
  name: string;
  description: string;
  why_compatible: string;
  missing_info: string;
  gentle_question: string;
  order_index: number;
}

export interface HypothesisRun {
  id: string;
  provider: string;
  model: string;
  mode: 'mock' | 'real';
  is_ai_generated: boolean;
  label: string;
  prompt_version: string;
  created_at: string;
}

export interface HypothesesResponse {
  run: HypothesisRun | null;
  items: Hypothesis[];
  stale: boolean;
  llm_consent: boolean;
  consent_policy_version: string;
  narrative_updated_at: string | null;
}

export type FeedbackTopic =
  | 'fact_inference'
  | 'accusation'
  | 'feelings_expectations'
  | 'other_space'
  | 'hypothesis_risk';

export interface ExpressionPoint {
  topic: FeedbackTopic;
  quote: string | null;
  observation: string;
  suggestion: string | null;
  hypothesis_name: string | null;
}

export interface ExpressionFeedback {
  summary: string;
  points: ExpressionPoint[];
  rewrite_suggestion: string | null;
}

export interface ExpressionCheck {
  id: string;
  draft_text: string;
  feedback: ExpressionFeedback;
  provider: string;
  model: string;
  mode: 'mock' | 'real';
  is_ai_generated: boolean;
  label: string;
  prompt_version: string;
  created_at: string;
  stale: boolean;
}

export interface ExpressionCheckResponse {
  check: ExpressionCheck | null;
  llm_consent: boolean;
  consent_policy_version: string;
}

export interface ZhihuSearchItem {
  title: string;
  author: string;
  url: string | null;
  summary: string;
  content_type: string;
  vote_up_count: number;
  edit_time: number | null;
  authority_level: string | null;
}

export interface ZhihuScrubResponse {
  scrubbed_query: string;
  changed: boolean;
  removed: string[];
  warnings: string[];
}

export interface ZhihuSearchRead {
  run_id: string | null;
  query: string;
  items: ZhihuSearchItem[];
  mode: 'mock' | 'real';
  provider: string;
  label: string;
  result_count: number;
  from_cache: boolean;
  searched_at: string | null;
  zhihu_consent: boolean;
  consent_policy_version: string;
}

export interface InviteCreated {
  token: string;
  invite_path: string;
  status: string;
  estimated_minutes: number;
  expires_at: string;
}

export interface InviteStatus {
  exists: boolean;
  status: string | null;
  estimated_minutes: number | null;
  expires_at: string | null;
  accepted_at: string | null;
  declined_at: string | null;
  revoked_at: string | null;
  participant_active: boolean;
  participant_joined_at: string | null;
}

export interface InvitePreview {
  status: string;
  valid: boolean;
  event_id: string | null;
  event_title: string | null;
  purpose: string | null;
  estimated_minutes: number | null;
  expires_at: string | null;
  message: string;
}

export interface InviteAcceptResponse {
  event_id: string;
  status: string;
  together_path: string;
}

export interface ParticipantNarrative {
  memory: string;
  known_info: string;
  feelings: string;
  hope: string;
  share_memory: boolean;
  share_known_info: boolean;
  share_feelings: boolean;
  share_hope: boolean;
  shared_at: string | null;
  updated_at: string | null;
}

export interface SharedNarrative {
  memory: string | null;
  known_info: string | null;
  feelings: string | null;
  hope: string | null;
  shared_at: string;
}

export interface TogetherRead {
  demo_case?: string | null;
  demo_version_example?: Pick<ParticipantNarrative, 'memory' | 'known_info' | 'feelings' | 'hope'> | null;
  demo_partner_example?: Pick<ParticipantNarrative, 'memory' | 'known_info' | 'feelings' | 'hope'> | null;
  event_id: string;
  event_title: string;
  event_purpose: string;
  role: 'owner' | 'participant';
  estimated_minutes: number;
  invite_status: string | null;
  invite_expires_at: string | null;
  participant_active: boolean;
  participant_left: boolean;
  me: ParticipantNarrative;
  partner_shared: SharedNarrative | null;
  partner_shared_available: boolean;
}

export interface PrefillItem {
  category: AnalysisCategory;
  label: string;
  text: string;
  source_excerpt: string | null;
}

export interface SharePrefill {
  event_id: string;
  exists: boolean;
  narrative_excerpt: string;
  event_feeling: string;
  items: PrefillItem[];
  hypotheses: Array<{ id: string; name: string }>;
  note: string;
}

export interface ShareDraft {
  memory: string;
  known_info: string;
  feelings: string;
  hope: string;
  provider: string;
  model: string;
  mode: 'mock' | 'real';
  is_ai_generated: boolean;
  label: string;
  prompt_version: string;
  share_draft_consent: boolean;
  consent_policy_version: string;
}

export type UnderstandingDecision =
  | 'adjust'
  | 'unsure'
  | 'different'
  | 'skip';

export type HypothesisDecision =
  | 'more_understandable'
  | 'still_possible'
  | 'less_fit'
  | 'insufficient'
  | 'no_judgment';

export type UnderstandingStatus =
  | 'ready'
  | 'no_hypotheses'
  | 'no_own_version'
  | 'no_partner_share'
  | 'insufficient'
  | 'stale';

export interface UnderstandingCard {
  hypothesis_id: string;
  hypothesis_name: string;
  hypothesis_description: string;
  partner_field: DiffFieldKey;
  partner_label: string;
  partner_text: string | null;
  partner_shared_at: string | null;
  matched_terms: string[];
  basis: string;
}

export interface UnderstandingRead {
  event_id: string;
  role: 'owner' | 'participant';
  status: UnderstandingStatus;
  generated_by: 'rules';
  label: string;
  disclaimer: string;
  card: UnderstandingCard | null;
  revision?: string | null;
  decision: UnderstandingDecision | null;
  note: string;
  decided_at: string | null;
  stale: boolean;
  has_own_version: boolean;
  partner_shared_available: boolean;
  message: string;
}

export interface HypothesisReflectionItem {
  hypothesis: Hypothesis;
  partner_match: UnderstandingCard | null;
  decision: HypothesisDecision | null;
  note: string;
  updated_at: string | null;
}

export interface HypothesisReflectionList {
  event_id: string;
  generated_by: 'rules';
  label: string;
  disclaimer: string;
  status: UnderstandingStatus;
  has_own_version: boolean;
  partner_shared_available: boolean;
  items: HypothesisReflectionItem[];
  message: string;
}

export interface DemoSeedResult {
  event_id: string;
  variant: 'candidate' | 'insufficient';
  path: string;
  label: string;
}

export type DiffFieldKey = 'memory' | 'known_info' | 'feelings' | 'hope';
export type DiffState = 'both' | 'owner_only' | 'participant_only' | 'neither';

export interface DiffFieldComparison {
  key: DiffFieldKey;
  label: string;
  owner_text: string | null;
  participant_text: string | null;
  state: DiffState;
  exact_same: boolean | null;
}

export interface DiffObservation {
  kind:
    | 'both_shared'
    | 'different_wording'
    | 'one_sided'
    | 'feeling_difference'
    | 'insufficient';
  title: string;
  description: string;
}

export interface DiffRead {
  demo_case?: string | null;
  event_id: string;
  event_title: string;
  role: 'owner' | 'participant';
  status: 'no_shared' | 'partial' | 'ready';
  generated_by: 'rules';
  label: string;
  disclaimer: string;
  fields: DiffFieldComparison[];
  observations: DiffObservation[];
  open_questions: string[];
  owner_shared_at: string | null;
  participant_shared_at: string | null;
  has_own_version: boolean;
  partner_shared_available: boolean;
  partner_content_locked: boolean;
}

export type ExperienceCardStatus = 'draft' | 'saved';
export type ReflectionDecision =
  | 'update'
  | 'uncertain'
  | 'not_helpful'
  | 'discard'
  | 'skip';

export interface SharedContext {
  field: string;
  label: string;
  text: string;
  shared_at: string | null;
}

export interface ExperienceCard {
  id: string;
  event_id: string;
  event_title: string;
  status: ExperienceCardStatus;
  title: string;
  noticed: string;
  inference: string;
  feeling_expectation: string;
  new_info: string;
  open_questions: string;
  helpful_action: string;
  takeaway: string;
  next_action: string;
  field_sources: Record<string, string>;
  shared_refs: string[];
  shared_context: SharedContext[];
  invalid_shared_refs: string[];
  shared_reflection_decision: ReflectionDecision | null;
  shared_reflection_note: string;
  allow_long_term: boolean;
  generation_mode: 'rules' | 'manual' | 'llm';
  is_ai_generated: boolean;
  label: string;
  confirmed_at: string | null;
  saved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExperienceCardListResponse {
  items: ExperienceCard[];
}

export type ExperienceCardPatch = Partial<
  Pick<
    ExperienceCard,
    | 'noticed'
    | 'inference'
    | 'feeling_expectation'
    | 'new_info'
    | 'open_questions'
    | 'helpful_action'
    | 'takeaway'
    | 'next_action'
    | 'shared_reflection_note'
  >
> & {
  shared_refs?: string[];
  shared_reflection_decision?: ReflectionDecision | null;
};

export interface ObservationSourceCard {
  id: string;
  title: string;
  event_id: string;
}

export interface LongTermObservation {
  id: string;
  theme_key: string;
  text: string;
  sample_count: number;
  status: 'pending' | 'accepted' | 'watching' | 'dismissed';
  generated_by: 'rules';
  label: string;
  source_cards: ObservationSourceCard[];
  created_at: string;
  updated_at: string;
}

export interface ObservationListResponse {
  items: LongTermObservation[];
  note: string;
}

export interface RememberedPromptSource {
  id: string;
  title: string;
  event_id: string;
  takeaway: string;
}

export interface RememberedPrompt {
  observation_id: string;
  theme_label: string;
  prompt: string;
  source_cards: RememberedPromptSource[];
  based_on: 'rules';
  label: string;
  caveat: string;
}

export interface RememberedPromptList {
  items: RememberedPrompt[];
  note: string;
}

export type RememberDecision = 'similar' | 'different' | 'unsure' | 'muted';

export interface RememberedAnswer {
  id: string;
  event_id: string;
  observation_id: string;
  theme_label: string;
  decision: RememberDecision;
  decision_label: string;
  note: string;
  source_cards: RememberedPromptSource[];
  created_at: string;
  updated_at: string;
}

export type Communicated = 'yes' | 'no' | 'planned';
export type GotNewInfo = 'yes' | 'no' | 'unclear';
export type Helpfulness = 'helpful' | 'neutral' | 'not_helpful';

export interface FollowUpFeedbackPayload {
  communicated: Communicated;
  got_new_info: GotNewInfo;
  helpfulness: Helpfulness;
  feeling_note?: string;
}

export interface FollowUpFeedback {
  id: string;
  event_id: string;
  communicated: Communicated;
  communicated_label: string;
  got_new_info: GotNewInfo;
  got_new_info_label: string;
  helpfulness: Helpfulness;
  helpfulness_label: string;
  feeling_note: string;
  created_at: string;
  updated_at: string;
}

export interface ZhihuReference {
  id: string;
  event_id: string;
  title: string;
  author: string;
  url: string;
  summary: string;
  content_type: string;
  provider: string;
  mode: 'real';
  created_at: string;
}

export interface ZhihuReferenceListResponse {
  items: ZhihuReference[];
}
