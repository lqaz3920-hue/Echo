import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Alert,
  Button,
  Card,
  Empty,
  Skeleton,
  Tag,
} from 'antd';
import { PlusOutlined, RightOutlined } from '@ant-design/icons';
import { listEvents } from '../api/client';
import WorkspaceShell from '../components/WorkspaceShell';
import { formatDateTime } from '../utils/date';

export default function EventsPage() {
  const eventsQuery = useQuery({
    queryKey: ['events'],
    queryFn: listEvents,
    staleTime: 10_000,
  });

  return (
    <WorkspaceShell>
      <div className="workspace-back-row">
        <Link to="/">
          <Button type="text">返回首页</Button>
        </Link>
        <Tag className="stage-tag">事件胶囊</Tag>
      </div>

      <div className="workspace-heading workspace-heading-with-action">
        <div>
          <span className="section-kicker">我的事件</span>
          <h1>已经放下来的事，会在这里等你。</h1>
          <p>
            这些记录只属于当前匿名会话。你可以继续查看、修改或删除；
            单人整理、可能世界、表达练习、知乎参考和双人邀请都在事件详情页。
          </p>
        </div>
        <Link to="/events/new">
          <Button type="primary" size="large" icon={<PlusOutlined />}>
            新建事件
          </Button>
        </Link>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="匿名会话限制"
        description="清除浏览器数据、使用无痕窗口或更换设备后，暂时可能无法找回记录。当前版本仅用于本地开发和虚构数据测试。"
      />

      {eventsQuery.isPending && (
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 4 }} />
        </Card>
      )}

      {eventsQuery.isError && (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="暂时无法读取事件"
          description={
            eventsQuery.error instanceof Error
              ? eventsQuery.error.message
              : '请稍后重试。'
          }
          action={
            <Button size="small" onClick={() => void eventsQuery.refetch()}>
              重试
            </Button>
          }
        />
      )}

      {eventsQuery.isSuccess && eventsQuery.data.total === 0 && (
        <Card className="workspace-form-card empty-card">
          <Empty
            description={
              <span>
                还没有回看记录。可以先从一件小事开始，不需要写得很完整。
              </span>
            }
          >
            <Link to="/events/new">
              <Button type="primary" size="large">
                回看一件事
              </Button>
            </Link>
          </Empty>
        </Card>
      )}

      {eventsQuery.isSuccess && eventsQuery.data.total > 0 && (
        <div className="event-list">
          <div className="event-list-meta">
            共 {eventsQuery.data.total} 个事件
          </div>
          {eventsQuery.data.items.map((event) => (
            <Link
              key={event.id}
              to={`/events/${event.id}`}
              className="event-list-link"
            >
              <Card className="event-list-card" hoverable>
                <div className="event-list-card-main">
                  <div className="event-list-card-head">
                    <h2>{event.title}</h2>
                    <RightOutlined />
                  </div>
                  <p>{event.purpose_preview}</p>
                  <div className="event-list-card-meta">
                    {event.relationship_type ? (
                      <Tag>{event.relationship_type}</Tag>
                    ) : (
                      <Tag>未填写关系类型</Tag>
                    )}
                    <span>更新于 {formatDateTime(event.updated_at)}</span>
                  </div>
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </WorkspaceShell>
  );
}
