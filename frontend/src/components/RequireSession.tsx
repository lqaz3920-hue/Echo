import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Button, Result, Spin } from 'antd';
import { ensureSession } from '../api/client';

export default function RequireSession({ children }: { children: ReactNode }) {
  const sessionQuery = useQuery({
    queryKey: ['session'],
    queryFn: ensureSession,
    staleTime: 5 * 60_000,
    retry: 1,
  });

  if (sessionQuery.isPending) {
    return (
      <div className="page-loading" aria-busy="true" aria-live="polite">
        <Spin size="large" />
        <p>正在建立匿名会话…</p>
        <span>不需要登录；会话只保存在当前浏览器中。</span>
      </div>
    );
  }

  if (sessionQuery.isError) {
    return (
      <div className="page-result">
        <Result
          status="warning"
          title="暂时无法建立匿名会话"
          subTitle={
            sessionQuery.error instanceof Error
              ? sessionQuery.error.message
              : '请确认后端已启动并完成数据库迁移。'
          }
          extra={
            <div className="result-actions">
              <Button
                type="primary"
                onClick={() => {
                  void sessionQuery.refetch();
                }}
              >
                重试
              </Button>
              <Link to="/">
                <Button>返回首页</Button>
              </Link>
            </div>
          }
        />
      </div>
    );
  }

  return <>{children}</>;
}
