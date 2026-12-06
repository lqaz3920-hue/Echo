import { Link, useNavigate, useSearchParams } from 'react-router-dom';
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
import {
  ArrowLeftOutlined,
  CheckOutlined,
  DeleteOutlined,
  EyeOutlined,
} from '@ant-design/icons';
import {
  createGuidedDemo,
  deleteObservation,
  listObservations,
  updateObservation,
} from '../api/client';
import WorkspaceShell from '../components/WorkspaceShell';
import { demoFollowUpEvent } from '../demo/examples';
import { formatDateTime } from '../utils/date';

export default function InsightsPage() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isDemo = searchParams.get('demo') === '1';
  const { modal, message } = AntApp.useApp();
  const observationsQuery = useQuery({
    queryKey: ['observations'],
    queryFn: listObservations,
  });
  const secondCase = useMutation({
    mutationFn: () => createGuidedDemo(demoFollowUpEvent, 'follow_up'),
    onSuccess: (event) => navigate(`/events/${event.id}/card`),
    onError: (error) => message.error(error instanceof Error ? error.message : '打开另一则示例失败。'),
  });

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      status,
    }: {
      id: string;
      status: 'accepted' | 'watching' | 'dismissed';
    }) => updateObservation(id, status),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['observations'] });
      message.success('观察状态已更新。');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => deleteObservation(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['observations'] });
      message.success('这条观察已删除，不再显示。');
    },
  });

  function confirmDelete(id: string) {
    modal.confirm({
      title: '删除这条长期观察？',
      content:
        '删除后不再显示。它只是规则生成的待确认观察，不是人格画像；经验卡本身不会被删除。',
      okText: '删除观察',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => deleteMutation.mutateAsync(id),
    });
  }

  if (observationsQuery.isPending) {
    return (
      <WorkspaceShell>
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 8 }} />
        </Card>
      </WorkspaceShell>
    );
  }

  if (observationsQuery.isError) {
    return (
      <WorkspaceShell>
        <Result
          status="warning"
          title="暂时无法读取长期观察"
          subTitle={
            observationsQuery.error instanceof Error
              ? observationsQuery.error.message
              : '请稍后重试。'
          }
          extra={
            <Button onClick={() => void observationsQuery.refetch()}>
              重试
            </Button>
          }
        />
      </WorkspaceShell>
    );
  }

  const data = observationsQuery.data;

  return (
    <WorkspaceShell>
      <div className="workspace-back-row">
        <Link to="/">
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回首页
          </Button>
        </Link>
        <Tag className="stage-tag">我的长期观察</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">来自你主动保存的经验卡</span>
        <h1>待确认的重复观察</h1>
        <p>
          这些是按关键词规则从你允许长期观察的经验卡里整理的线索。
          它们不是诊断、不是固定人格，也不是对你的结论。
        </p>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="规则版 · 非 AI 观察"
        description={data.note}
      />

      {data.items.length === 0 ? (
        <Card className="workspace-form-card">
          <Empty description="目前信息不足，还没有重复观察。至少需要两张你主动保存并允许长期观察的经验卡。" />
          <div className="review-narrative-actions">
            <Link to="/events">
              <Button type={isDemo ? 'default' : 'primary'}>去保存经验卡</Button>
            </Link>
            {isDemo && (
              <Button type="primary" loading={secondCase.isPending} onClick={() => secondCase.mutate()}>
                打开第二则虚构案例并保存经验卡
              </Button>
            )}
          </div>
        </Card>
      ) : (
        <div className="observation-list">
          {data.items.map((observation) => (
            <Card key={observation.id} className="workspace-form-card">
              <div className="observation-head">
                <div>
                  <Tag color="gold">{observation.label}</Tag>
                  <Tag>{observation.sample_count} 张经验卡</Tag>
                  {observation.status === 'accepted' && (
                    <Tag color="green">愿意记住</Tag>
                  )}
                  {observation.status === 'watching' && (
                    <Tag color="blue">继续观察</Tag>
                  )}
                </div>
                <span className="muted-text">
                  {formatDateTime(observation.updated_at)}
                </span>
              </div>
              <p className="observation-text">{observation.text}</p>
              <div className="observation-sources">
                <span>来源经验卡：</span>
                {observation.source_cards.map((card) => (
                  <Link key={card.id} to={`/events/${card.event_id}/card`}>
                    {card.title}
                  </Link>
                ))}
              </div>
              <div className="observation-actions">
                <Button
                  type="primary"
                  icon={<CheckOutlined />}
                  onClick={() =>
                    updateMutation.mutate({
                      id: observation.id,
                      status: 'accepted',
                    })
                  }
                  loading={updateMutation.isPending}
                >
                  愿意记住
                </Button>
                <Button
                  icon={<EyeOutlined />}
                  onClick={() =>
                    updateMutation.mutate({
                      id: observation.id,
                      status: 'watching',
                    })
                  }
                  loading={updateMutation.isPending}
                >
                  继续观察
                </Button>
                <Button
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => confirmDelete(observation.id)}
                  loading={deleteMutation.isPending}
                >
                  删除
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="长期记忆边界"
        description="只有你主动保存并勾选“允许长期观察”的经验卡会参与；删除经验卡或取消授权后，相关观察会重新计算或失效。你随时可以删除观察。"
      />
    </WorkspaceShell>
  );
}
