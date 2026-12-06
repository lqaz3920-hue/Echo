import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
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
  CheckOutlined,
  ClockCircleOutlined,
  CloseOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import {
  acceptInvite,
  declineInvite,
  deferInvite,
  previewInvite,
} from '../api/client';
import WorkspaceShell from '../components/WorkspaceShell';
import { formatDateTime } from '../utils/date';

export default function InviteLandingPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { modal, message } = AntApp.useApp();
  const token = params.get('token') ?? '';

  const previewQuery = useQuery({
    queryKey: ['invite-preview', token],
    queryFn: () => previewInvite(token),
    enabled: Boolean(token),
    retry: false,
  });

  const acceptMutation = useMutation({
    mutationFn: () => acceptInvite(token),
    onSuccess: (data) => {
      message.success('已加入双人空间。');
      navigate(data.together_path);
    },
  });

  const deferMutation = useMutation({
    mutationFn: () => deferInvite(token),
    onSuccess: () => {
      message.success('已记下“稍后再说”。你可以稍后重新打开这个链接。');
    },
  });

  const declineMutation = useMutation({
    mutationFn: () => declineInvite(token),
    onSuccess: () => {
      message.success('已拒绝邀请。');
    },
  });

  function confirmDecline() {
    modal.confirm({
      title: '拒绝这个邀请？',
      content:
        '拒绝不会影响你已有的记录，也不会自动通知或催促你。发起人仍可以使用单人功能。',
      okText: '拒绝',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => declineMutation.mutateAsync(),
    });
  }

  if (!token) {
    return (
      <WorkspaceShell>
        <Result
          status="404"
          title="邀请链接不完整"
          subTitle="请让发起人重新复制完整链接。"
          extra={
            <Link to="/">
              <Button>返回首页</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  if (previewQuery.isPending) {
    return (
      <WorkspaceShell>
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 8 }} />
        </Card>
      </WorkspaceShell>
    );
  }

  if (previewQuery.isError) {
    return (
      <WorkspaceShell>
        <Result
          status="warning"
          title="暂时无法读取邀请"
          subTitle={
            previewQuery.error instanceof Error
              ? previewQuery.error.message
              : '请稍后重试。'
          }
          extra={
            <Button onClick={() => void previewQuery.refetch()}>重试</Button>
          }
        />
      </WorkspaceShell>
    );
  }

  const preview = previewQuery.data;
  const canEnter = preview.status === 'accepted' && Boolean(preview.event_id);
  const busy =
    acceptMutation.isPending ||
    deferMutation.isPending ||
    declineMutation.isPending;

  return (
    <WorkspaceShell>
      <div className="workspace-heading invite-landing-heading">
        <span className="section-kicker">双人回看邀请</span>
        <h1>
          {preview.valid && preview.event_title
            ? preview.event_title
            : '这份邀请暂时不能使用'}
        </h1>
        <p>{preview.message}</p>
      </div>

      {preview.valid ? (
        <>
          <Card className="workspace-form-card invite-letter">
            <div className="invite-letter-meta">
              <Tag icon={<TeamOutlined />}>自愿参加</Tag>
              {preview.estimated_minutes && (
                <Tag icon={<ClockCircleOutlined />}>
                  预计 {preview.estimated_minutes} 分钟
                </Tag>
              )}
              {preview.expires_at && (
                <Tag>有效期至 {formatDateTime(preview.expires_at)}</Tag>
              )}
            </div>
            <h2>邀请目的</h2>
            <p className="preserve-lines">{preview.purpose}</p>
            <Alert
              type="info"
              showIcon
              message="这不是道歉或和好要求"
              description="双方会先独立写下自己的版本，再各自选择愿意分享的内容。你可以拒绝、稍后再说或加入后退出；系统不会自动联系或催促任何人。"
            />
          </Card>

          <Card className="workspace-form-card">
            <div className="form-card-heading">
              <h2>你要加入吗？</h2>
              <p>
                加入后，你会先看到自己的填写区。对方未明确分享的内容，你无法读取。
              </p>
            </div>
            <div className="invite-action-row">
              <Button
                type="primary"
                size="large"
                icon={<CheckOutlined />}
                loading={acceptMutation.isPending}
                disabled={busy}
                onClick={() => acceptMutation.mutate()}
              >
                愿意加入
              </Button>
              <Button
                size="large"
                icon={<ClockCircleOutlined />}
                loading={deferMutation.isPending}
                disabled={busy}
                onClick={() => deferMutation.mutate()}
              >
                稍后再说
              </Button>
              <Button
                danger
                size="large"
                icon={<CloseOutlined />}
                loading={declineMutation.isPending}
                disabled={busy}
                onClick={confirmDecline}
              >
                拒绝邀请
              </Button>
            </div>
            {acceptMutation.isError && (
              <Alert
                className="workspace-alert"
                type="error"
                showIcon
                message="加入失败"
                description={
                  acceptMutation.error instanceof Error
                    ? acceptMutation.error.message
                    : '请稍后重试。'
                }
              />
            )}
          </Card>
        </>
      ) : canEnter ? (
        <Card className="workspace-form-card">
          <Button
            type="primary"
            size="large"
            onClick={() => navigate(`/events/${preview.event_id}/together`)}
          >
            进入双人空间
          </Button>
        </Card>
      ) : (
        <Result
          status="info"
          title="邀请不可用"
          subTitle={preview.message}
          extra={
            <Link to="/">
              <Button>返回首页</Button>
            </Link>
          }
        />
      )}

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="匿名会话限制"
        description="接受邀请后，双人身份与当前浏览器绑定。清除浏览器数据、更换设备或使用无痕窗口后，暂时无法找回身份。请不要通过公开群聊或截图传播邀请链接。"
      />
    </WorkspaceShell>
  );
}
