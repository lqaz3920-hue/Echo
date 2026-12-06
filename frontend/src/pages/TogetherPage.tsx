import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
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
  EyeInvisibleOutlined,
  EyeOutlined,
  LogoutOutlined,
  SaveOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import {
  ApiError,
  endSharedFlow,
  generateShareDraft,
  getSharePrefill,
  getTogether,
  leaveTogether,
  revokeSharing,
  saveParticipantNarrative,
  saveSharing,
  shareAsDemoPartner,
} from '../api/client';
import type {
  ParticipantNarrative,
  PrefillItem,
  SharePrefill,
  TogetherRead,
} from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoOwnVersion } from '../demo/examples';
import { formatDateTime } from '../utils/date';

type NarrativeDraft = Pick<
  ParticipantNarrative,
  'memory' | 'known_info' | 'feelings' | 'hope'
>;

type ShareDraft = Pick<
  ParticipantNarrative,
  'share_memory' | 'share_known_info' | 'share_feelings' | 'share_hope'
>;

const EMPTY_DRAFT: NarrativeDraft = {
  memory: '',
  known_info: '',
  feelings: '',
  hope: '',
};

const EMPTY_SHARES: ShareDraft = {
  share_memory: false,
  share_known_info: false,
  share_feelings: false,
  share_hope: false,
};

const FIELD_META: Array<{
  key: keyof NarrativeDraft;
  flag: keyof ShareDraft;
  title: string;
  hint: string;
}> = [
  {
    key: 'memory',
    flag: 'share_memory',
    title: '我记得的经过',
    hint: '只写你记得的事实和细节，不需要替对方解释动机。',
  },
  {
    key: 'known_info',
    flag: 'share_known_info',
    title: '当时我知道的信息',
    hint: '哪些信息是当时就有的？哪些是后来才知道的？',
  },
  {
    key: 'feelings',
    flag: 'share_feelings',
    title: '我的感受',
    hint: '可以写失落、生气、困惑、担心，也可以写不确定。',
  },
  {
    key: 'hope',
    flag: 'share_hope',
    title: '我希望对方了解的内容',
    hint: '不是要求对方必须做到，而是你希望被听见的部分。',
  },
];

function statusLabel(status: string | null): string {
  const map: Record<string, string> = {
    active: '等待对方接受',
    deferred: '对方说稍后再说',
    accepted: '双方已连接',
    declined: '对方已拒绝',
    revoked: '邀请已撤销',
    expired: '邀请已过期',
    left: '双人流程已结束',
  };
  return status ? map[status] ?? status : '没有进行中的邀请';
}

function DemoPartnerPanel({
  example,
  shared,
  eventId,
}: {
  example: NarrativeDraft;
  shared: TogetherRead['partner_shared'];
  eventId: string;
}) {
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();
  const [filled, setFilled] = useState<Partial<NarrativeDraft>>(() =>
    Object.fromEntries(FIELD_META.filter(({ key }) => shared?.[key]).map(({ key }) => [key, example[key]])),
  );
  const [selected, setSelected] = useState<ShareDraft>(() => ({
    share_memory: Boolean(shared?.memory),
    share_known_info: Boolean(shared?.known_info),
    share_feelings: Boolean(shared?.feelings),
    share_hope: Boolean(shared?.hope),
  }));
  const mutation = useMutation({
    mutationFn: () => shareAsDemoPartner(eventId, selected),
    onSuccess: (scene) => {
      queryClient.setQueryData(['together', eventId], scene);
      void queryClient.invalidateQueries({ queryKey: ['diff', eventId] });
      void queryClient.invalidateQueries({ queryKey: ['understanding', eventId] });
      void queryClient.invalidateQueries({ queryKey: ['hypothesis-reflections', eventId] });
      message.success(Object.values(selected).some(Boolean) ? '虚构参与者已确认分享选中的内容。' : '虚构参与者已撤回分享。');
    },
  });

  return (
    <Card className="workspace-form-card demo-partner-card">
      <div className="form-card-heading">
        <h2>体验虚构参与者的版本</h2>
        <p>点击填入对方的示例，勾选愿意分享的字段，再以虚构参与者身份确认。</p>
      </div>
      <div className="demo-form-actions">
        <Button onClick={() => setFilled(example)}>一键填入对方的示例</Button>
      </div>
      <div className="demo-partner-fields">
        {FIELD_META.map(({ key, flag, title }) => (
          <div key={key}>
            <h3>{title}</h3>
            {filled[key] ? <p>{filled[key]}</p> : <DemoSuggestion value={example[key]} onApply={(value) => setFilled((current) => ({ ...current, [key]: value }))} />}
            <Checkbox
              checked={selected[flag]}
              disabled={!filled[key] || mutation.isPending}
              onChange={(event) => setSelected((current) => ({ ...current, [flag]: event.target.checked }))}
            >
              对方同意分享：{title}
            </Checkbox>
          </div>
        ))}
      </div>
      <div className="review-narrative-actions">
        <Button
          type="primary"
          disabled={!Object.values(selected).some(Boolean) && !shared}
          loading={mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          确认虚构参与者的分享范围
        </Button>
        {shared && (
          <Link to={`/events/${eventId}/diff`}>
            <Button>继续：双版本对照</Button>
          </Link>
        )}
      </div>
      {mutation.isError && <Alert type="error" showIcon message={mutation.error.message} />}
    </Card>
  );
}

export default function TogetherPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { modal, message } = AntApp.useApp();
  const [draft, setDraft] = useState<NarrativeDraft>(EMPTY_DRAFT);
  const [shares, setShares] = useState<ShareDraft>(EMPTY_SHARES);
  const [error, setError] = useState<string | null>(null);
  const [prepMode, setPrepMode] = useState<'pick' | 'ai' | 'rewrite' | null>(
    null,
  );
  const [aiConsent, setAiConsent] = useState(false);
  const [aiLabel, setAiLabel] = useState<string | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);

  const togetherQuery = useQuery({
    queryKey: ['together', eventId],
    queryFn: () => getTogether(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: (failureCount, err) => {
      if (err instanceof ApiError && err.status === 404) return false;
      return failureCount < 1;
    },
  });
  const prefillQuery = useQuery({
    queryKey: ['share-prefill', eventId],
    queryFn: () => getSharePrefill(eventId ?? ''),
    enabled: Boolean(eventId),
    retry: false,
  });

  const data = togetherQuery.data;

  useEffect(() => {
    if (!data) return;
    setDraft({
      memory: data.me.memory,
      known_info: data.me.known_info,
      feelings: data.me.feelings,
      hope: data.me.hope,
    });
    setShares({
      share_memory: data.me.share_memory,
      share_known_info: data.me.share_known_info,
      share_feelings: data.me.share_feelings,
      share_hope: data.me.share_hope,
    });
  }, [data]);

  const prefill = prefillQuery.data;
  useEffect(() => {
    if (!data || !prefill?.exists) return;
    const ownEmpty = ![
      data.me.memory,
      data.me.known_info,
      data.me.feelings,
      data.me.hope,
    ].some((value) => value.trim());
    if (ownEmpty && prepMode === null) {
      setPrepMode('pick');
    }
  }, [data, prefill, prepMode]);

  function updateMe(me: ParticipantNarrative) {
    queryClient.setQueryData<TogetherRead>(
      ['together', eventId],
      (current) => (current ? { ...current, me } : current),
    );
  }

  const saveNarrativeMutation = useMutation({
    mutationFn: () => saveParticipantNarrative(eventId ?? '', draft),
    onSuccess: (me) => {
      updateMe(me);
      setError(null);
      message.success(
        '自己的版本已保存。若修改了已分享内容，旧分享范围会自动撤回。',
      );
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '保存失败。');
    },
  });

  const confirmShareMutation = useMutation({
    mutationFn: async () => {
      await saveParticipantNarrative(eventId ?? '', draft);
      return saveSharing(eventId ?? '', shares);
    },
    onSuccess: (me) => {
      updateMe(me);
      setError(null);
      void queryClient.invalidateQueries({ queryKey: ['diff', eventId] });
      void queryClient.invalidateQueries({
        queryKey: ['understanding', eventId],
      });
      void queryClient.invalidateQueries({
        queryKey: ['hypothesis-reflections', eventId],
      });
      message.success(
        Object.values(shares).some(Boolean)
          ? '已按预览内容确认分享。'
          : '已保存版本，当前没有分享任何内容。',
      );
    },
    onError: (err) => {
      setError(
        err instanceof Error
          ? err.message
          : '保存版本或分享范围失败，请重试。',
      );
    },
  });

  const aiDraftMutation = useMutation({
    mutationFn: () => generateShareDraft(eventId ?? '', aiConsent),
    onSuccess: (result) => {
      setDraft({
        memory: result.memory,
        known_info: result.known_info,
        feelings: result.feelings,
        hope: result.hope,
      });
      setAiLabel(result.label);
      setAiError(null);
      message.success('已生成分享草稿。它还没有保存，也没有分享。');
    },
    onError: (err) => {
      setAiError(
        err instanceof Error
          ? err.message
          : '生成草稿失败；你原来的内容没有被覆盖。',
      );
    },
  });

  const revokeSharingMutation = useMutation({
    mutationFn: () => revokeSharing(eventId ?? ''),
    onSuccess: () => {
      setShares(EMPTY_SHARES);
      void queryClient.invalidateQueries({ queryKey: ['together', eventId] });
      message.success('已撤回分享。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '撤回失败。');
    },
  });

  const leaveMutation = useMutation({
    mutationFn: () => leaveTogether(eventId ?? ''),
    onSuccess: () => {
      message.success('已退出双人流程。你的记录仍只属于你。');
      navigate('/events');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '退出失败。');
    },
  });

  const endMutation = useMutation({
    mutationFn: () => endSharedFlow(eventId ?? ''),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['together', eventId] });
      void queryClient.invalidateQueries({ queryKey: ['invite', eventId] });
      message.success('双人流程已结束。对方将无法继续读取共享内容。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '结束失败。');
    },
  });

  function confirmLeave() {
    modal.confirm({
      title: '退出这次双人流程？',
      content:
        '退出后，你将无法继续读取对方未来分享的内容；你已写下的私人内容不会被删除。对方仍可使用单人功能。',
      okText: '退出',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => leaveMutation.mutateAsync(),
    });
  }

  function appendItem(field: keyof NarrativeDraft, item: PrefillItem) {
    const prefix =
      item.category === 'fact'
        ? '我记得：'
        : item.category === 'inference'
          ? '我当时猜：'
          : item.category === 'expectation'
            ? '我当时期待：'
            : '我当时不确定：';
    const line = prefix + item.text;
    setDraft((current) => ({
      ...current,
      [field]: current[field].trim()
        ? `${current[field].trim()}\n${line}`
        : line,
    }));
    message.success('已放入草稿；你可以继续修改，尚未保存或分享。');
  }

  function useNarrativeExcerpt() {
    const excerpt = prefill?.narrative_excerpt?.trim();
    if (!excerpt) return;
    setDraft((current) => ({
      ...current,
      memory: current.memory.trim()
        ? current.memory
        : `我记得：${excerpt}`,
    }));
    message.success('已把事件经过放入“我记得的经过”；尚未分享。');
  }

  function confirmEnd() {
    modal.confirm({
      title: '结束这次双人流程？',
      content:
        '结束后，对方将无法继续进入双人空间。已经看到或自行保存的内容无法通过系统撤回；对方的私人叙述不会被删除。',
      okText: '结束双人流程',
      cancelText: '取消',
      okButtonProps: { danger: true },
      onOk: () => endMutation.mutateAsync(),
    });
  }

  if (!eventId) {
    return (
      <WorkspaceShell>
        <Result status="404" title="事件不存在" />
      </WorkspaceShell>
    );
  }

  if (togetherQuery.isPending) {
    return (
      <WorkspaceShell>
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 10 }} />
        </Card>
      </WorkspaceShell>
    );
  }

  if (togetherQuery.isError) {
    const notFound =
      togetherQuery.error instanceof ApiError &&
      togetherQuery.error.status === 404;
    return (
      <WorkspaceShell>
        <Result
          status={notFound ? '404' : 'warning'}
          title={
            notFound ? '你还不能进入这次双人空间' : '暂时无法读取双人空间'
          }
          subTitle={
            notFound
              ? '邀请可能未接受、已撤销、已过期，或当前浏览器不是邀请对应的会话。'
              : togetherQuery.error instanceof Error
                ? togetherQuery.error.message
                : '请稍后重试。'
          }
          extra={
            <Link to={notFound ? '/' : `/events/${eventId}`}>
              <Button>{notFound ? '返回首页' : '返回事件'}</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  const scene = togetherQuery.data;
  const ownExample = scene.demo_version_example ?? demoOwnVersion;
  const isOwner = scene.role === 'owner';
  const sharedFieldCount = Object.values(shares).filter(Boolean).length;
  const partnerHasShared = Boolean(scene.partner_shared);
  const canEdit = isOwner || scene.participant_active;
  const ownSaved = [
    scene.me.memory,
    scene.me.known_info,
    scene.me.feelings,
    scene.me.hope,
  ].some((value) => value.trim());

  return (
    <WorkspaceShell demoEventId={scene.demo_case ? eventId : undefined}>
      <div className="workspace-back-row">
        <Link to={isOwner ? `/events/${eventId}` : '/events'}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            {isOwner ? '返回事件' : '我的事件'}
          </Button>
        </Link>
        <div className="workspace-heading-actions">
          <Tag className="stage-tag">第 3 步 · 双人空间 · 可选</Tag>
          <Link to={`/events/${eventId}/diff`}>
            <Button>查看双版本对照</Button>
          </Link>
        </div>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">
          {isOwner ? '发起人 · 你的版本' : '参与者 · 你的版本'}
        </span>
        <h1>{scene.event_title}</h1>
        <p>
          双方先独立讲述，再各自决定分享什么。这里没有谁对谁错，也不要求达成一致。
        </p>
      </div>

      <div className="together-meta-row">
        <Tag color={scene.participant_active ? 'green' : 'default'}>
          {statusLabel(scene.invite_status)}
        </Tag>
        <span>预计 {scene.estimated_minutes} 分钟</span>
        {scene.invite_expires_at && (
          <span>邀请有效期至 {formatDateTime(scene.invite_expires_at)}</span>
        )}
        <Tag>{isOwner ? '你是发起人' : '你是参与者'}</Tag>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="默认私密：只有明确分享的部分，对方才能看到"
        description="保存对已分享字段的修改后，旧的分享快照会自动撤回，需要重新确认。撤回只影响系统后的可见性；对方已经看到或自行保存的内容无法追回。"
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

      {prefill?.exists && !ownSaved && canEdit && (
        <Card className="workspace-form-card prep-card">
          <div className="form-card-heading together-card-heading">
            <div>
              <Tag color="blue">准备我的分享</Tag>
              <h2>你已经为这件事写过一些内容</h2>
            </div>
          </div>
          <p className="muted-text">
            它们目前仍然只有你能看到。你可以挑选、修改后再决定是否分享；
            选中或生成的内容都不会自动发送。
          </p>
          <div className="prep-modes">
            <Button
              type={prepMode === 'pick' ? 'primary' : 'default'}
              onClick={() => setPrepMode('pick')}
            >
              从我之前的整理挑选
            </Button>
            <Button
              type={prepMode === 'ai' ? 'primary' : 'default'}
              onClick={() => setPrepMode('ai')}
            >
              AI 帮我整理分享草稿
            </Button>
            <Button
              type={prepMode === 'rewrite' ? 'primary' : 'default'}
              onClick={() => setPrepMode('rewrite')}
            >
              我想重新写
            </Button>
          </div>

          {prepMode === 'pick' && (
            <div className="prep-panel">
              {prefill.narrative_excerpt && (
                <Button size="small" onClick={useNarrativeExcerpt}>
                  把事件经过放入“我记得的经过”
                </Button>
              )}
              <div className="prep-items">
                {prefill.items.map((item, index) => (
                  <div key={`${item.category}-${index}`} className="prep-item">
                    <div>
                      <Tag>{item.label}</Tag>
                      <p>{item.text}</p>
                    </div>
                    <div className="prep-targets">
                      <Button size="small" onClick={() => appendItem('memory', item)}>
                        经过
                      </Button>
                      <Button size="small" onClick={() => appendItem('known_info', item)}>
                        知道
                      </Button>
                      <Button size="small" onClick={() => appendItem('feelings', item)}>
                        感受
                      </Button>
                      <Button size="small" onClick={() => appendItem('hope', item)}>
                        希望
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
              {prefill.items.length === 0 && (
                <p className="muted-text">
                  还没有可挑选的四类整理；可以直接把事件经过放入草稿，或重新写。
                </p>
              )}
              <p className="muted-text">{prefill.note}</p>
            </div>
          )}

          {prepMode === 'ai' && (
            <div className="prep-panel">
              <Alert
                type="info"
                showIcon
                message="AI 草稿：可编辑，不会自动分享"
                description="只会把你自己的事件经过和当前保留的四类整理发送给模型；不会发送对方的任何内容。生成后请自行核对和修改。"
              />
              <Checkbox
                checked={aiConsent}
                onChange={(event) => setAiConsent(event.target.checked)}
              >
                我同意把上述内容发送给模型，仅用于生成这份分享草稿
              </Checkbox>
              <div className="review-narrative-actions">
                <Button
                  type="primary"
                  disabled={!aiConsent}
                  loading={aiDraftMutation.isPending}
                  onClick={() => aiDraftMutation.mutate()}
                >
                  生成分享草稿
                </Button>
                {aiLabel && <Tag color="gold">{aiLabel}</Tag>}
              </div>
              {aiError && (
                <Alert
                  type="error"
                  showIcon
                  message="生成失败，原内容没有被覆盖"
                  description={aiError}
                />
              )}
            </div>
          )}

          {prepMode === 'rewrite' && (
            <p className="muted-text prep-panel">
              直接在下面重新填写即可；空白字段可以留空，不会自动分享。
            </p>
          )}
        </Card>
      )}

      <div className="together-grid">
        <Card className="workspace-form-card">
          <div className="form-card-heading together-card-heading">
            <div>
              <Tag icon={<EyeInvisibleOutlined />} color="default">
                仅自己可见
              </Tag>
              <h2>我的版本</h2>
            </div>
            <span className="muted-text">
              {scene.me.updated_at
                ? `上次保存 ${formatDateTime(scene.me.updated_at)}`
                : '还没有保存'}
            </span>
          </div>

          <div className="together-fields">
            {scene.demo_case && (
              <div className="demo-form-actions">
                <Button
                  disabled={!canEdit}
                  onClick={() => setDraft((current) => ({
                    memory: current.memory.trim() ? current.memory : ownExample.memory,
                    known_info: current.known_info.trim() ? current.known_info : ownExample.known_info,
                    feelings: current.feelings.trim() ? current.feelings : ownExample.feelings,
                    hope: current.hope.trim() ? current.hope : ownExample.hope,
                  }))}
                >
                  一键填入我的空白项
                </Button>
              </div>
            )}
            {FIELD_META.map((field) => (
              <div key={field.key}>
                <label className="together-field">
                  <span>{field.title}</span>
                  <Input.TextArea
                    value={draft[field.key]}
                    onChange={(event) =>
                      setDraft((current) => ({
                        ...current,
                        [field.key]: event.target.value,
                      }))
                    }
                    placeholder={field.hint}
                    rows={4}
                    maxLength={3000}
                    showCount
                    disabled={!canEdit}
                  />
                </label>
                {scene.demo_case && (
                  <DemoSuggestion
                    value={ownExample[field.key]}
                    onApply={(value) => setDraft((current) => ({ ...current, [field.key]: value }))}
                    disabled={!canEdit || saveNarrativeMutation.isPending || confirmShareMutation.isPending}
                  />
                )}
              </div>
            ))}
          </div>

          <div className="review-narrative-actions">
            <Button
              type="primary"
              icon={<SaveOutlined />}
              loading={saveNarrativeMutation.isPending}
              disabled={!canEdit}
              onClick={() => saveNarrativeMutation.mutate()}
            >
              保存我的版本
            </Button>
          </div>
        </Card>

        <div className="together-side">
          <Card className="workspace-form-card">
            <div className="form-card-heading together-card-heading">
              <div>
                <Tag icon={<EyeOutlined />} color="gold">
                  准备分享
                </Tag>
                <h2>选择对方能看到的内容</h2>
              </div>
              <span className="muted-text">{sharedFieldCount}/4 项</span>
            </div>

            <div className="together-share-options">
              {FIELD_META.map((field) => {
                const empty = !draft[field.key].trim();
                return (
                  <Checkbox
                    key={field.flag}
                    checked={shares[field.flag]}
                    disabled={empty || !canEdit}
                    onChange={(event) =>
                      setShares((current) => ({
                        ...current,
                        [field.flag]: event.target.checked,
                      }))
                    }
                  >
                    {field.title}
                    {empty && <span className="muted-text">（先填写）</span>}
                  </Checkbox>
                );
              })}
            </div>

            <div className="share-preview-box">
              <strong>对方将看到</strong>
              {sharedFieldCount === 0 ? (
                <p className="muted-text">
                  目前没有勾选任何内容；对方只能看到“尚未分享”。
                </p>
              ) : (
                FIELD_META.filter((field) => shares[field.flag]).map((field) => (
                  <div key={field.key} className="share-preview-field">
                    <span>{field.title}</span>
                    <p>{draft[field.key]}</p>
                  </div>
                ))
              )}
            </div>

            <div className="review-narrative-actions">
              <Button
                type="primary"
                onClick={() => confirmShareMutation.mutate()}
                loading={confirmShareMutation.isPending}
                disabled={!canEdit}
              >
                预览并确认分享
              </Button>
              <Button
                onClick={() => revokeSharingMutation.mutate()}
                loading={revokeSharingMutation.isPending}
                disabled={!canEdit || !scene.me.shared_at}
              >
                停止分享
              </Button>
            </div>
          </Card>

          <Card className="detail-card">
            <div className="form-card-heading together-card-heading">
              <div>
                <Tag icon={<TeamOutlined />} color="green">
                  对方分享的内容
                </Tag>
                <h2>来自对方</h2>
              </div>
              {scene.partner_shared?.shared_at && (
                <span className="muted-text">
                  {formatDateTime(scene.partner_shared.shared_at)}
                </span>
              )}
            </div>

            {!partnerHasShared ? (
              scene.partner_shared_available ? (
                <Alert
                  type="info"
                  showIcon
                  message="对方已经选择分享，但你先要自己的版本"
                  description="双方都先独立保存自己的版本后，这里才会显示对方明确分享的内容。"
                />
              ) : (
                <Empty description="对方尚未分享任何内容，或已撤回分享。" />
              )
            ) : (
              <div className="partner-shared-fields">
                {FIELD_META.map((field) => {
                  const value = scene.partner_shared?.[field.key];
                  if (!value) return null;
                  return (
                    <div key={field.key} className="share-preview-field">
                      <span>{field.title}</span>
                      <p>{value}</p>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      </div>

      {scene.demo_partner_example && (
        ownSaved ? (
          <DemoPartnerPanel
            key={eventId}
            eventId={eventId}
            example={scene.demo_partner_example}
            shared={scene.partner_shared}
          />
        ) : (
          <Alert className="workspace-alert" type="info" showIcon message="保存自己的版本后，即可体验虚构参与者选择分享。" />
        )
      )}

      <Card className="workspace-form-card together-stop-card">
        <div>
          <h2>{isOwner ? '结束双人流程' : '退出双人流程'}</h2>
          <p>
            任何一方都可以停止。退出不会删除你已写下的私人内容，也不会要求对方同意。
          </p>
        </div>
        {isOwner ? (
          <Button danger onClick={confirmEnd} loading={endMutation.isPending}>
            <LogoutOutlined /> 结束双人流程
          </Button>
        ) : (
          <Button danger onClick={confirmLeave} loading={leaveMutation.isPending}>
            <LogoutOutlined /> 退出双人流程
          </Button>
        )}
      </Card>

      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="匿名会话限制"
        description="双方身份都只绑定当前浏览器的匿名会话。清除浏览器数据或更换设备后，暂时无法恢复；当前版本也没有通知、催促或自动发送功能。"
      />
    </WorkspaceShell>
  );
}
