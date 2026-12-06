import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Collapse,
  Empty,
  Input,
  Modal,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import {
  ArrowLeftOutlined,
  CopyOutlined,
  FileSearchOutlined,
  PauseCircleOutlined,
  ReloadOutlined,
  SaveOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  deleteHypothesisReflection,
  deleteUnderstandingDecision,
  getDiff,
  getUnderstanding,
  listHypothesisReflections,
  saveHypothesisReflection,
  saveUnderstandingDecision,
} from '../api/client';
import type {
  DiffFieldComparison,
  HypothesisDecision,
  HypothesisReflectionItem,
  UnderstandingDecision,
} from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoJudgmentNote, demoQuestion } from '../demo/examples';
import { formatDateTime } from '../utils/date';

const STATE_LABEL: Record<DiffFieldComparison['state'], string> = {
  both: '双方已分享',
  owner_only: '仅发起人分享',
  participant_only: '仅参与者分享',
  neither: '双方尚未分享',
};

const DECISION_LABEL: Record<UnderstandingDecision, string> = {
  adjust: '我原来的推测需要调整',
  unsure: '我还不确定',
  different: '我仍有不同理解',
  skip: '我暂时不想评价',
};

const HYPOTHESIS_LABEL: Record<HypothesisDecision, string> = {
  more_understandable: '更能理解了',
  still_possible: '仍然有可能',
  less_fit: '我觉得不太符合',
  insufficient: '信息不足',
  no_judgment: '不做判断',
};

const QUESTION_TOPICS: Array<{ key: string; label: string; text: string }> = [
  {
    key: 'memory',
    label: '事情经过',
    text: '我想确认一下：那天你记得的经过是怎样的？',
  },
  {
    key: 'known_info',
    label: '当时知道的信息',
    text: '当时你那边知道哪些信息？有哪些是我不知道的？',
  },
  {
    key: 'feelings',
    label: '感受',
    text: '你当时是什么感受？如果不方便说也没关系。',
  },
  {
    key: 'hope',
    label: '希望对方了解的内容',
    text: '你希望我了解什么？或者你希望我们之后怎么沟通？',
  },
  {
    key: 'custom',
    label: '自己写',
    text: '',
  },
];

export default function DiffPage() {
  const { eventId } = useParams<{ eventId: string }>();
  return <DiffWorkspace key={eventId} eventId={eventId} />;
}

function readQuestionDraft(key: string) {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function DiffWorkspace({ eventId }: { eventId?: string }) {
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();
  const [decisionDraft, setDecisionDraft] = useState<{
    revision: string;
    decision: UnderstandingDecision | null;
    note: string;
  } | null>(null);
  const [sourceRevision, setSourceRevision] = useState<string | null>(null);
  const questionKey = `ur-question-draft:${eventId}`;
  const [savedQuestion, setSavedQuestion] = useState(() => readQuestionDraft(questionKey));
  const [questionTopic, setQuestionTopic] = useState(savedQuestion === null ? 'memory' : 'custom');
  const [questionDraft, setQuestionDraft] = useState(savedQuestion ?? QUESTION_TOPICS[0].text);
  const [paused, setPaused] = useState(false);

  const diffQuery = useQuery({
    queryKey: ['diff', eventId],
    queryFn: () => getDiff(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: (failureCount, err) => {
      if (err instanceof ApiError && err.status === 404) return false;
      return failureCount < 1;
    },
  });
  const understandingQuery = useQuery({
    queryKey: ['understanding', eventId],
    queryFn: () => getUnderstanding(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const reflectionsQuery = useQuery({
    queryKey: ['hypothesis-reflections', eventId],
    queryFn: () => listHypothesisReflections(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });

  const understanding = understandingQuery.data;
  const card = understandingQuery.isError ? null : understanding?.card;
  const revision = card ? understanding?.revision ?? JSON.stringify(card) : null;
  const currentDecision = decisionDraft && decisionDraft.revision === revision
    ? decisionDraft
    : { decision: understanding?.decision ?? null, note: understanding?.note ?? '' };

  const decisionMutation = useMutation({
    mutationFn: ({ decision, note }: { decision: UnderstandingDecision; note: string }) =>
      saveUnderstandingDecision(
        eventId ?? '',
        decision,
        note,
        understanding?.revision,
      ),
    onSuccess: (fresh) => {
      queryClient.setQueryData(['understanding', eventId], fresh);
      setDecisionDraft(null);
      message.success('判断已保存，只有你能看到。');
    },
    onError: (err) => {
      if (err instanceof ApiError && err.status === 409) {
        void understandingQuery.refetch();
      }
      message.error(
        err instanceof Error ? err.message : '保存判断失败，请重试。',
      );
    },
  });

  const deleteDecisionMutation = useMutation({
    mutationFn: () => deleteUnderstandingDecision(eventId ?? ''),
    onSuccess: () => {
      setDecisionDraft(null);
      void queryClient.invalidateQueries({
        queryKey: ['understanding', eventId],
      });
      message.success('这条判断已删除。');
    },
    onError: (err) => message.error(err instanceof Error ? err.message : '删除失败，请重试。'),
  });

  const reflectionMutation = useMutation({
    mutationFn: ({
      hypothesisId,
      decision,
    }: {
      hypothesisId: string;
      decision: HypothesisDecision;
    }) =>
      saveHypothesisReflection(
        eventId ?? '',
        hypothesisId,
        decision,
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['hypothesis-reflections', eventId],
      });
      message.success('你的判断已保存，默认只有你能看到。');
    },
  });

  const clearReflectionMutation = useMutation({
    mutationFn: (hypothesisId: string) =>
      deleteHypothesisReflection(eventId ?? '', hypothesisId),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['hypothesis-reflections', eventId],
      });
    },
  });

  if (!eventId) {
    return (
      <WorkspaceShell>
        <Result status="404" title="事件不存在" />
      </WorkspaceShell>
    );
  }

  if (diffQuery.isPending) {
    return (
      <WorkspaceShell>
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 10 }} />
        </Card>
      </WorkspaceShell>
    );
  }

  if (diffQuery.isError) {
    const notFound =
      diffQuery.error instanceof ApiError && diffQuery.error.status === 404;
    return (
      <WorkspaceShell>
        <Result
          status={notFound ? '404' : 'warning'}
          title={notFound ? '你还不能查看这次对照' : '暂时无法读取对照'}
          subTitle={
            notFound
              ? '邀请可能未接受、已撤销、已过期，或当前浏览器不是邀请对应的会话。'
              : diffQuery.error instanceof Error
                ? diffQuery.error.message
                : '请稍后重试。'
          }
          extra={
            <Link to={notFound ? '/' : `/events/${eventId}/together`}>
              <Button>{notFound ? '返回首页' : '返回双人空间'}</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  const diff = diffQuery.data;
  const isOwner = diff.role === 'owner';
  const partnerLabel = isOwner ? '参与者' : '发起人';
  const partnerText = (field: DiffFieldComparison) =>
    isOwner ? field.participant_text : field.owner_text;
  const ownText = (field: DiffFieldComparison) =>
    isOwner ? field.owner_text : field.participant_text;

  function applyTopic(topic: string) {
    setQuestionTopic(topic);
    const found = QUESTION_TOPICS.find((item) => item.key === topic);
    setQuestionDraft(found?.text ?? '');
  }

  async function copyQuestion() {
    try {
      await navigator.clipboard.writeText(questionDraft);
      message.success('已复制。需要你自己粘贴并发送，系统不会自动发送。');
    } catch {
      message.info('无法自动复制，请手动选择文本复制。');
    }
  }

  function saveQuestionDraft() {
    try {
      window.localStorage.setItem(questionKey, questionDraft);
      setSavedQuestion(questionDraft);
      message.success('问题草稿已保存在当前浏览器；不会自动发送。');
    } catch {
      message.info('当前浏览器无法保存草稿。');
    }
  }

  function deleteQuestionDraft() {
    try {
      window.localStorage.removeItem(questionKey);
      setSavedQuestion(null);
      setQuestionDraft('');
      setQuestionTopic('custom');
      message.success('已删除本机草稿。');
    } catch {
      message.error('无法删除本机草稿，请重试。');
    }
  }

  return (
    <WorkspaceShell demoEventId={diff.demo_case ? eventId : undefined}>
      <div className="workspace-back-row">
        <Link to={`/events/${eventId}/together`}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回双人空间
          </Button>
        </Link>
        <Tag className="stage-tag">第 4 步 · 看见两个版本 · 可选</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">只看双方明确分享的部分</span>
        <h1>{diff.event_title}</h1>
        <p>
          先看一条值得重新想想的关联，再按需展开双方版本。
          对方分享的是“对方的说法”，不是被系统认证的真相。
        </p>
      </div>

      {diff.event_title.startsWith('【虚构演示】') && (
        <Alert
          className="workspace-alert"
          type="warning"
          showIcon
          message="预置虚构演示"
          description="这个事件和“参与者分享”是预置的虚构数据，用于评委快速体验；不是实时邀请，也不是真实用户。关联由规则生成，不是 AI 语义判断。"
        />
      )}

      <div className="diff-meta-row">
        <Tag color="gold">{diff.label}</Tag>
        <Tag>{isOwner ? '你是发起人' : '你是参与者'}</Tag>
        <Tag color={diff.status === 'ready' ? 'green' : 'default'}>
          {diff.status === 'ready'
            ? '双方已有分享'
            : diff.status === 'partial'
              ? '目前只有一方分享'
              : '双方尚未分享'}
        </Tag>
        {diff.participant_shared_at && (
          <span>
            {partnerLabel}分享于{' '}
            {formatDateTime(diff.participant_shared_at)}
          </span>
        )}
      </div>

      {diff.partner_content_locked && (
        <Alert
          className="workspace-alert"
          type="info"
          showIcon
          message="先保存你自己的版本"
          description="双方都先独立写下自己的版本后，这里才会显示对方明确分享的内容。"
        />
      )}

      {diff.status === 'no_shared' ? (
        <Card className="workspace-form-card">
          <Empty description="双方还没有分享任何内容。你可以继续一个人整理，也可以回到双人空间确认分享范围。">
            <div className="review-narrative-actions">
              <Link to={`/events/${eventId}/together`}>
                <Button type="primary">返回双人空间</Button>
              </Link>
              <Link to={`/events/${eventId}/card`}>
                <Button>先记录我的收获</Button>
              </Link>
            </div>
          </Empty>
        </Card>
      ) : (
        <>
          <Card className="workspace-form-card understanding-card">
            <div className="form-card-heading">
              <div>
                <Tag color="gold">{understanding?.label ?? '规则提示'}</Tag>
                <h2>值得重新看看的问题</h2>
              </div>
            </div>

            {understandingQuery.isPending ? (
              <Skeleton active paragraph={{ rows: 3 }} />
            ) : understandingQuery.isError ? (
              <Alert
                type="warning"
                showIcon
                message="暂时无法读取理解变化卡"
                description="可以重试，或先查看下方双方已分享的版本。"
                action={<Button size="small" loading={understandingQuery.isFetching}
                  onClick={() => void understandingQuery.refetch()}>重试</Button>}
              />
            ) : understanding?.status === 'ready' && understanding.card && revision ? (
              <>
                <div className="understanding-grid">
                  <div className="understanding-block">
                    <span>你原来的理解（一种可能解释）</span>
                    <strong>{understanding.card.hypothesis_name}</strong>
                    <p>{understanding.card.hypothesis_description}</p>
                  </div>
                  <div className="understanding-block">
                    <span>对方愿意告诉你的信息</span>
                    <p className="understanding-partner-text">
                      {understanding.card.partner_text}
                    </p>
                    <div className="understanding-actions">
                      <Button
                        size="small"
                        onClick={() => setSourceRevision(revision)}
                      >
                        查看原文
                      </Button>
                      <Tag>{understanding.card.partner_label}</Tag>
                    </div>
                  </div>
                </div>

                <div className="understanding-basis">
                  <span>可以重新思考的地方</span>
                  <p>{understanding.card.basis}</p>
                </div>

                <div className="understanding-decision">
                  <strong>这条信息改变了你的想法吗？</strong>
                  <div className="reflection-options">
                    {(
                      Object.keys(DECISION_LABEL) as UnderstandingDecision[]
                    ).map((decision) => (
                      <Button
                        key={decision}
                        type={
                          currentDecision.decision === decision
                            ? 'primary'
                            : 'default'
                        }
                        size="small"
                        aria-pressed={currentDecision.decision === decision}
                        disabled={decisionMutation.isPending || deleteDecisionMutation.isPending}
                        onClick={() => setDecisionDraft({ revision, decision, note: currentDecision.note })}
                      >
                        {DECISION_LABEL[decision]}
                      </Button>
                    ))}
                  </div>
                  <Input.TextArea
                    aria-label="判断笔记"
                    value={currentDecision.note}
                    disabled={decisionMutation.isPending || deleteDecisionMutation.isPending}
                    onChange={(event) => setDecisionDraft({
                      revision, decision: currentDecision.decision, note: event.target.value,
                    })}
                    placeholder="可选：写下你愿意更新或仍然不确定的地方。"
                    rows={2}
                    maxLength={1000}
                  />
                  {diff.demo_case && (
                    <DemoSuggestion
                      value={demoJudgmentNote}
                      onApply={(value) => setDecisionDraft({ revision, decision: currentDecision.decision, note: value })}
                      disabled={decisionMutation.isPending || deleteDecisionMutation.isPending}
                    />
                  )}
                  <div className="understanding-actions">
                    <Button
                      type="primary"
                      size="small"
                      icon={<SaveOutlined />}
                      loading={decisionMutation.isPending}
                      disabled={!currentDecision.decision || deleteDecisionMutation.isPending || (
                        currentDecision.decision === understanding.decision &&
                        currentDecision.note.trim() === understanding.note
                      )}
                      onClick={() => {
                        if (currentDecision.decision) {
                          decisionMutation.mutate({ decision: currentDecision.decision, note: currentDecision.note });
                        }
                      }}
                    >
                      保存笔记与当前判断
                    </Button>
                    {understanding.decision && (
                      <Button
                        size="small"
                        danger
                        disabled={decisionMutation.isPending}
                        onClick={() => deleteDecisionMutation.mutate()}
                        loading={deleteDecisionMutation.isPending}
                      >
                        删除这条判断
                      </Button>
                    )}
                    {understanding.decided_at && (
                      <span className="muted-text">
                        上次保存 {formatDateTime(understanding.decided_at)}
                      </span>
                    )}
                  </div>
                  <p className="muted-text">
                    选好判断后可另写一句笔记。保存的判断只有你能看到。
                  </p>
                  <div className="understanding-actions">
                    <Button size="small" href="#question-draft">写下想问的问题</Button>
                    {understanding.decision && (
                      <Link to={`/events/${eventId}/card?from=understanding`}>记录自己的收获</Link>
                    )}
                  </div>
                </div>
              </>
            ) : understanding?.status === 'stale' ? (
              <Alert
                type="warning"
                showIcon
                message="原来的关联已失效"
                description={understanding.message}
                action={<Button size="small" danger loading={deleteDecisionMutation.isPending}
                  onClick={() => deleteDecisionMutation.mutate()}>清除旧判断</Button>}
              />
            ) : (
              <Alert
                type="info"
                showIcon
                message="这次没有强行给出关联"
                description={
                  understanding?.message ||
                  '双方目前分享的信息还不足以关联到你之前的推测。你也可以自己选择想核对的内容。'
                }
                action={
                  <Link
                    to={
                      isOwner
                        ? `/events/${eventId}/worlds`
                        : `/events/${eventId}/together`
                    }
                  >
                    <Button size="small">
                      {isOwner ? '看看可能解释' : '返回双人空间'}
                    </Button>
                  </Link>
                }
              />
            )}
          </Card>

          <Card className="workspace-form-card">
            <div className="form-card-heading">
              <div>
                <h2>双方版本</h2>
                <p>默认只展开一项；只显示双方明确分享的内容。</p>
              </div>
            </div>
            <Collapse
              defaultActiveKey={['memory']}
              items={diff.fields.map((field) => ({
                key: field.key,
                label: (
                  <span className="diff-collapse-label">
                    {field.label}
                    <Tag
                      color={field.state === 'both' ? 'green' : 'default'}
                    >
                      {STATE_LABEL[field.state]}
                    </Tag>
                  </span>
                ),
                children: (
                  <>
                    <div className="diff-side-grid">
                      <div className="diff-side diff-side-owner">
                        <span>
                          {isOwner ? '我的分享' : '发起人分享'}
                        </span>
                        {ownText(field) ? (
                          <p className="preserve-lines">{ownText(field)}</p>
                        ) : (
                          <p className="muted-text">
                            尚未填写或尚未分享。
                          </p>
                        )}
                      </div>
                      <div className="diff-side diff-side-participant">
                        <span>
                          {isOwner ? '参与者分享' : '我的分享'}
                        </span>
                        {partnerText(field) ? (
                          <p className="preserve-lines">
                            {partnerText(field)}
                          </p>
                        ) : (
                          <p className="muted-text">
                            尚未分享；不等于否认。
                          </p>
                        )}
                      </div>
                    </div>
                    {field.state === 'both' && field.exact_same === false && (
                      <p className="muted-text diff-inline-note">
                        表述不同只说明文字不完全相同，不等同于事实冲突；
                        感受也不需要一致。
                      </p>
                    )}
                  </>
                ),
              }))}
            />
          </Card>

          {(reflectionsQuery.data?.items.length ?? 0) > 0 && (
            <Card className="workspace-form-card">
              <div className="form-card-heading">
                <div>
                  <Tag color="gold">
                    {reflectionsQuery.data?.label ?? '规则提示'}
                  </Tag>
                  <h2>之前的可能解释，现在怎么看</h2>
                </div>
              </div>
              <p className="muted-text">
                关联只是候选提示；你的判断默认只有你能看到，也不会自动分享。
              </p>
              <div className="hypothesis-review-list">
                {reflectionsQuery.data?.items.map((item: HypothesisReflectionItem) => (
                  <div key={item.hypothesis.id} className="hypothesis-review">
                    <div className="hypothesis-review-head">
                      <strong>{item.hypothesis.name}</strong>
                      {item.decision && (
                        <Tag color="blue">
                          {HYPOTHESIS_LABEL[item.decision]}
                        </Tag>
                      )}
                    </div>
                    <p>{item.hypothesis.description}</p>
                    {item.partner_match && (
                      <div className="hypothesis-partner-note">
                        <span>
                          对方分享的「{item.partner_match.partner_label}」：
                        </span>
                        <p>{item.partner_match.partner_text}</p>
                      </div>
                    )}
                    <div className="reflection-options">
                      {(
                        Object.keys(
                          HYPOTHESIS_LABEL,
                        ) as HypothesisDecision[]
                      ).map((decision) => (
                        <Button
                          key={decision}
                          size="small"
                          type={
                            item.decision === decision
                              ? 'primary'
                              : 'default'
                          }
                          onClick={() =>
                            reflectionMutation.mutate({
                              hypothesisId: item.hypothesis.id,
                              decision,
                            })
                          }
                        >
                          {HYPOTHESIS_LABEL[decision]}
                        </Button>
                      ))}
                      {item.decision && (
                        <Button
                          size="small"
                          type="text"
                          onClick={() =>
                            clearReflectionMutation.mutate(
                              item.hypothesis.id,
                            )
                          }
                        >
                          撤销判断
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <div className="next-step-grid">
            <Card id="question-draft" className="workspace-form-card">
              <div className="form-card-heading">
                <h2>我想问对方一个问题</h2>
                <p>草稿可保存在当前浏览器，由你决定何时发送。</p>
              </div>
              <div className="question-topics">
                {QUESTION_TOPICS.map((topic) => (
                  <Button
                    key={topic.key}
                    size="small"
                    type={questionTopic === topic.key ? 'primary' : 'default'}
                    onClick={() => applyTopic(topic.key)}
                  >
                    {topic.label}
                  </Button>
                ))}
              </div>
              <Input.TextArea
                aria-label="问题草稿"
                value={questionDraft}
                onChange={(event) => setQuestionDraft(event.target.value)}
                rows={4}
                maxLength={1000}
                placeholder="写下一个你愿意问的问题；也可以先留空。"
              />
              {diff.demo_case && <DemoSuggestion value={demoQuestion} onApply={setQuestionDraft} />}
              <div className="review-narrative-actions">
                <Button
                  size="small"
                  icon={<CopyOutlined />}
                  onClick={() => void copyQuestion()}
                  disabled={!questionDraft.trim()}
                >
                  复制
                </Button>
                <Button
                  size="small"
                  onClick={saveQuestionDraft}
                  disabled={!questionDraft.trim()}
                >
                  保存在本机
                </Button>
                {savedQuestion !== null && (
                  <Button size="small" onClick={deleteQuestionDraft}>删除本机草稿</Button>
                )}
              </div>
            </Card>

            <Card className="workspace-form-card">
              <div className="form-card-heading">
                <h2>我暂时不想继续</h2>
                <p>暂停不是失败，也不需要给出理由。</p>
              </div>
              <Button
                icon={<PauseCircleOutlined />}
                onClick={() => setPaused(true)}
              >
                先停在这里
              </Button>
              {paused && (
                <Alert
                  className="workspace-alert"
                  type="info"
                  showIcon
                  message="你可以先停在这里"
                  description="你可以稍后回来，也可以直接去记录自己的收获。"
                />
              )}
              <div className="review-narrative-actions">
                <Link to={`/events/${eventId}/card`}>
                  <Button>去经验卡</Button>
                </Link>
                <Link to="/events">
                  <Button type="text">返回我的事件</Button>
                </Link>
              </div>
            </Card>

            <Card className="workspace-form-card">
              <div className="form-card-heading">
                <h2>我想记录自己的收获</h2>
                <p>带入你确认过的理解变化；仍可修改后再保存。</p>
              </div>
              <Link to={`/events/${eventId}/card?from=understanding`}>
                <Button type="primary">进入经验卡</Button>
              </Link>
              <p className="muted-text">
                经验卡默认不纳入长期观察，也不会自动分享给对方。
              </p>
            </Card>
          </div>

          {isOwner && (
            <Card className="workspace-form-card">
              <div className="form-card-heading">
                <div>
                  <h2>看看其他人如何理解类似经历</h2>
                  <p>
                    只发送你确认过的公开关键词；知乎回答是其他人的经历，
                    不代表当前关系的事实。
                  </p>
                </div>
                <Link to={`/events/${eventId}/zhihu`}>
                  <Button>打开其他人的经验</Button>
                </Link>
              </div>
            </Card>
          )}

          <div className="diff-refresh-row">
            <Button
              icon={<ReloadOutlined />}
              onClick={() => {
                void diffQuery.refetch();
                void understandingQuery.refetch();
                void reflectionsQuery.refetch();
              }}
              loading={diffQuery.isFetching}
            >
              重新读取当前分享
            </Button>
            <span>
              <FileSearchOutlined /> 修改、撤回、退出或结束后，旧内容不会再从接口返回。
            </span>
          </div>
        </>
      )}

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="撤回分享的范围"
        description="撤回分享可以阻止系统继续展示；但对方此前已经看到或自行保存的内容，无法通过系统收回。"
      />

      <Modal
        open={sourceRevision !== null && sourceRevision === revision}
        title="对方明确分享的原文"
        onCancel={() => setSourceRevision(null)}
        footer={
          <Button type="primary" onClick={() => setSourceRevision(null)}>
            关闭
          </Button>
        }
        centered
        width={640}
      >
        {card ? (
          <>
            <p className="muted-text">
              {card.partner_label}
              {card.partner_shared_at
                ? ` · 分享于 ${formatDateTime(
                    card.partner_shared_at,
                  )}`
                : ''}
            </p>
            <p className="preserve-lines">
              {card.partner_text}
            </p>
          </>
        ) : (
          <Empty description="这条关联当前不可用，可能已被撤回或修改。" />
        )}
      </Modal>
    </WorkspaceShell>
  );
}
