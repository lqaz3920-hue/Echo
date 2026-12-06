import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Empty,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import { ArrowLeftOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  ApiError,
  fetchMeta,
  generateHypotheses,
  getAnalysis,
  getEvent,
  getHypotheses,
  getNarrative,
} from '../api/client';
import type { HypothesesResponse } from '../api/types';
import LlmConsentModal from '../components/LlmConsentModal';
import WorkspaceShell from '../components/WorkspaceShell';
import { formatAnalysisPreview } from '../utils/analysis';
import { formatDateTime } from '../utils/date';

export default function WorldsPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();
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
  const hypothesesQuery = useQuery({
    queryKey: ['hypotheses', eventId],
    queryFn: () => getHypotheses(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const analysisQuery = useQuery({
    queryKey: ['analysis', eventId],
    queryFn: () => getAnalysis(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const metaQuery = useQuery({
    queryKey: ['meta'],
    queryFn: fetchMeta,
    staleTime: 60_000,
  });

  const generateMutation = useMutation({
    mutationFn: (consent: boolean) =>
      generateHypotheses(eventId ?? '', consent),
    onSuccess: (data) => {
      queryClient.setQueryData(['hypotheses', eventId], data);
      setConsentOpen(false);
      setError(null);
      message.success(
        data.run?.mode === 'mock'
          ? '已生成 Mock 演示假设。'
          : '已生成可能世界，请自行核对。',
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
  const analysisPreview = formatAnalysisPreview(analysisQuery.data);
  const canGenerate = Boolean(
    narrative?.exists && narrative.content.trim() && modelReady,
  );

  function openConsent() {
    if (!canGenerate) return;
    setError(null);
    setConsentOpen(true);
  }

  return (
    <WorkspaceShell demoEventId={event.demo_case ? event.id : undefined}>
      <div className="workspace-back-row">
        <Link to={`/events/${event.id}`}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回事件
          </Button>
        </Link>
        <Tag className="stage-tag">第 2 步 · 换几个角度</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">三个可能世界</span>
        <h1>{event.title}</h1>
        <p>
          根据你已经写下的信息，提出最多三个有区别、且不矛盾的可能解释。
          这些只是假设，用于帮助你思考和练习表达，不代表对方的真实想法。
        </p>
      </div>

      {provider?.mode === 'mock' ? (
        <Alert
          className="workspace-alert"
          type="info"
          showIcon
          message="当前为 Mock 演示模式"
          description="不会把内容发送给第三方模型；结果会明确标注为 Mock。真实模型需要本地配置 Key。"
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
              ? `只把“事件经过”和你当前保留的四类整理发送给 ${provider.provider} / ${provider.model}；不发送事件名称、目的、感受或身份信息。“事实”仅代表你的陈述，不是独立核实结果。`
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

      {narrativeQuery.isPending || hypothesesQuery.isPending ? (
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 6 }} />
        </Card>
      ) : narrativeQuery.isError || hypothesesQuery.isError ? (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="暂时无法读取可能世界"
          description={
            (narrativeQuery.error ?? hypothesesQuery.error) instanceof Error
              ? (narrativeQuery.error ?? hypothesesQuery.error)?.message
              : '请稍后重试。'
          }
          action={
            <Button
              size="small"
              onClick={() => {
                void narrativeQuery.refetch();
                void hypothesesQuery.refetch();
              }}
            >
              重试
            </Button>
          }
        />
      ) : !narrative?.exists || !narrative.content.trim() ? (
        <Card className="workspace-form-card">
          <Empty description="还没有事件经过。先完成单人整理，才有足够信息生成可能世界。">
            <Link to={`/events/${event.id}/review`}>
              <Button type="primary">去写事件经过</Button>
            </Link>
          </Empty>
        </Card>
      ) : hypotheses?.run ? (
        <>
          <div className="analysis-meta-row">
            <Tag color={hypotheses.run.mode === 'mock' ? 'gold' : 'green'}>
              {hypotheses.run.label}
            </Tag>
            <span>
              {hypotheses.run.provider} / {hypotheses.run.model} ·{' '}
              {formatDateTime(hypotheses.run.created_at)}
            </span>
            <Button
              type="link"
              size="small"
              icon={<ReloadOutlined />}
              onClick={openConsent}
              disabled={!canGenerate}
            >
              重新生成
            </Button>
          </div>

          {hypotheses.stale && (
            <Alert
              className="workspace-alert"
              type="warning"
              showIcon
              message="事件经过或四类整理已变化，当前假设可能过期"
              description="建议重新生成可能世界。"
            />
          )}

          <Alert
            className="workspace-alert"
            type="info"
            showIcon
            message="这些是假设，不是事实"
            description="它们用于帮助你思考和练习表达，不代表对方的真实想法，也没有概率或“最可能”排序。"
          />

          {hypotheses.items.length < 3 && hypotheses.items.length > 0 && (
            <p className="workspace-fineprint">
              模型根据现有信息只给出了 {hypotheses.items.length} 个假设，没有为了凑满三个而虚构。
            </p>
          )}

          {hypotheses.items.length === 0 && (
            <Alert
              className="workspace-alert"
              type="warning"
              showIcon
              message="模型没有返回可能世界"
              description="可能是信息不足，也可能是模型服务异常。可以补充叙述、检查模型额度，或稍后重试。"
            />
          )}

          <div className="world-grid">
            {hypotheses.items.map((item, index) => (
              <Card
                key={item.id}
                className="world-card"
                title={
                  <span className="world-title">
                    <span className="world-index">假设 {index + 1}</span>
                    {item.name}
                  </span>
                }
              >
                <p className="world-description">{item.description}</p>
                <div className="world-section">
                  <span>为什么与已知信息不矛盾</span>
                  <p>{item.why_compatible}</p>
                </div>
                <div className="world-section">
                  <span>还缺少什么信息</span>
                  <p>{item.missing_info}</p>
                </div>
                <div className="world-question">
                  <span>可以怎样温和地询问</span>
                  <p>{item.gentle_question}</p>
                </div>
              </Card>
            ))}
          </div>

          <div className="review-next-actions">
            <Link to={`/events/${event.id}/rehearse`}>
              <Button type="primary">继续：练习表达</Button>
            </Link>
            <Link to={`/events/${event.id}/review`}>
              <Button>返回单人整理</Button>
            </Link>
          </div>
        </>
      ) : (
        <Card className="workspace-form-card">
          <Empty
            description="还没有可能世界。生成前会先请你确认模型处理范围。"
          >
            <Button type="primary" onClick={openConsent} disabled={!canGenerate}>
              生成可能世界
            </Button>
          </Empty>
        </Card>
      )}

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

      <LlmConsentModal
        open={consentOpen}
        title="生成可能世界前的确认"
        preview={`事件经过：\n${narrative?.content ?? ''}\n\n当前保留的四类整理：\n${analysisPreview}`}
        provider={provider}
        warning={
          hypotheses?.run
            ? '重新生成会替换当前所有可能世界。'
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
