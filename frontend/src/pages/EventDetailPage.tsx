import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Result,
  Skeleton,
  Tag,
} from 'antd';
import {
  ArrowLeftOutlined,
  DeleteOutlined,
  EditOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  deleteEvent,
  getAnalysis,
  getDiff,
  getEvent,
  getHypotheses,
  getNarrative,
  getTogether,
  listEventExperienceCards,
  updateEvent,
} from '../api/client';
import type { EventPayload } from '../api/types';
import EventForm from '../components/EventForm';
import WorkspaceShell from '../components/WorkspaceShell';
import RememberedPromptCard from '../components/RememberedPromptCard';
import FollowUpCard from '../components/FollowUpCard';
import { JourneySteps } from '../components/JourneySteps';
import type { JourneyStatus } from '../components/JourneySteps';
import { formatDateTime } from '../utils/date';

export default function EventDetailPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { modal, message } = AntApp.useApp();
  const [editing, setEditing] = useState(false);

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
    retry: false,
  });
  const analysisQuery = useQuery({
    queryKey: ['analysis', eventId],
    queryFn: () => getAnalysis(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const hypothesesQuery = useQuery({
    queryKey: ['hypotheses', eventId],
    queryFn: () => getHypotheses(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const togetherQuery = useQuery({
    queryKey: ['together', eventId],
    queryFn: () => getTogether(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const diffQuery = useQuery({
    queryKey: ['diff', eventId],
    queryFn: () => getDiff(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });
  const cardsQuery = useQuery({
    queryKey: ['experience-cards', eventId],
    queryFn: () => listEventExperienceCards(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });

  const updateMutation = useMutation({
    mutationFn: (payload: EventPayload) => updateEvent(eventId ?? '', payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['event', eventId], updated);
      void queryClient.invalidateQueries({ queryKey: ['events'] });
      setEditing(false);
      message.success('修改已保存。');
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
  const hasNarrative = Boolean(narrativeQuery.data?.exists);
  const hasAnalysis = Boolean(
    analysisQuery.data?.run && analysisQuery.data.items.length > 0,
  );
  const hasHypotheses = Boolean(
    hypothesesQuery.data?.items.length,
  );
  const participantActive = Boolean(togetherQuery.data?.participant_active);
  const diffReady = diffQuery.data?.status === 'ready';
  const diffPartial = diffQuery.data?.status === 'partial';
  const savedCards =
    cardsQuery.data?.items.filter((card) => card.status === 'saved').length ??
    0;
  const hasCards = Boolean(cardsQuery.data?.items.length);

  const statuses: Partial<Record<'self' | 'angles' | 'invite' | 'compare' | 'harvest', JourneyStatus>> = {
    self: hasAnalysis ? 'done' : hasNarrative ? 'active' : 'todo',
    angles: hasHypotheses ? 'done' : 'todo',
    invite: participantActive ? 'done' : 'todo',
    compare: diffReady ? 'done' : diffPartial ? 'active' : 'todo',
    harvest: savedCards > 0 ? 'done' : hasCards ? 'active' : 'todo',
  };

  const nextStep = !hasNarrative
    ? {
        title: '先写下这件事',
        text: '用自己的话写事件经过，不需要完整，也不需要替对方解释动机。',
        to: `/events/${event.id}/review`,
        action: '开始单人整理',
      }
    : !hasAnalysis
      ? {
          title: '把内容分成四类',
          text: '整理事实、推测、期待和未知；结果可以逐条编辑或删除。',
          to: `/events/${event.id}/review`,
          action: '继续整理',
        }
      : !hasHypotheses
        ? {
            title: '换几个角度看看',
            text: '生成最多三个不矛盾的可能解释，再决定哪些值得保留。',
            to: `/events/${event.id}/worlds`,
            action: '查看可能世界',
          }
        : !participantActive
          ? {
              title: '接下来，你可以继续一个人，也可以邀请对方',
              text: '邀请是可选的。对方拒绝或不参与，都不影响你完成经验卡。',
              to: `/events/${event.id}/invite`,
              action: '了解邀请（可选）',
            }
          : !diffReady
            ? {
                title: '双方各自选择愿意分享的内容',
                text: '双方都保存自己的版本并确认分享后，这里才会出现对照。',
                to: `/events/${event.id}/together`,
                action: '进入双人空间',
              }
            : {
                title: '看看这次经历留下了什么',
                text: '把你自己确认的收获写成经验卡；是否长期观察由你决定。',
                to: `/events/${event.id}/card`,
                action: '记录我的收获',
              };

  function handleDelete() {
    modal.confirm({
      title: '删除这个事件？',
      content:
        '删除后，正常接口将无法再读取它，也无法恢复。这个操作只影响你自己的事件。',
      okText: '删除',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          await deleteEvent(event.id);
          queryClient.removeQueries({ queryKey: ['event', event.id] });
          void queryClient.invalidateQueries({ queryKey: ['events'] });
          message.success('事件已删除。');
          navigate('/events');
        } catch (error) {
          message.error(
            error instanceof Error ? error.message : '删除失败，请重试。',
          );
          throw error;
        }
      },
    });
  }

  return (
    <WorkspaceShell demoEventId={event.demo_case ? event.id : undefined}>
      <div className="workspace-back-row">
        <Link to="/events">
          <Button type="text" icon={<ArrowLeftOutlined />}>
            我的事件
          </Button>
        </Link>
        <div className="workspace-heading-actions">
          <Link to={`/events/${event.id}/review`}>
            <Button type="primary">单人整理</Button>
          </Link>
          <Button
            icon={<EditOutlined />}
            onClick={() => {
              updateMutation.reset();
              setEditing(true);
            }}
          >
            编辑
          </Button>
          <Button danger icon={<DeleteOutlined />} onClick={handleDelete}>
            删除
          </Button>
        </div>
      </div>

      <div className="event-detail-header">
        <div className="event-detail-tags">
          <Tag className="stage-tag">事件胶囊</Tag>
          {event.relationship_type && <Tag>{event.relationship_type}</Tag>}
          <Tag>默认私密</Tag>
        </div>
        <h1>{event.title}</h1>
        <p>
          创建于 {formatDateTime(event.created_at)} · 最近更新{' '}
          {formatDateTime(event.updated_at)}
        </p>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="匿名会话 · 仅当前浏览器"
        description="清除浏览器数据或更换设备后，暂时可能无法找回这条记录。当前版本仅用于本地开发和虚构数据测试。"
      />

      {editing ? (
        <>
          {updateMutation.isError && (
            <Alert
              className="workspace-alert"
              type="error"
              showIcon
              message="保存失败"
              description={
                updateMutation.error instanceof Error
                  ? updateMutation.error.message
                  : '请稍后重试。'
              }
            />
          )}
          <Card className="workspace-form-card">
            <div className="form-card-heading">
              <h2>编辑事件</h2>
              <p>修改只影响你自己的记录；不会自动通知或发送给任何人。</p>
            </div>
            <EventForm
              demo={Boolean(event.demo_case)}
              key={event.updated_at}
              initialValues={event}
              submitLabel="保存修改"
              loading={updateMutation.isPending}
              onCancel={() => setEditing(false)}
              onSubmit={(values) => updateMutation.mutate(values)}
            />
          </Card>
        </>
      ) : (
        <div className="event-detail-grid">
          <div className="event-detail-main">
            <Card className="detail-card" title="回看目的">
              <p className="preserve-lines">{event.purpose}</p>
            </Card>
            <Card className="detail-card" title="当前感受">
              <p className="preserve-lines">{event.feeling}</p>
            </Card>
            <Card className="detail-card detail-next-card">
              <div className="detail-next-step">
                <div>
                  <span className="section-kicker">下一步建议</span>
                  <h3>{nextStep.title}</h3>
                  <p>{nextStep.text}</p>
                </div>
                <Link to={nextStep.to}>
                  <Button type="primary">{nextStep.action}</Button>
                </Link>
              </div>
            </Card>
            <RememberedPromptCard eventId={event.id} />
            <FollowUpCard eventId={event.id} />
            <Card className="detail-card">
              <div className="form-card-heading">
                <h2>这段经历可以怎么走</h2>
                <p>
                  第 3、4 步是可选的。你可以停在任意一步，也可以随时回来继续。
                </p>
              </div>
              <JourneySteps eventId={event.id} statuses={statuses} />
              <div className="journey-extra-links">
                <Link to={`/events/${event.id}/worlds`}>
                  <Button size="small">可能世界</Button>
                </Link>
                <Link to={`/events/${event.id}/rehearse`}>
                  <Button size="small">表达练习</Button>
                </Link>
                <Link to={`/events/${event.id}/zhihu`}>
                  <Button size="small">其他人的经验</Button>
                </Link>
                <Link to={`/events/${event.id}/card`}>
                  <Button size="small">经验卡</Button>
                </Link>
                <Link to="/insights">
                  <Button size="small">长期观察</Button>
                </Link>
              </div>
            </Card>
          </div>

          <aside className="event-detail-aside">
            <Card className="self-card">
              <div className="self-card-head">
                <Tag color="gold">{event.self_card.label}</Tag>
                <h2>即时回望卡</h2>
              </div>
              <p className="self-card-summary">{event.self_card.summary}</p>
              <ul className="self-card-prompts">
                {event.self_card.prompts.map((prompt) => (
                  <li key={prompt}>{prompt}</li>
                ))}
              </ul>
              <p className="self-card-disclaimer">
                {event.self_card.disclaimer}
              </p>
              <p className="self-card-next">{event.self_card.next_step}</p>
            </Card>

            <div className="event-privacy-note">
              <strong>这件事默认只有你能看到。</strong>
              <p>
                你可以生成邀请，但对方只有自愿加入并得到你的明确分享后，才能看到对应内容。
                删除后，正常接口将无法再读取这条事件。
              </p>
            </div>
          </aside>
        </div>
      )}
    </WorkspaceShell>
  );
}
