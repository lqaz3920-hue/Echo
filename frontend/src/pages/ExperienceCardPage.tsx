import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Checkbox,
  Empty,
  Input,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import {
  ArrowLeftOutlined,
  DeleteOutlined,
  PlusOutlined,
  SaveOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  createExperienceCardDraft,
  deleteExperienceCard,
  deleteZhihuReference,
  getDiff,
  getTogether,
  listEventExperienceCards,
  listZhihuReferences,
  saveExperienceCard,
  updateExperienceCard,
} from '../api/client';
import type {
  ExperienceCard,
  ExperienceCardPatch,
  ReflectionDecision,
} from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoCard, demoSecondCard } from '../demo/examples';
import { formatDateTime } from '../utils/date';

const FIELD_META: Array<{
  key:
    | 'noticed'
    | 'inference'
    | 'feeling_expectation'
    | 'new_info'
    | 'open_questions'
    | 'helpful_action'
    | 'takeaway'
    | 'next_action';
  title: string;
  hint: string;
}> = [
  {
    key: 'noticed',
    title: '当时注意到的事情',
    hint: '只写你当时确实看到、听到或知道的内容。',
  },
  {
    key: 'inference',
    title: '当时的推测',
    hint: '写下你当时的理解；它是推测，不是事实。',
  },
  {
    key: 'feeling_expectation',
    title: '当时的期待或感受',
    hint: '你真正希望被怎样回应？当时有什么感受？',
  },
  {
    key: 'new_info',
    title: '后来获得的新信息',
    hint: '后来知道了什么？可以是对方分享的说法，也可以是你自己的新发现。',
  },
  {
    key: 'open_questions',
    title: '仍然没有答案的问题',
    hint: '哪些问题仍然不确定？不需要现在就有答案。',
  },
  {
    key: 'helpful_action',
    title: '有帮助的表达或行动',
    hint: '哪句话、哪个行动帮助你更清楚地理解自己？',
  },
  {
    key: 'takeaway',
    title: '我确认的收获',
    hint: '只有你自己确认的内容才会成为这张卡的长期收获。',
  },
  {
    key: 'next_action',
    title: '接下来愿意尝试的一个小行动',
    hint: '可以很小：先不回复、约一个时间、问一个具体问题。',
  },
];

const SOURCE_LABEL: Record<string, string> = {
  rules: '规则建议',
  user: '我写的',
  understanding: '来自之前的整理',
  none: '',
};

const DECISION_LABEL: Record<ReflectionDecision, string> = {
  update: '我愿意更新自己的看法',
  uncertain: '仍然不确定',
  not_helpful: '这条对照没有帮助',
  discard: '不保存这条观察',
  skip: '暂不处理',
};

const FIELD_LABELS: Record<string, string> = {
  memory: '我记得的经过',
  known_info: '当时我知道的信息',
  feelings: '我的感受',
  hope: '我希望对方了解的内容',
};

type DraftFields = Pick<
  ExperienceCard,
  | 'noticed'
  | 'inference'
  | 'feeling_expectation'
  | 'new_info'
  | 'open_questions'
  | 'helpful_action'
  | 'takeaway'
  | 'next_action'
>;

const EMPTY_FIELDS: DraftFields = {
  noticed: '',
  inference: '',
  feeling_expectation: '',
  new_info: '',
  open_questions: '',
  helpful_action: '',
  takeaway: '',
  next_action: '',
};

export default function ExperienceCardPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const [searchParams] = useSearchParams();
  const fromUnderstanding = searchParams.get('from') === 'understanding';
  const queryClient = useQueryClient();
  const { modal, message } = AntApp.useApp();
  const [activeId, setActiveId] = useState<string | null>(null);
  const [fields, setFields] = useState<DraftFields>(EMPTY_FIELDS);
  const [sharedRefs, setSharedRefs] = useState<string[]>([]);
  const [reflection, setReflection] = useState<ReflectionDecision>('skip');
  const [reflectionNote, setReflectionNote] = useState('');
  const [allowLongTerm, setAllowLongTerm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const eventQuery = useQuery({
    queryKey: ['together', eventId],
    queryFn: () => getTogether(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: (failureCount, err) => {
      if (err instanceof ApiError && err.status === 404) return false;
      return failureCount < 1;
    },
  });
  const cardsQuery = useQuery({
    queryKey: ['experience-cards', eventId],
    queryFn: () => listEventExperienceCards(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const diffQuery = useQuery({
    queryKey: ['diff', eventId],
    queryFn: () => getDiff(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const zhihuQuery = useQuery({
    queryKey: ['zhihu-references', eventId],
    queryFn: () => listZhihuReferences(eventId ?? ''),
    enabled: Boolean(eventId),
  });

  const cards = cardsQuery.data?.items ?? [];
  const active = cards.find((card) => card.id === activeId) ?? null;
  const diff = diffQuery.data;
  const sharedOptions = diff
    ? diff.fields
        .map((field) => {
          const text =
            diff.role === 'owner'
              ? field.participant_text
              : field.owner_text;
          return text ? { field: field.key, label: field.label, text } : null;
        })
        .filter((item): item is NonNullable<typeof item> => Boolean(item))
    : [];

  useEffect(() => {
    if (!active) return;
    setFields({
      noticed: active.noticed,
      inference: active.inference,
      feeling_expectation: active.feeling_expectation,
      new_info: active.new_info,
      open_questions: active.open_questions,
      helpful_action: active.helpful_action,
      takeaway: active.takeaway,
      next_action: active.next_action,
    });
    setSharedRefs(active.shared_refs);
    setReflection(active.shared_reflection_decision ?? 'skip');
    setReflectionNote(active.shared_reflection_note);
    setAllowLongTerm(active.allow_long_term);
  }, [active]);

  const draftMutation = useMutation({
    mutationFn: (source: 'analysis' | 'understanding' = 'analysis') =>
      createExperienceCardDraft(eventId ?? '', source),
    onSuccess: (card) => {
      setActiveId(card.id);
      void queryClient.invalidateQueries({
        queryKey: ['experience-cards', eventId],
      });
      message.success(
        '已生成规则草稿。你可以逐项修改后再主动保存。',
      );
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '生成草稿失败。');
    },
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!active) throw new Error('没有选中的经验卡');
      const patch: ExperienceCardPatch = {
        ...fields,
        shared_refs: sharedRefs,
        shared_reflection_decision: reflection,
        shared_reflection_note: reflectionNote,
      };
      await updateExperienceCard(active.id, patch);
      return saveExperienceCard(active.id, allowLongTerm);
    },
    onSuccess: () => {
      setError(null);
      void queryClient.invalidateQueries({
        queryKey: ['experience-cards', eventId],
      });
      void queryClient.invalidateQueries({ queryKey: ['observations'] });
      message.success(
        allowLongTerm
          ? '经验卡已保存；已允许用于长期观察。'
          : '经验卡已保存；未允许用于长期观察。',
      );
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '保存经验卡失败。');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (cardId: string) => deleteExperienceCard(cardId),
    onSuccess: () => {
      setActiveId(null);
      void queryClient.invalidateQueries({
        queryKey: ['experience-cards', eventId],
      });
      void queryClient.invalidateQueries({ queryKey: ['observations'] });
      message.success('经验卡已删除。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '删除失败。');
    },
  });

  const deleteRefMutation = useMutation({
    mutationFn: (refId: string) => deleteZhihuReference(refId),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['zhihu-references', eventId],
      });
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '移除知乎引用失败。');
    },
  });

  if (!eventId) {
    return (
      <WorkspaceShell>
        <Result status="404" title="事件不存在" />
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
            <Link to="/events">
              <Button>返回我的事件</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  const scene = eventQuery.data;
  const useSecondCase = scene.demo_case === 'follow_up' || scene.demo_case === 'insufficient';
  const demoFields = useSecondCase ? demoSecondCard : demoCard;

  function confirmDelete(card: ExperienceCard) {
    modal.confirm({
      title: '删除这张经验卡？',
      content:
        '删除后，这张卡的内容和它作为来源的长期观察会重新计算或失效。此操作不会删除对方的数据。',
      okText: '删除',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => deleteMutation.mutateAsync(card.id),
    });
  }

  return (
    <WorkspaceShell demoEventId={scene.demo_case ? eventId : undefined}>
      <div className="workspace-back-row">
        <Link
          to={
            scene.role === 'participant'
              ? `/events/${eventId}/together`
              : `/events/${eventId}`
          }
        >
          <Button type="text" icon={<ArrowLeftOutlined />}>
            {scene.role === 'participant' ? '返回双人空间' : '返回事件'}
          </Button>
        </Link>
        <div className="workspace-heading-actions">
          <Tag className="stage-tag">第 5 步 · 留给自己的收获</Tag>
          <Link to={scene.demo_case ? '/insights?demo=1' : '/insights'}>
            <Button>我的长期观察</Button>
          </Link>
        </div>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">只保存你主动确认的内容</span>
        <h1>{scene.event_title}</h1>
        <p>
          经验卡不是关系结论，也不要求关系修复。它只帮助你整理这段经历里
          注意到了什么、怎样理解、后来学到了什么，以及下一步愿意尝试什么。
        </p>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="规则草稿，不是 AI 分析"
        description="草稿由事件、你当前保留的四类整理或可能解释、你在双人对照中的判断和模板生成。只有你主动保存并勾选长期观察后，才会进入长期记录。"
      />

      {error && (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="操作失败"
          description={error}
          closable
          onClose={() => setError(null)}
        />
      )}

      {fromUnderstanding && cards.length === 0 && (
        <Card className="workspace-form-card">
          <div className="form-card-heading">
            <div>
              <Tag color="gold">来自“看见两个版本”</Tag>
              <h2>把这次理解变化带入经验卡</h2>
              <p>
                只会带入你自己确认过的判断和仍然有效的分享引用；
                生成后仍可修改、删除，再主动保存。
              </p>
            </div>
            <Button
              type="primary"
              icon={<PlusOutlined />}
              loading={draftMutation.isPending}
              onClick={() => draftMutation.mutate('understanding')}
            >
              根据这次对照生成草稿
            </Button>
          </div>
        </Card>
      )}

      <Card className="workspace-form-card">
        <div className="form-card-heading together-card-heading">
          <div>
            <h2>这个事件的经验卡</h2>
            <p>可以生成多张草稿；每张都需要你单独保存。</p>
          </div>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            loading={draftMutation.isPending}
            onClick={() => draftMutation.mutate('analysis')}
          >
            生成规则草稿
          </Button>
        </div>

        {cards.length === 0 ? (
          <Empty description="还没有经验卡。可以先生成一份规则草稿，或直接开始填写。" />
        ) : (
          <div className="experience-card-list">
            {cards.map((card) => (
              <button
                key={card.id}
                type="button"
                className={`experience-card-list-item ${
                  activeId === card.id ? 'active' : ''
                }`}
                onClick={() => setActiveId(card.id)}
              >
                <span>
                  <strong>{card.title}</strong>
                  <small>
                    {card.status === 'saved' ? '已保存' : '草稿'} ·{' '}
                    {formatDateTime(card.updated_at)}
                  </small>
                </span>
                <Tag color={card.status === 'saved' ? 'green' : 'gold'}>
                  {card.allow_long_term ? '已允许长期观察' : '仅此卡'}
                </Tag>
              </button>
            ))}
          </div>
        )}
      </Card>

      {active && (
        <Card className="workspace-form-card">
          <div className="form-card-heading together-card-heading">
            <div>
              <Tag color="gold">{active.label}</Tag>
              <h2>编辑经验卡</h2>
            </div>
            <span className="muted-text">
              {active.status === 'saved' ? '已保存' : '草稿'} ·{' '}
              {formatDateTime(active.updated_at)}
            </span>
          </div>

          {scene.demo_case && (
            <div className="demo-form-actions">
              <Button
                disabled={saveMutation.isPending}
                onClick={() => {
                  setFields((current) => {
                    const filled = { ...current };
                    for (const { key } of FIELD_META) {
                      if (!filled[key].trim()) filled[key] = demoFields[key];
                    }
                    return filled;
                  });
                }}
              >
                一键填入经验卡空白项
              </Button>
            </div>
          )}
          <div className="experience-fields">
            {FIELD_META.map((field) => {
              const source = active.field_sources[field.key];
              return (
                <div key={field.key}>
                  <label className="together-field">
                    <span>
                      {field.title}
                      {source && SOURCE_LABEL[source] ? (
                        <Tag className="source-tag">{SOURCE_LABEL[source]}</Tag>
                      ) : null}
                    </span>
                    <Input.TextArea
                      value={fields[field.key]}
                      onChange={(inputEvent) =>
                        setFields((current) => ({
                          ...current,
                          [field.key]: inputEvent.target.value,
                        }))
                      }
                      placeholder={field.hint}
                      rows={3}
                      maxLength={4000}
                      showCount
                    />
                  </label>
                  {scene.demo_case && (
                    <DemoSuggestion
                      value={demoFields[field.key]}
                      onApply={(value) => setFields((current) => ({ ...current, [field.key]: value }))}
                      disabled={saveMutation.isPending}
                    />
                  )}
                </div>
              );
            })}
          </div>

          <div className="shared-ref-box">
            <div className="form-card-heading">
              <h3>引用对方当前分享的内容</h3>
              <p>
                只有双方仍授权且内容未变化的字段才会被展示。引用不复制对方原文，
                撤回或修改后会自动失效。
              </p>
            </div>
            {sharedOptions.length === 0 ? (
              <p className="muted-text">
                当前没有可引用的对方分享。你可以继续只写自己的部分。
              </p>
            ) : (
              <div className="together-share-options">
                {sharedOptions.map((option) => (
                  <Checkbox
                    key={option.field}
                    checked={sharedRefs.includes(option.field)}
                    onChange={(inputEvent) =>
                      setSharedRefs((current) =>
                        inputEvent.target.checked
                          ? [...current, option.field]
                          : current.filter((item) => item !== option.field),
                      )
                    }
                  >
                    {option.label}
                  </Checkbox>
                ))}
              </div>
            )}
            {active.shared_context.length > 0 && (
              <div className="share-preview-box">
                <strong>当前仍可展示的对方分享</strong>
                {active.shared_context.map((item) => (
                  <div key={item.field} className="share-preview-field">
                    <span>{item.label}</span>
                    <p>{item.text}</p>
                  </div>
                ))}
              </div>
            )}
            {active.invalid_shared_refs.length > 0 && (
              <Alert
                type="warning"
                showIcon
                message="部分引用已失效"
                description={`${active.invalid_shared_refs.join(
                  '、',
                )} 已被撤回或修改，当前不再显示对方原文。`}
              />
            )}
          </div>

          <div className="shared-reflection-box">
            <div className="form-card-heading">
              <h3>对方分享后的理解更新</h3>
              <p>
                这不是“猜对/猜错”的判定。你可以选择更新、保留不确定，或认为这条对照没有帮助。
              </p>
            </div>
            <div className="reflection-options">
              {(Object.keys(DECISION_LABEL) as ReflectionDecision[]).map(
                (decision) => (
                  <Button
                    key={decision}
                    type={reflection === decision ? 'primary' : 'default'}
                    size="small"
                    onClick={() => setReflection(decision)}
                  >
                    {DECISION_LABEL[decision]}
                  </Button>
                ),
              )}
            </div>
            <Input.TextArea
              value={reflectionNote}
              onChange={(inputEvent) => setReflectionNote(inputEvent.target.value)}
              placeholder="可选：写下你愿意更新或仍然不确定的地方。"
              rows={2}
              maxLength={4000}
            />
            {scene.demo_case && (
              <DemoSuggestion
                value={demoFields.takeaway}
                onApply={setReflectionNote}
                disabled={saveMutation.isPending}
              />
            )}
          </div>

          <Checkbox
            checked={allowLongTerm}
            onChange={(inputEvent) => setAllowLongTerm(inputEvent.target.checked)}
          >
            我允许这张经验卡用于长期观察；观察仍需我逐条确认，不是人格画像。
          </Checkbox>
          {scene.demo_case && <p className="muted-text">体验长期观察时，请在两张示例经验卡上分别勾选并保存。</p>}

          <div className="review-narrative-actions">
            <Button
              type="primary"
              icon={<SaveOutlined />}
              onClick={() => saveMutation.mutate()}
              loading={saveMutation.isPending}
            >
              保存经验卡
            </Button>
            {scene.demo_case && active.status === 'saved' && (
              <Link to="/insights?demo=1"><Button>继续：长期观察</Button></Link>
            )}
            <Button
              danger
              icon={<DeleteOutlined />}
              onClick={() => confirmDelete(active)}
              loading={deleteMutation.isPending}
            >
              删除经验卡
            </Button>
          </div>
        </Card>
      )}

      <Card className="workspace-form-card">
        <div className="form-card-heading">
          <h2>已收藏的知乎经验视角</h2>
          <p>
            这些是你在知乎参考页主动保存的公开回答，只作为其他人的经历视角，
            不证明当前关系中的事实或对方心理。
          </p>
        </div>
        {zhihuQuery.data?.items.length ? (
          <div className="zhihu-reference-list">
            {zhihuQuery.data.items.map((ref) => (
              <div key={ref.id} className="zhihu-reference-item">
                <div>
                  <a href={ref.url} target="_blank" rel="noopener noreferrer">
                    {ref.title}
                  </a>
                  <p>
                    {ref.author || '作者信息未提供'} · {ref.content_type || '类型未提供'}
                  </p>
                </div>
                <Button
                  size="small"
                  danger
                  onClick={() => deleteRefMutation.mutate(ref.id)}
                  loading={
                    deleteRefMutation.isPending &&
                    deleteRefMutation.variables === ref.id
                  }
                >
                  移除
                </Button>
              </div>
            ))}
          </div>
        ) : (
          <Empty description="还没有收藏知乎经验视角。可以在知乎参考页保存一条真实结果。" />
        )}
      </Card>

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="经验卡默认只属于你"
        description="双人空间中的对方私人叙述不会自动进入经验卡。引用对方分享时只显示当前仍获授权的内容；撤回后不再展示。"
      />
    </WorkspaceShell>
  );
}
