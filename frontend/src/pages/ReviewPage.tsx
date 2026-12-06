import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Checkbox,
  Empty,
  Input,
  Modal,
  Popconfirm,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import {
  ArrowLeftOutlined,
  DeleteOutlined,
  EditOutlined,
  ReloadOutlined,
  SaveOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  deleteAnalysisItem,
  fetchMeta,
  generateAnalysis,
  getAnalysis,
  getEvent,
  getNarrative,
  revokeLlmConsent,
  saveNarrative,
  updateAnalysisItem,
} from '../api/client';
import type {
  AnalysisCategory,
  AnalysisItem,
  AnalysisResponse,
} from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoAnalysis, demoNarrative } from '../demo/examples';
import { formatDateTime } from '../utils/date';

const CATEGORY_CONFIG: Record<
  AnalysisCategory,
  { label: string; hint: string; tone: string }
> = {
  fact: {
    label: '事实',
    hint: '你明确描述过的可观察内容。',
    tone: 'fact',
  },
  inference: {
    label: '推测',
    hint: '你对动机或含义的解释，不是已证实的事实。',
    tone: 'inference',
  },
  expectation: {
    label: '期待',
    hint: '你希望得到的回应、沟通方式或关系状态。',
    tone: 'expectation',
  },
  unknown: {
    label: '未知',
    hint: '目前缺少、无法确认的信息。',
    tone: 'unknown',
  },
};

const CATEGORY_ORDER: AnalysisCategory[] = [
  'fact',
  'inference',
  'expectation',
  'unknown',
];

type ItemCardProps = {
  item: AnalysisItem;
  onSave: (itemId: string, text: string) => void;
  onDelete: (itemId: string) => void;
  disabled?: boolean;
  demo?: boolean;
};

function AnalysisItemCard({
  item,
  onSave,
  onDelete,
  disabled = false,
  demo = false,
}: ItemCardProps) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(item.text);

  useEffect(() => {
    setText(item.text);
  }, [item.text]);

  if (editing) {
    return (
      <div className="analysis-item analysis-item-editing">
        <Input.TextArea
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={1000}
          showCount
          rows={4}
        />
        {demo && <DemoSuggestion value={demoAnalysis[item.category]} onApply={setText} disabled={disabled} />}
        <div className="analysis-item-actions">
          <Button
            type="primary"
            size="small"
            disabled={disabled}
            onClick={() => {
              if (!text.trim()) return;
              onSave(item.id, text);
              setEditing(false);
            }}
          >
            保存
          </Button>
          <Button
            size="small"
            onClick={() => {
              setText(item.text);
              setEditing(false);
            }}
          >
            取消
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="analysis-item">
      <p className="preserve-lines">{item.text}</p>
      {item.source_excerpt && (
        <div className="analysis-source">
          <span>原文依据</span>
          <blockquote>{item.source_excerpt}</blockquote>
        </div>
      )}
      <div className="analysis-item-footer">
        <div>
          {item.user_edited && <Tag className="edited-tag">已编辑</Tag>}
        </div>
        <div className="analysis-item-actions">
          <Button
            type="text"
            size="small"
            icon={<EditOutlined />}
            onClick={() => setEditing(true)}
            disabled={disabled}
          >
            编辑
          </Button>
          <Popconfirm
            title="删除这条分类？"
            description="删除后不会自动恢复。"
            okText="删除"
            cancelText="取消"
            okButtonProps={{ danger: true }}
            onConfirm={() => onDelete(item.id)}
            disabled={disabled}
          >
            <Button
              type="text"
              size="small"
              danger
              icon={<DeleteOutlined />}
              disabled={disabled}
            >
              删除
            </Button>
          </Popconfirm>
        </div>
      </div>
    </div>
  );
}

export default function ReviewPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();

  const [narrativeText, setNarrativeText] = useState('');
  const [narrativeDirty, setNarrativeDirty] = useState(false);
  const [consentOpen, setConsentOpen] = useState(false);
  const [consentChecked, setConsentChecked] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);

  const eventQuery = useQuery({
    queryKey: ['event', eventId],
    queryFn: () => getEvent(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: (failureCount, error) => {
      if (error instanceof ApiError && error.status === 404) return false;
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

  const metaQuery = useQuery({
    queryKey: ['meta'],
    queryFn: fetchMeta,
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!narrativeDirty && narrativeQuery.data) {
      setNarrativeText(narrativeQuery.data.content);
    }
  }, [narrativeQuery.data, narrativeDirty]);

  const saveMutation = useMutation({
    mutationFn: () => saveNarrative(eventId ?? '', narrativeText.trim()),
    onSuccess: (data) => {
      setNarrativeDirty(false);
      queryClient.setQueryData(['narrative', eventId], data);
      void queryClient.invalidateQueries({ queryKey: ['analysis', eventId] });
      message.success('事件经过已保存。');
    },
    onError: (error) => {
      message.error(
        error instanceof Error ? error.message : '保存失败，请重试。',
      );
    },
  });

  const analysisMutation = useMutation({
    mutationFn: (consent: boolean) =>
      generateAnalysis(eventId ?? '', consent),
    onSuccess: (data) => {
      queryClient.setQueryData(['analysis', eventId], data);
      setConsentOpen(false);
      setConsentChecked(false);
      setAnalysisError(null);
      message.success(
        data.run?.mode === 'mock'
          ? '已生成 Mock 演示结果。'
          : '已生成整理结果，请自行核对。',
      );
    },
    onError: (error) => {
      setAnalysisError(
        error instanceof Error ? error.message : '生成失败，请稍后重试。',
      );
    },
  });

  const updateItemMutation = useMutation({
    mutationFn: ({ itemId, text }: { itemId: string; text: string }) =>
      updateAnalysisItem(itemId, text),
    onSuccess: (updated) => {
      queryClient.setQueryData<AnalysisResponse>(
        ['analysis', eventId],
        (current) =>
          current
            ? {
                ...current,
                items: current.items.map((item) =>
                  item.id === updated.id ? updated : item,
                ),
              }
            : current,
      );
      message.success('分类内容已更新。');
    },
    onError: (error) => {
      message.error(
        error instanceof Error ? error.message : '更新失败，请重试。',
      );
    },
  });

  const deleteItemMutation = useMutation({
    mutationFn: (itemId: string) => deleteAnalysisItem(itemId),
    onSuccess: (_data, itemId) => {
      queryClient.setQueryData<AnalysisResponse>(
        ['analysis', eventId],
        (current) =>
          current
            ? {
                ...current,
                items: current.items.filter((item) => item.id !== itemId),
              }
            : current,
      );
      message.success('分类内容已删除。');
    },
    onError: (error) => {
      message.error(
        error instanceof Error ? error.message : '删除失败，请重试。',
      );
    },
  });

  const revokeConsentMutation = useMutation({
    mutationFn: () => revokeLlmConsent(eventId ?? ''),
    onSuccess: () => {
      queryClient.setQueryData<AnalysisResponse>(
        ['analysis', eventId],
        (current) =>
          current ? { ...current, llm_consent: false } : current,
      );
      message.success('已撤回模型处理同意。已有结果仍可查看和编辑。');
    },
    onError: (error) => {
      message.error(
        error instanceof Error ? error.message : '撤回失败，请重试。',
      );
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
    const isNotFound =
      eventQuery.error instanceof ApiError && eventQuery.error.status === 404;
    return (
      <WorkspaceShell>
        <Result
          status={isNotFound ? '404' : 'warning'}
          title={isNotFound ? '事件不存在或已删除' : '暂时无法读取这个事件'}
          subTitle={
            isNotFound
              ? '它可能已经被删除，或者属于另一个匿名会话。'
              : eventQuery.error instanceof Error
                ? eventQuery.error.message
                : '请稍后重试。'
          }
          extra={
            <div className="result-actions">
              {!isNotFound && (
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
  const analysis = analysisQuery.data;
  const modelInfo = metaQuery.data?.llm;
  const isMock = modelInfo?.mode !== 'real';
  const modelReady = Boolean(
    modelInfo && (isMock || modelInfo.configured),
  );
  const narrativeExists = narrativeQuery.data?.exists ?? false;
  const canGenerate = Boolean(
    narrativeExists &&
      !narrativeDirty &&
      narrativeText.trim() &&
      modelReady,
  );

  function openConsentModal() {
    if (!canGenerate) return;
    setAnalysisError(null);
    setConsentChecked(false);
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
        <Tag className="stage-tag">第 1 步 · 先看看自己</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">单人整理</span>
        <h1>{event.title}</h1>
        <p>
          先写下你记得的经过，再把它分成事实、推测、期待和未知。分类结果只是思考的起点，
          不是事实判定，也不代表对方的真实想法。
        </p>
      </div>

      {modelInfo?.mode === 'mock' ? (
        <Alert
          className="workspace-alert"
          type="info"
          showIcon
          message="当前为 Mock 演示模式"
          description="这一步不会把内容发送给第三方模型；生成结果会明确标注为“Mock 生成，非真实模型”。真实模型需要你本地配置 API Key 后才会启用。"
        />
      ) : modelInfo ? (
        <Alert
          className="workspace-alert"
          type={modelInfo.configured ? 'warning' : 'error'}
          showIcon
          message={
            modelInfo.configured
              ? '当前为真实模型模式'
              : '真实模型尚未配置'
          }
          description={
            modelInfo.configured
              ? `生成时只会把“事件经过”发送给 ${modelInfo.provider} / ${modelInfo.model}，不会发送事件名称、目的、感受、关系类型或身份信息。`
              : '已设置 LLM_MODE=real，但服务端缺少 API Key；生成会失败。请在本地 .env 配置 LLM_API_KEY，或切回 mock。'
          }
        />
      ) : (
        <Alert
          className="workspace-alert"
          type="warning"
          showIcon
          message="暂时无法读取模型配置"
          description="生成按钮会暂时禁用；请确认后端 /api/v1/meta 可用后刷新。"
        />
      )}

      <Card className="workspace-form-card review-narrative-card">
        <div className="form-card-heading">
          <h2>事件经过</h2>
          <p>
            只写你记得的部分，不需要写得完整。模型只会读取这一段文本。
          </p>
        </div>

        {narrativeQuery.isPending ? (
          <Skeleton active paragraph={{ rows: 5 }} />
        ) : narrativeQuery.isError ? (
          <Alert
            type="error"
            showIcon
            message="暂时无法读取事件经过"
            description={
              narrativeQuery.error instanceof Error
                ? narrativeQuery.error.message
                : '请稍后重试。'
            }
            action={
              <Button
                size="small"
                onClick={() => void narrativeQuery.refetch()}
              >
                重试
              </Button>
            }
          />
        ) : (
          <>
            <Input.TextArea
              value={narrativeText}
              onChange={(event) => {
                setNarrativeText(event.target.value);
                setNarrativeDirty(true);
              }}
              placeholder="例如：周五晚上，对方发消息说临时有事，取消了周六下午的见面。我当时……"
              rows={8}
              maxLength={5000}
              showCount
            />
            {event.demo_case && (
              <DemoSuggestion
                value={demoNarrative}
                onApply={(value) => {
                  setNarrativeText(value);
                  setNarrativeDirty(true);
                }}
                disabled={saveMutation.isPending}
              />
            )}
            <div className="review-narrative-actions">
              <Button
                type="primary"
                icon={<SaveOutlined />}
                loading={saveMutation.isPending}
                disabled={
                  !narrativeText.trim() ||
                  (!narrativeDirty && narrativeExists)
                }
                onClick={() => saveMutation.mutate()}
              >
                保存事件经过
              </Button>
              {narrativeDirty && narrativeExists && (
                <span className="review-hint">
                  有未保存的修改；保存后当前分类可能过期。
                </span>
              )}
              {!narrativeExists && (
                <span className="review-hint">
                  先保存经过，才能生成整理结果。
                </span>
              )}
            </div>
          </>
        )}
      </Card>

      <Card className="workspace-form-card review-analysis-card">
        <div className="review-analysis-head">
          <div>
            <h2>四类整理</h2>
            <p>事实、推测、期待、未知。你可以编辑或删除每一条。</p>
          </div>
          <div className="review-analysis-actions">
            <Button
              type="primary"
              icon={<ReloadOutlined />}
              onClick={openConsentModal}
              disabled={!canGenerate || analysisMutation.isPending}
            >
              {analysis?.run ? '重新生成' : '开始整理'}
            </Button>
          </div>
        </div>

        {analysisError && (
          <Alert
            className="workspace-alert"
            type="error"
            showIcon
            message="生成失败"
            description={analysisError}
            closable
            onClose={() => setAnalysisError(null)}
          />
        )}

        {analysisQuery.isPending ? (
          <Skeleton active paragraph={{ rows: 6 }} />
        ) : analysisQuery.isError ? (
          <Alert
            type="error"
            showIcon
            message="暂时无法读取整理结果"
            description={
              analysisQuery.error instanceof Error
                ? analysisQuery.error.message
                : '请稍后重试。'
            }
            action={
              <Button
                size="small"
                onClick={() => void analysisQuery.refetch()}
              >
                重试
              </Button>
            }
          />
        ) : !analysis?.run ? (
          <Empty
            className="review-empty"
            description={
              canGenerate
                ? '还没有整理结果。点击“开始整理”，会先请你确认模型处理范围。'
                : narrativeExists
                  ? '请先保存事件经过。'
                  : '先写下并保存事件经过，才能开始整理。'
            }
          >
            <Button
              type="primary"
              onClick={openConsentModal}
              disabled={!canGenerate}
            >
              开始整理
            </Button>
          </Empty>
        ) : (
          <>
            <div className="analysis-meta-row">
              <Tag color={analysis.run.mode === 'mock' ? 'gold' : 'green'}>
                {analysis.run.label}
              </Tag>
              <span>
                {analysis.run.provider} / {analysis.run.model} ·{' '}
                {formatDateTime(analysis.run.created_at)}
              </span>
              {analysis.llm_consent ? (
                <Popconfirm
                  title="撤回模型处理同意？"
                  description="撤回后，已有结果仍可查看和编辑；再次生成需要重新同意。"
                  okText="撤回"
                  cancelText="取消"
                  okButtonProps={{ danger: true }}
                  onConfirm={() => revokeConsentMutation.mutate()}
                >
                  <Button type="link" size="small">
                    撤回模型处理同意
                  </Button>
                </Popconfirm>
              ) : (
                <span className="review-hint">模型处理同意已撤回</span>
              )}
            </div>

            {analysis.stale && (
              <Alert
                className="workspace-alert"
                type="warning"
                showIcon
                message="事件经过已修改，当前分类可能过期"
                description="建议重新生成；重新生成会替换当前所有分类，包括你的编辑。"
              />
            )}

            {analysis.items.length > 0 &&
              analysis.items.every((item) => item.category === 'unknown') && (
                <Alert
                  className="workspace-alert"
                  type="warning"
                  showIcon
                  message="模型没有提取到事实或推测"
                  description="可能是叙述信息不足，也可能是模型服务异常。请补充叙述后重试，或检查模型配置/额度。"
                />
              )}

            <Alert
              className="workspace-alert"
              type="info"
              showIcon
              message="这些分类只是参考"
              description="它们不是事实判定，也不代表对方的真实想法。请根据你自己的判断编辑或删除。"
            />

            {analysis.items.length === 0 ? (
              <Empty
                className="review-empty"
                description="模型没有返回分类内容。可以补充叙述后重试，或先保留当前记录。"
              />
            ) : (
              <div className="analysis-grid">
                {CATEGORY_ORDER.map((category) => {
                  const config = CATEGORY_CONFIG[category];
                  const items = analysis.items
                    .filter((item) => item.category === category)
                    .sort((a, b) => a.order_index - b.order_index);
                  return (
                    <section
                      key={category}
                      className={`analysis-category analysis-${config.tone}`}
                    >
                      <div className="analysis-category-head">
                        <h3>{config.label}</h3>
                        <Tag>{items.length}</Tag>
                      </div>
                      <p className="analysis-category-hint">{config.hint}</p>
                      {items.length === 0 ? (
                        <p className="analysis-empty">暂无</p>
                      ) : (
                        items.map((item) => (
                          <AnalysisItemCard
                            key={item.id}
                            item={item}
                            demo={Boolean(event.demo_case)}
                            disabled={
                              updateItemMutation.isPending ||
                              deleteItemMutation.isPending
                            }
                            onSave={(itemId, text) =>
                              updateItemMutation.mutate({ itemId, text })
                            }
                            onDelete={(itemId) =>
                              deleteItemMutation.mutate(itemId)
                            }
                          />
                        ))
                      )}
                    </section>
                  );
                })}
              </div>
            )}
          </>
        )}

        {analysis?.run && (
          <div className="review-next-actions">
            <Link to={`/events/${event.id}/worlds`}>
              <Button type="primary">继续：可能世界</Button>
            </Link>
            <Link to={`/events/${event.id}/rehearse`}>
              <Button>练习表达</Button>
            </Link>
          </div>
        )}
      </Card>

      <Modal
        open={consentOpen}
        title="生成整理前的确认"
        onCancel={() => {
          setConsentOpen(false);
          setConsentChecked(false);
        }}
        footer={[
          <Button
            key="cancel"
            onClick={() => {
              setConsentOpen(false);
              setConsentChecked(false);
            }}
          >
            取消
          </Button>,
          <Button
            key="confirm"
            type="primary"
            loading={analysisMutation.isPending}
            disabled={!consentChecked || !modelReady}
            onClick={() => analysisMutation.mutate(true)}
          >
            同意并生成
          </Button>,
        ]}
        centered
        width={640}
      >
        <div className="modal-body consent-modal">
          {modelInfo?.mode === 'mock' ? (
            <Alert
              type="info"
              showIcon
              message="Mock 演示模式"
              description="本次不会把文本发送给第三方模型。结果会明确标注为“Mock 生成，非真实模型”，仅用于演示流程。"
            />
          ) : modelInfo ? (
            <Alert
              type={modelInfo.configured ? 'warning' : 'error'}
              showIcon
              message={
                modelInfo.configured
                  ? '将发送给第三方模型服务'
                  : '模型尚未配置'
              }
              description={
                modelInfo.configured
                  ? `将把下方“事件经过”发送给 ${modelInfo.provider} / ${modelInfo.model}，仅用于生成四类整理结果。不会发送事件名称、目的、感受、关系类型或身份信息。`
                  : '服务端缺少模型 API Key，无法生成。请先配置或切回 Mock。'
              }
            />
          ) : (
            <Alert
              type="warning"
              showIcon
              message="模型配置暂不可用"
              description="请刷新页面后重试。"
            />
          )}

          <h4>将要处理的内容</h4>
          <div className="consent-preview">{narrativeText}</div>

          {analysisError && (
            <Alert
              type="error"
              showIcon
              message="生成失败"
              description={analysisError}
            />
          )}

          {analysis?.run && (
            <Alert
              type="warning"
              showIcon
              message="重新生成会替换当前结果"
              description="当前所有分类以及你对分类的编辑都会被替换。"
            />
          )}

          <Checkbox
            checked={consentChecked}
            onChange={(event) => setConsentChecked(event.target.checked)}
            disabled={!modelReady}
          >
            我理解并同意上述处理范围
            {modelInfo?.mode === 'mock'
              ? '；本次为 Mock，不发送第三方。'
              : '；文本会发送给所配置的模型服务。'}
          </Checkbox>
        </div>
      </Modal>
    </WorkspaceShell>
  );
}
