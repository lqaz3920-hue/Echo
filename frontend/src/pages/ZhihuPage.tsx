import { useState } from 'react';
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
  Result,
  Skeleton,
  Tag,
} from 'antd';
import { ArrowLeftOutlined, LinkOutlined, SearchOutlined } from '@ant-design/icons';
import {
  ApiError,
  deleteZhihuReference,
  fetchMeta,
  getEvent,
  getZhihuSearch,
  listZhihuReferences,
  revokeZhihuConsent,
  saveZhihuReference,
  scrubZhihuQuery,
  searchZhihu,
} from '../api/client';
import type { ZhihuSearchRead } from '../api/types';
import WorkspaceShell from '../components/WorkspaceShell';
import DemoSuggestion from '../components/DemoSuggestion';
import { demoZhihuQuery } from '../demo/examples';
import { formatDateTime, formatUnixDateTime } from '../utils/date';

export default function ZhihuPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const queryClient = useQueryClient();
  const { message } = AntApp.useApp();
  const [rawQuery, setRawQuery] = useState('');
  const [scrubbedQuery, setScrubbedQuery] = useState('');
  const [consent, setConsent] = useState(false);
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
  const metaQuery = useQuery({
    queryKey: ['meta'],
    queryFn: fetchMeta,
    staleTime: 60_000,
  });
  const searchQuery = useQuery({
    queryKey: ['zhihu-search', eventId],
    queryFn: () => getZhihuSearch(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const referencesQuery = useQuery({
    queryKey: ['zhihu-references', eventId],
    queryFn: () => listZhihuReferences(eventId ?? ''),
    enabled: Boolean(eventId),
  });
  const savedUrls = new Set(
    referencesQuery.data?.items.map((item) => item.url) ?? [],
  );

  const scrubMutation = useMutation({
    mutationFn: () => scrubZhihuQuery(eventId ?? '', rawQuery.trim()),
    onSuccess: (data) => {
      setScrubbedQuery(data.scrubbed_query);
      setError(null);
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '脱敏检查失败。');
    },
  });

  const searchMutation = useMutation({
    mutationFn: () =>
      searchZhihu(eventId ?? '', scrubbedQuery.trim(), consent),
    onSuccess: (data) => {
      queryClient.setQueryData(['zhihu-search', eventId], data);
      setScrubbedQuery(data.query);
      setError(null);
      message.success(
        data.mode === 'mock'
          ? '已返回 Mock 搜索结果。'
          : `已返回 ${data.result_count} 条知乎结果。`,
      );
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '搜索失败，请重试。');
    },
  });

  const revokeMutation = useMutation({
    mutationFn: () => revokeZhihuConsent(eventId ?? ''),
    onSuccess: () => {
      queryClient.setQueryData<ZhihuSearchRead>(
        ['zhihu-search', eventId],
        (current) =>
          current ? { ...current, zhihu_consent: false } : current,
      );
      setConsent(false);
      message.success('已撤回知乎搜索同意。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '撤回失败。');
    },
  });

  const saveRefMutation = useMutation({
    mutationFn: (item: { title: string; url: string }) =>
      saveZhihuReference(eventId ?? '', item.title, item.url),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['zhihu-references', eventId],
      });
      message.success('已收藏为当前事件的“其他人的经验视角”。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '收藏失败。');
    },
  });

  const deleteRefMutation = useMutation({
    mutationFn: (refId: string) => deleteZhihuReference(refId),
    onSuccess: () => {
      void queryClient.invalidateQueries({
        queryKey: ['zhihu-references', eventId],
      });
      message.success('已移除知乎引用。');
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : '移除失败。');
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
            <Link to="/events">
              <Button>返回我的事件</Button>
            </Link>
          }
        />
      </WorkspaceShell>
    );
  }

  const event = eventQuery.data;
  const zhihu = metaQuery.data?.zhihu;
  const isMock = zhihu?.mode !== 'real';
  const backendReady = Boolean(zhihu && (isMock || zhihu.configured));
  const canSearch = Boolean(
    backendReady && scrubbedQuery.trim() && consent && !searchMutation.isPending,
  );
  const results = searchQuery.data;

  return (
    <WorkspaceShell demoEventId={event.demo_case ? event.id : undefined}>
      <div className="workspace-back-row">
        <Link to={`/events/${event.id}`}>
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回事件
          </Button>
        </Link>
        <Tag className="stage-tag">第 2 步 · 其他人的经验</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">知乎真实案例</span>
        <h1>{event.title}</h1>
        <p>
          用公开主题关键词查找其他人的经历和观点。只发送脱敏后的关键词，
          不发送事件经过、感受、关系类型或任何身份信息。
          自动脱敏只覆盖部分格式，请自行检查姓名、学校、单位、地址等识别信息。
        </p>
      </div>

      {zhihu?.mode === 'mock' ? (
        <Alert
          className="workspace-alert"
          type="info"
          showIcon
          message="当前为 Mock 搜索"
          description="不会请求知乎；结果会明确标注为 Mock，且没有真实链接。真实搜索需要服务端配置 Access Secret。"
        />
      ) : zhihu ? (
        <Alert
          className="workspace-alert"
          type={zhihu.configured ? 'warning' : 'error'}
          showIcon
          message={
            zhihu.configured ? '当前为真实知乎搜索' : '知乎搜索尚未配置'
          }
          description={
            zhihu.configured
              ? '脱敏后的关键词会发送给知乎开放平台搜索接口。返回内容只作为其他人的经历参考。'
              : '服务端缺少知乎 Access Secret，搜索会失败。'
          }
        />
      ) : (
        <Alert
          className="workspace-alert"
          type="warning"
          showIcon
          message="暂时无法读取知乎配置"
          description="请确认后端 /api/v1/meta 可访问后重试。"
        />
      )}

      <Card className="workspace-form-card">
        <div className="form-card-heading">
          <h2>搜索公开主题</h2>
          <p>
            请只输入公开主题词，例如“朋友临时取消约定 怎么理解”。
            不要输入姓名、学校、单位、手机号、邮箱或链接。
          </p>
        </div>
        <Input
          value={rawQuery}
          onChange={(event) => {
            setRawQuery(event.target.value);
            setScrubbedQuery('');
          }}
          placeholder="例如：朋友临时取消约定 怎么理解"
          maxLength={100}
          showCount
          onPressEnter={() => {
            if (rawQuery.trim()) scrubMutation.mutate();
          }}
        />
        {event.demo_case && (
          <DemoSuggestion
            value={demoZhihuQuery}
            onApply={(value) => {
              setRawQuery(value);
              setScrubbedQuery('');
              setConsent(false);
            }}
            disabled={scrubMutation.isPending}
          />
        )}
        <div className="review-narrative-actions">
          <Button
            icon={<SearchOutlined />}
            onClick={() => scrubMutation.mutate()}
            loading={scrubMutation.isPending}
            disabled={!rawQuery.trim()}
          >
            检查并脱敏
          </Button>
        </div>

        {scrubbedQuery && (
          <div className="zhihu-scrub-box">
            <div className="form-card-heading">
              <h3>将发送的关键词</h3>
              <p>你可以继续修改；搜索前后端还会再脱敏一次。自动脱敏不保证覆盖所有身份信息，请自行检查。</p>
            </div>
            <Input
              value={scrubbedQuery}
              onChange={(event) => setScrubbedQuery(event.target.value)}
              maxLength={100}
              showCount
            />
            {event.demo_case && (
              <DemoSuggestion
                value={demoZhihuQuery}
                onApply={(value) => {
                  setScrubbedQuery(value);
                  setConsent(false);
                }}
                disabled={searchMutation.isPending}
              />
            )}
            <Checkbox
              checked={consent}
              onChange={(event) => setConsent(event.target.checked)}
              disabled={!backendReady}
            >
              我已检查上述关键词，并同意将它发送给知乎搜索；不发送事件叙述、感受或身份信息。
            </Checkbox>
            <div className="review-narrative-actions">
              <Button
                type="primary"
                icon={<SearchOutlined />}
                onClick={() => searchMutation.mutate()}
                disabled={!canSearch}
                loading={searchMutation.isPending}
              >
                搜索知乎
              </Button>
            </div>
          </div>
        )}

        {error && (
          <Alert
            className="workspace-alert"
            type="error"
            showIcon
            message="搜索失败"
            description={error}
            closable
            onClose={() => setError(null)}
          />
        )}
      </Card>

      {searchQuery.isPending ? (
        <Card className="workspace-form-card">
          <Skeleton active paragraph={{ rows: 6 }} />
        </Card>
      ) : searchQuery.isError ? (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="暂时无法读取搜索结果"
          description={
            searchQuery.error instanceof Error
              ? searchQuery.error.message
              : '请稍后重试。'
          }
          action={
            <Button
              size="small"
              onClick={() => void searchQuery.refetch()}
            >
              重试
            </Button>
          }
        />
      ) : results?.run_id ? (
        <>
          <div className="analysis-meta-row">
            <Tag color={results.mode === 'mock' ? 'gold' : 'green'}>
              {results.label}
            </Tag>
            <span>
              {results.provider} · {results.result_count} 条 ·{' '}
              {results.searched_at ? formatDateTime(results.searched_at) : ''}
            </span>
            {results.from_cache && <Tag>缓存结果</Tag>}
            {results.zhihu_consent && (
              <Button
                type="link"
                size="small"
                onClick={() => revokeMutation.mutate()}
              >
                撤回知乎搜索同意
              </Button>
            )}
          </div>

          <Alert
            className="workspace-alert"
            type="info"
            showIcon
            message="其他人的经历仅供参考"
            description="这些内容不能证明你或对方的真实想法，也不能证明当前事件中哪一种解释是真的。"
          />

          {results.items.length === 0 ? (
            <Card className="workspace-form-card">
              <Empty description="没有找到相关结果。可以换一个更宽泛的公开主题词后重试。" />
            </Card>
          ) : (
            <div className="zhihu-results">
              {results.items.map((item, index) => (
                <Card
                  key={`${item.url ?? 'mock'}-${index}`}
                  className="zhihu-result-card"
                >
                  <div className="zhihu-result-head">
                    <h2>{item.title}</h2>
                    <div className="zhihu-result-actions">
                      {item.url ? (
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="zhihu-link"
                        >
                          <LinkOutlined /> 原文
                        </a>
                      ) : (
                        <Tag>Mock 数据，无真实链接</Tag>
                      )}
                      {results.mode === 'real' && item.url && (
                        <Button
                          size="small"
                          disabled={savedUrls.has(item.url)}
                          loading={
                            saveRefMutation.isPending &&
                            saveRefMutation.variables?.url === item.url
                          }
                          onClick={() =>
                            saveRefMutation.mutate({
                              title: item.title,
                              url: item.url as string,
                            })
                          }
                        >
                          {savedUrls.has(item.url)
                            ? '已收藏'
                            : '收藏为经验视角'}
                        </Button>
                      )}
                    </div>
                  </div>
                  <p className="zhihu-summary">{item.summary}</p>
                  <div className="zhihu-result-meta">
                    <span>
                      {item.author || '作者信息未提供'}
                    </span>
                    <span>{item.content_type || '类型未提供'}</span>
                    <span>{item.vote_up_count} 赞同</span>
                    {item.edit_time && (
                      <span>{formatUnixDateTime(item.edit_time)}</span>
                    )}
                  </div>
                </Card>
              ))}
            </div>
          )}

          {referencesQuery.data?.items.length ? (
            <Card className="workspace-form-card">
              <div className="form-card-heading">
                <h2>已收藏的知乎经验视角</h2>
                <p>
                  这些是你主动保存到当前事件的公开回答，只作为其他人的经历参考，
                  不证明当前关系中的事实或对方心理。
                </p>
              </div>
              <div className="zhihu-reference-list">
                {referencesQuery.data.items.map((ref) => (
                  <div key={ref.id} className="zhihu-reference-item">
                    <div>
                      <a
                        href={ref.url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {ref.title}
                      </a>
                      <p>
                        {ref.author || '作者信息未提供'} ·{' '}
                        {ref.content_type || '类型未提供'}
                      </p>
                    </div>
                    <Button
                      size="small"
                      danger
                      onClick={() => deleteRefMutation.mutate(ref.id)}
                    >
                      移除
                    </Button>
                  </div>
                ))}
              </div>
            </Card>
          ) : null}
        </>
      ) : (
        <Card className="workspace-form-card">
          <Empty description="还没有搜索记录。输入公开主题词并确认脱敏后开始。" />
        </Card>
      )}
    </WorkspaceShell>
  );
}
