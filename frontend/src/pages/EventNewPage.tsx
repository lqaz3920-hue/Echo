import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Alert, Button, Card, Tag } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { createEvent, createGuidedDemo } from '../api/client';
import type { EventPayload } from '../api/types';
import EventForm from '../components/EventForm';
import WorkspaceShell from '../components/WorkspaceShell';

export default function EventNewPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const isDemo = searchParams.get('demo') === '1';
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (payload: EventPayload) => isDemo ? createGuidedDemo(payload) : createEvent(payload),
    onSuccess: (event) => {
      void queryClient.invalidateQueries({ queryKey: ['events'] });
      navigate(`/events/${event.id}`);
    },
  });

  return (
    <WorkspaceShell>
      <div className="workspace-back-row">
        <Link to="/">
          <Button type="text" icon={<ArrowLeftOutlined />}>
            返回首页
          </Button>
        </Link>
        <Tag className="stage-tag">{isDemo ? '评委完整演示' : '事件胶囊'}</Tag>
      </div>

      <div className="workspace-heading">
        <span className="section-kicker">回看一件事</span>
        <h1>先为这件事留一个位置。</h1>
        <p>
          不需要一次写完整，也不用先判断谁对谁错。先把事件名称、回看目的和此刻感受放下来。
          保存后会立即得到一张由固定规则生成的回望卡。
        </p>
      </div>

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message={isDemo ? '点击任一备选文字即可填入' : '这是匿名会话'}
        description={isDemo
          ? '这是一段虚构的朋友见面经历。可以逐项填入或一键填入空白项，再点保存开启演示。'
          : '记录与当前浏览器绑定。请使用虚构数据测试，避免输入真实姓名、联系方式或其他敏感信息。'}
      />

      {mutation.isError && (
        <Alert
          className="workspace-alert"
          type="error"
          showIcon
          message="保存失败"
          description={
            mutation.error instanceof Error
              ? mutation.error.message
              : '请稍后重试。'
          }
        />
      )}

      <Card className="workspace-form-card">
        <EventForm
          demo={isDemo}
          submitLabel="保存并生成回望卡"
          loading={mutation.isPending}
          onSubmit={(values) => mutation.mutate(values)}
        />
      </Card>

      <p className="workspace-fineprint">
        保存后仍可编辑或删除。当前不会调用真实模型；回望卡会明确标注为“规则生成 · 非 AI 分析”。
      </p>
    </WorkspaceShell>
  );
}
