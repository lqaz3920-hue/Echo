import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Result,
  Select,
  Skeleton,
  Tag,
} from 'antd';
import {
  ArrowLeftOutlined,
  CopyOutlined,
  LinkOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  acceptAsDemoPartner,
  createInvite,
  getEvent,
  getInviteStatus,
  revokeInvite,
} from '../api/client';
import type { InviteCreated } from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { formatDateTime } from '../utils/date';

const STATUS_LABELS: Record<string, string> = {
  active: '等待对方接受',
  deferred: '对方说稍后再说',
  accepted: '对方已加入',
  declined: '对方已拒绝',
  revoked: '邀请已撤销',
  expired: '邀请已过期',
  left: '双人流程已结束',
};

export default function InvitePage() {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { modal, message } = AntApp.useApp();
  const [estimatedMinutes, setEstimatedMinutes] = useState(15);
  const [expiresInDays, setExpiresInDays] = useState(7);
  const [created, setCreated] = useState<InviteCreated | null>(null);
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
  const inviteQuery = useQuery({
    queryKey: ['invite', eventId],
    queryFn: () => getInviteStatus(eventId ?? ''),
    enabled: Boolean(eventId),
  });

  useEffect(() => {
    const status = inviteQuery.data;
    if (status?.estimated_minutes) {
      setEstimatedMinutes(status.estimated_minutes);
    }
  }, [inviteQuery.data?.estimated_minutes]);

  const createMutation = useMutation({
    mutationFn: () =>
      createInvite(eventId ?? '', estimatedMinutes, expiresInDays),
    onSuccess: (data) => {
      setCreated(data);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ['invite', eventId] });
      message.success('邀请已生成。链接只显示这一次，请自行复制保存。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '生成邀请失败。');
    },
  });

  const revokeMutation = useMutation({
    mutationFn: () => revokeInvite(eventId ?? ''),
    onSuccess: () => {
      setCreated(null);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ['invite', eventId] });
      message.success('邀请已撤销。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '撤销失败。');
    },
  });

  const demoJoinMutation = useMutation({
    mutationFn: (token: string) => acceptAsDemoPartner(eventId ?? '', token),
    onSuccess: (result) => {
      setCreated(null);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ['invite', eventId] });
      void queryClient.invalidateQueries({ queryKey: ['together', eventId] });
      navigate(result.together_path);
    },
    onError: (err) => setError(err instanceof Error ? err.message : '虚构参与者未能加入。'),
  });

  if (!eventId) {
    return (
      <WorkspaceShell>
        <Result status="404" title="事件不存在" />
      </WorkspaceShell>
    );
  }

  if (eventQuery.isPending || inviteQuery.isPending) {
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

  const event = eventQuery.data;
  const status = inviteQuery.data;
  const active = Boolean(status?.participant_active);
  const inviteUrl = created
    ? `${window.location.origin}${created.invite_path}`
    : '';
  const copyText = created
    ? `我想邀请你一起回看「${event.title}」。\n\n` +
      `这不是要你道歉或和好，也不要求我们达成一致。` +
      `你可以拒绝、稍后再说或随时退出。\n\n` +
      `预计花费 ${created.estimated_minutes} 分钟。\n` +
      `如果你愿意，可以在这里看看：${inviteUrl}`
    : '';

  async function copyInvite() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(copyText);
      message.success('邀请文案和链接已复制。');
    } catch {
      message.info('浏览器未允许自动复制，请手动选中链接复制。');
    }
  }

  function confirmRevoke() {
    modal.confirm({
      title: '撤销这个邀请？',
      content:
        '撤销后，旧链接立即失效。已经加入的参与者不会被自动移除；如需结束双人流程，请使用“结束双人流程”。',
      okText: '撤销邀请',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => revokeMutation.mutateAsync(),
    });
  }

  return (
    <WorkspaceShell demoEventId={event.demo_case ? event.id : undefined}>
      <div className="workspace-back-row">
        <Link to={`/events/${event.id}`}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回事件
          </Button>
        </Link>
        <Tag className="stage-tag">第 3 步 · 邀请对方 · 可选</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">自愿、独立、可退出</span>
        <h1>邀请对方，各自讲述</h1>
        <p>
          对方先独立填写自己的版本，再各自选择愿意分享的内容。系统不会自动发送、
          催促或代替你联系对方。
        </p>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="邀请链接是一项访问凭证"
        description={
          `任何拿到完整链接的人，都可能看到事件名称、邀请目的和预计时间。` +
          `请只发给你想邀请的人。链接默认 ${expiresInDays} 天后失效，也可以随时撤销。`
        }
      />

      {active && (
        <Alert
          className="workspace-alert"
          type="success"
          showIcon
          message="对方已经加入"
          description="现在可以进入双人空间，各自填写并选择分享范围。旧的邀请链接不再接受新的参与者。"
          action={
            <Link to={`/events/${event.id}/together`}>
              <Button type="primary">进入双人空间</Button>
            </Link>
          }
        />
      )}

      <div className="invite-grid">
        <Card className="workspace-form-card">
          <div className="form-card-heading">
            <h2>邀请设置</h2>
            <p>先预览，再自己复制发送。系统不会自动发送任何消息。</p>
          </div>

          <div className="invite-settings">
            <div className="invite-setting">
              预计时间
              <Select
                aria-label="预计时间"
                value={estimatedMinutes}
                onChange={setEstimatedMinutes}
                options={[
                  { value: 10, label: '约 10 分钟' },
                  { value: 15, label: '约 15 分钟' },
                  { value: 20, label: '约 20 分钟' },
                  { value: 30, label: '约 30 分钟' },
                ]}
              />
              {event.demo_case && <DemoSuggestion value="约 15 分钟" onApply={() => setEstimatedMinutes(15)} disabled={active} />}
            </div>
            <div className="invite-setting">
              有效期
              <Select
                aria-label="有效期"
                value={expiresInDays}
                onChange={setExpiresInDays}
                options={[
                  { value: 1, label: '1 天' },
                  { value: 3, label: '3 天' },
                  { value: 7, label: '7 天' },
                  { value: 14, label: '14 天' },
                ]}
              />
              {event.demo_case && <DemoSuggestion value="7 天" onApply={() => setExpiresInDays(7)} disabled={active} />}
            </div>
          </div>

          <div className="invite-preview-box">
            <div className="invite-preview-head">
              <Tag color="green">邀请预览</Tag>
              <span>请先检查是否包含不想发出的信息</span>
            </div>
            <strong>{event.title}</strong>
            <p>{event.purpose}</p>
            <p>
              不要求道歉或和好，也不要求达成一致。对方可以拒绝、稍后再说或退出。
            </p>
            <p>预计 {estimatedMinutes} 分钟。</p>
          </div>

          <div className="review-narrative-actions">
            <Button
              type="primary"
              icon={<TeamOutlined />}
              onClick={() => createMutation.mutate()}
              loading={createMutation.isPending}
              disabled={active}
            >
              {status?.exists ? '重新生成邀请链接' : '生成邀请链接'}
            </Button>
            {status?.exists && (
              <Button
                danger
                onClick={confirmRevoke}
                loading={revokeMutation.isPending}
                disabled={active}
              >
                撤销邀请
              </Button>
            )}
          </div>

          {created && (
            <div className="invite-created-box">
              <div className="invite-created-head">
                <Tag color="gold">链接只显示这一次</Tag>
                <Button
                  size="small"
                  icon={<CopyOutlined />}
                  onClick={() => void copyInvite()}
                >
                  复制文案和链接
                </Button>
              </div>
              <code>{inviteUrl}</code>
              <p>
                重新生成会立即替换旧链接。请现在复制，刷新页面后不会再次显示完整链接。
              </p>
              {event.demo_case === 'guided' && !active && (
                <div className="demo-form-actions">
                  <Button
                    type="primary"
                    loading={demoJoinMutation.isPending}
                    disabled={revokeMutation.isPending || createMutation.isPending}
                    onClick={() => demoJoinMutation.mutate(created.token)}
                  >
                    让虚构参与者接受邀请
                  </Button>
                  <p className="muted-text">可在当前浏览器体验双方流程，无需发送链接。</p>
                </div>
              )}
            </div>
          )}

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
        </Card>

        <Card className="detail-card invite-status-card">
          <h2>邀请状态</h2>
          {!status?.exists ? (
            <p className="muted-text">还没有生成邀请。</p>
          ) : (
            <>
              <div className="invite-status-line">
                <Tag color={active ? 'green' : 'default'}>
                  {STATUS_LABELS[status.status ?? ''] ?? status.status}
                </Tag>
                {status.estimated_minutes && (
                  <span>预计 {status.estimated_minutes} 分钟</span>
                )}
              </div>
              {status.expires_at && (
                <p>有效期至：{formatDateTime(status.expires_at)}</p>
              )}
              {status.participant_joined_at && (
                <p>加入时间：{formatDateTime(status.participant_joined_at)}</p>
              )}
              <p className="muted-text">
                邀请链接只保存哈希值，服务端不会保存可再次展示的完整 token。
              </p>
            </>
          )}

          <div className="invite-privacy-list">
            <p>
              <SafetyCertificateOutlined /> 不自动联系对方
            </p>
            <p>
              <LinkOutlined /> 邀请页只展示事件名称、目的和预计时间
            </p>
            <p>
              <TeamOutlined /> 双方独立填写，授权前不读取对方私人叙述
            </p>
          </div>

          <Link to={`/events/${event.id}/together`}>
            <Button block>查看双人空间</Button>
          </Link>
        </Card>
      </div>

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="匿名会话限制"
        description="对方需要在同一浏览器中完成邀请接受和填写。清除浏览器数据、更换设备或无痕窗口后，暂时无法找回身份或双人流程。当前版本仅用于本地开发和虚构数据测试。"
      />
    </WorkspaceShell>
  );
}
