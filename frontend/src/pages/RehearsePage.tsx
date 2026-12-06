import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Empty,
  Input,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import { ArrowLeftOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  ApiError,
  fetchMeta,
  generateExpressionCheck,
  getAnalysis,
  getEvent,
  getExpressionCheck,
  getHypotheses,
  getNarrative,
} from '../api/client';
import type { FeedbackTopic } from '../api/types';
import LlmConsentModal from '../components/LlmConsentModal';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoExpression } from '../demo/examples';
import { formatAnalysisPreview } from '../utils/analysis';
import { formatDateTime } from '../utils/date';

const TOPIC_CONFIG: Record<
  FeedbackTopic,
  { label: string; hint: string; tone: string }
> = {
  fact_inference: {
    label: '事实与推测',
    hint: '检查是否把猜测说成了事实。',
    tone: 'fact',
  },
  accusation: {
    label: '指责性表达',
    hint: '检查概括、读心或评判性语言。',
    tone: 'inference',
  },
  feelings_expectations: {
    label: '感受与期待',
    hint: '检查自己的感受和期待是否说清楚。',
    tone: 'expectation',
  },
  other_space: {
    label: '对方的解释空间',
    hint: '检查是否给对方解释、拒绝或改期的余地。',
    tone: 'unknown',
  },
  hypothesis_risk: {
    label: '不同假设下的风险',
    hint: '同一句话在不同解释下可能带来的沟通风险。',
    tone: 'risk',
  },
};

const TOPIC_ORDER: FeedbackTopic[] = [
  'fact_inference',
  'accusation',
  'feelings_expectations',
  'other_space',
  'hypothesis_risk',
];

export default function RehearsePage() {
  const { eventId } = useParams<{ eventId: string }>();
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();
  const [draft, setDraft] = useState('');
  const [dirty, setDirty] = useState(false);
  const [consentOpen, setConsentOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const eventQuery = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => getEvent(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: (failureCount, err) => {
      if (err instanceof ApiError && err.status === 404) return false;
      return failureCount < 1;
    },
  });
  const narrativeQuery = useQuery({
    queryKey: ['narrative', eventId],
    queryFn: () => getNarrative(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const analysisQuery = useQuery({
    queryKey: ['analysis', eventId],
    queryFn: () => getAnalysis(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const hypothesesQuery = useQuery({
    queryKey: ['hypotheses', eventId],
    queryFn: () => getHypotheses(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const expressionQuery = useQuery({
    queryKey: ['expression-check', eventId],
    queryFn: () => getExpressionCheck(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const metaQuery = useQuery({
    queryKey: ['meta'],
    queryFn: fetchMeta,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!dirty && expressionQuery.data?.check) {
      setDraft(expressionQuery.data.check.draft_text);
    }
  }, [expressionQuery.data?.check, dirty]);

  const generateMutation = useMutation({
    mutationFn: (consent: boolean) =>
      generateExpressionCheck(eventId ?? '', draft.trim(), consent),
    onSuccess: (data) => {
      queryClient.setQueryData(['expression-check', eventId], data);
      setDirty(false);
      setConsentOpen(false);
      setError(null);
      message.success(
        data.check?.mode === 'mock'
          ? '已生成 Mock 表达反馈。'
          : '已生成表达反馈，请自行判断是否采用。',
      );
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '生成失败，请重试。');
    },
  });

  if (!eventId) {
    return (
      <WorkspaceShell>
        <Result
          status="404"
          title="事件不存在"
          extra={
            <Link to="/events">
              <Button type="primary">返回我的事件</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  if (eventQuery.isPending) {
    return (
      <WorkspaceShell>
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 8 }} />
        </Card>
      </WorkspaceShell>
    );
  }

  if (eventQuery.isError) {
    const notFound =
      eventQuery.error instanceof ApiError && eventQuery.error.status === 404;
    return (
      <WorkspaceShell>
        <Result
          status={notFound ? '404' : 'warning'}
          title={notFound ? '事件不存在或已删除' : '暂时无法读取事件'}
          subTitle={
            eventQuery.error instanceof Error
              ? eventQuery.error.message
              : '请稍后重试。'
          }
          extra={
            <div className="result-actions">
              {!notFound && (
                <Button
                  type="primary"
                  onClick={() => void eventQuery.refetch()}
                >
                  重试
                </Button>
              )}
              <Link to="/events">
                <Button>返回我的事件</Button>
              </Link>
            </div>
          }
        />
      </WorkspaceShell>
    );
  }

  const event = eventQuery.data;
  const provider = metaQuery.data?.llm;
  const isMock = provider?.mode !== 'real';
  const modelReady = Boolean(provider && (isMock || provider.configured));
  const narrative = narrativeQuery.data;
  const hypotheses = hypothesesQuery.data;
  const expression = expressionQuery.data;
  const check = expression?.check;
  const canGenerate = Boolean(
    narrative?.exists &&
      narrative.content.trim() &&
      draft.trim() &&
      modelReady &&
      !generateMutation.isPending,
  );

  const hypothesisNames =
    hypotheses?.items.map((item) => item.name).join('、') ||
    '（尚未生成可能世界摘要）';

  const consentPreview = [
    `事件经过：\n${narrative?.content ?? ''}`,
    `当前保留的四类整理：\n${formatAnalysisPreview(analysisQuery.data)}`,
    `准备说的话：\n${draft}`,
    `当前可能世界摘要：\n${hypothesisNames}`,
  ].join('\n\n');

  function openConsent() {
    if (!canGenerate) return;
    setError(null);
    setConsentOpen(true);
  }

  return (
    <WorkspaceShell demoEventId={event.demo_case ? event.id : undefined}>
      <div className="workspace-back-row">
        <Link to={`/events/${event.id}/worlds`}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回可能世界
          </Button>
        </Link>
        <Tag className="stage-tag">第 2 步 · 表达练习</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">表达压力测试</span>
        <h1>{event.title}</h1>
        <p>
          写下你准备说的话，看看它是否把推测说成事实、是否包含指责、
          是否表达了自己的感受和期待，以及是否给对方留下解释和拒绝的空间。
        </p>
      </div>

      {provider?.mode === 'mock' ? (
        <Alert
          className="workspace-alert"
          type="info"
          showIcon
          message="当前为 Mock 演示模式"
          description="不会发送第三方；反馈会明确标注为 Mock，仅用于演示交互。"
        />
      ) : provider ? (
        <Alert
          className="workspace-alert"
          type={provider.configured ? 'warning' : 'error'}
          showIcon
          message={
            provider.configured ? '当前为真实模型模式' : '真实模型尚未配置'
          }
          description={
            provider.configured
              ? `发送范围：事件经过、你当前保留的四类整理、准备说的话、当前可能世界摘要。接收方：${provider.provider} / ${provider.model}。不发送身份信息。“事实”仅代表你的陈述，不是独立核实结果。`
              : '服务端缺少 API Key，生成会失败。'
          }
        />
      ) : (
        <Alert
          className="workspace-alert"
          type="warning"
          showIcon
          message="暂时无法读取模型配置"
          description="请确认后端 /api/v1/meta 可访问后重试。"
        />
      )}

      {narrativeQuery.isPending || expressionQuery.isPending ? (
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 7 }} />
        </Card>
      ) : narrativeQuery.isError || expressionQuery.isError ? (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="暂时无法读取表达练习"
          description={
            (narrativeQuery.error ?? expressionQuery.error) instanceof Error
              ? (narrativeQuery.error ?? expressionQuery.error)?.message
              : '请稍后重试。'
          }
          action={
            <Button
              size="small"
              onClick={() => {
                void narrativeQuery.refetch();
                void expressionQuery.refetch();
              }}
            >
              重试
            </Button>
          }
        />
      ) : !narrative?.exists || !narrative.content.trim() ? (
        <Card className="workspace-form-card">
          <Empty description="还没有事件经过。先完成单人整理，再练习表达。">
            <Link to={`/events/${event.id}/review`}>
              <Button type="primary">去写事件经过</Button>
            </Link>
          </Empty>
        </Card>
      ) : (
        <>
          <Card className="workspace-form-card">
            <div className="form-card-heading">
              <h2>我准备这样说</h2>
              <p>
                可以写还没发出去的话。反馈不是对错判断，也不要求你采用改写建议。
              </p>
            </div>
            <Input.TextArea
              value={draft}
              onChange={(event) => {
                setDraft(event.target.value);
                setDirty(true);
              }}
              placeholder="例如：你总是不提前说，是不是根本不在意这次见面？"
              rows={6}
              maxLength={3000}
              showCount
            />
            {event.demo_case && (
              <DemoSuggestion
                value={demoExpression}
                onApply={(value) => {
                  setDraft(value);
                  setDirty(true);
                }}
                disabled={generateMutation.isPending}
              />
            )}
            <div className="review-narrative-actions">
              <Button
                type="primary"
                icon={check ? <ReloadOutlined /> : undefined}
                onClick={openConsent}
                disabled={!canGenerate}
                loading={generateMutation.isPending}
              >
                {check ? '重新生成反馈' : '生成表达反馈'}
              </Button>
              <Link to={`/events/${event.id}/worlds`}>
                <Button>查看可能世界</Button>
              </Link>
              {dirty && check && (
                <span className="review-hint">
                  草稿有未生成的修改。
                </span>
              )}
            </div>
          </Card>

          {error && !consentOpen && (
            <Alert
              className="workspace-alert"
              type="error"
              showIcon
              message="生成失败"
              description={error}
              closable
              onClose={() => setError(null)}
            />
          )}

          {!check ? (
            <Card className="workspace-form-card">
              <Empty description="还没有表达反馈。生成前会先请你确认发送范围。" />
            </Card>
          ) : (
            <Card className="workspace-form-card">
              <div className="analysis-meta-row">
                <Tag color={check.mode === 'mock' ? 'gold' : 'green'}>
                  {check.label}
                </Tag>
                <span>
                  {check.provider} / {check.model} ·{' '}
                  {formatDateTime(check.created_at)}
                </span>
              </div>

              {check.stale && (
                <Alert
                  className="workspace-alert"
                  type="warning"
                  showIcon
                  message="事件经过、四类整理或可能世界已变化"
                  description="当前反馈可能基于旧上下文，建议重新生成。"
                />
              )}

              <Alert
                className="workspace-alert"
                type="info"
                showIcon
                message="这是一次表达练习"
                description="它不判断谁对谁错，也不预测关系结果；改写建议只是参考。"
              />

              <p className="expression-summary">{check.feedback.summary}</p>

              {check.feedback.points.length === 0 && (
                <Alert
                  className="workspace-alert"
                  type="warning"
                  showIcon
                  message="模型没有返回具体反馈"
                  description="可能是草稿太短，也可能是模型服务异常。可以补充草稿后重试，或检查模型配置/额度。"
                />
              )}

              <div className="feedback-grid">
                {TOPIC_ORDER.map((topic) => {
                  const config = TOPIC_CONFIG[topic];
                  const points = check.feedback.points.filter(
                    (point) => point.topic === topic,
                  );
                  if (points.length === 0) return null;
                  return (
                    <section
                      key={topic}
                      className={`feedback-section feedback-${config.tone}`}
                    >
                      <div className="feedback-head">
                        <h3>{config.label}</h3>
                        <Tag>{points.length}</Tag>
                      </div>
                      <p className="feedback-hint">{config.hint}</p>
                      {points.map((point, index) => (
                        <div
                          className="feedback-point"
                          key={`${topic}-${index}`}
                        >
                          {point.hypothesis_name && (
                            <Tag className="feedback-hypothesis">
                              {point.hypothesis_name}
                            </Tag>
                          )}
                          {point.quote && (
                            <blockquote className="feedback-quote">
                              {point.quote}
                            </blockquote>
                          )}
                          <p>{point.observation}</p>
                          {point.suggestion && (
                            <p className="feedback-suggestion">
                              可以试试：{point.suggestion}
                            </p>
                          )}
                        </div>
                      ))}
                    </section>
                  );
                })}
              </div>

              {check.feedback.rewrite_suggestion && (
                <div className="rewrite-card">
                  <span>可选改写建议 · 不要求采用</span>
                  <p>{check.feedback.rewrite_suggestion}</p>
                </div>
              )}
              {event.demo_case && (
                <div className="review-next-actions">
                  <Link to={`/events/${event.id}/invite`}>
                    <Button type="primary">继续：邀请并共同回看</Button>
                  </Link>
                </div>
              )}
            </Card>
          )}
        </>
      )}

      <LlmConsentModal
        open={consentOpen}
        title="表达反馈前的确认"
        preview={consentPreview}
        provider={provider}
        warning={
          check
            ? '重新生成会替换当前表达反馈；草稿文字仍保留在输入框。'
            : null
        }
        error={error}
        loading={generateMutation.isPending}
        onCancel={() => {
          setConsentOpen(false);
          setError(null);
        }}
        onConfirm={() => generateMutation.mutate(true)}
      />
    </WorkspaceShell>
  );
}
