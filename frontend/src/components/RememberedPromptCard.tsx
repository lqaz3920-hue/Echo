import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, App as AntApp, Button, Card, Input, Space, Tag } from 'antd';
import { BulbOutlined } from '@ant-design/icons';
import {
  answerRememberedPrompt,
  listRememberedAnswers,
  listRememberedPrompts,
} from '../api/client';
import type { RememberDecision } from '../api/types';

type Props = {
  eventId: string;
};

const DECISIONS: { key: RememberDecision; label: string }[] = [
  { key: 'similar', label: '这次也相似' },
  { key: 'different', label: '这次不一样' },
  { key: 'unsure', label: '先不确定' },
  { key: 'muted', label: '不要再使用这条记忆' },
];

/**
 * 跨事件提示：把用户确认过的长期观察，在新事件里重新提一次。
 *
 * 设计约束（与后端一致）：
 * - 只来自用户自己保存、勾选长期观察、并已确认的观察；
 * - 每条都列出可点开的来源经验卡；
 * - 措辞是可被否定的问题，不是结论；
 * - 用户可以选“这次不一样”或让它永远不再出现。
 */
export default function RememberedPromptCard({ eventId }: Props) {
  const { message } = AntApp.useApp();
  const queryClient = useQueryClient();
  const [note, setNote] = useState('');

  const promptsQuery = useQuery({
    queryKey: ['remembered-prompts', eventId],
    queryFn: () => listRememberedPrompts(eventId),
  });
  const answersQuery = useQuery({
    queryKey: ['remembered-answers', eventId],
    queryFn: () => listRememberedAnswers(eventId),
  });

  const answerMutation = useMutation({
    mutationFn: ({
      observationId,
      decision,
    }: {
      observationId: string;
      decision: RememberDecision;
    }) => answerRememberedPrompt(eventId, observationId, decision, note),
    onSuccess: (data) => {
      setNote('');
      message.success(
        data.decision === 'muted'
          ? '这条观察不会再出现在新经历里。'
          : `已记下：${data.decision_label}`,
      );
      void queryClient.invalidateQueries({
        queryKey: ['remembered-prompts', eventId],
      });
      void queryClient.invalidateQueries({
        queryKey: ['remembered-answers', eventId],
      });
    },
    onError: (error) =>
      message.error(error instanceof Error ? error.message : '保存失败，请重试。'),
  });

  if (promptsQuery.isError) {
    return (
      <Alert
        className="workspace-alert"
        type="warning"
        showIcon
        message="暂时无法读取之前的经验"
        description={
          promptsQuery.error instanceof Error
            ? promptsQuery.error.message
            : '不影响你继续整理这件事。'
        }
      />
    );
  }

  const prompts = promptsQuery.data?.items ?? [];
  const answers = answersQuery.data ?? [];
  // 一次经历只问一个问题：已回答过就不再显示新问题。
  const activePrompt = answers.length > 0 ? undefined : prompts[0];

  // 没有任何可提示内容，也没有历史回答时，保持安静：不打扰用户。
  if (prompts.length === 0 && answers.length === 0) {
    return null;
  }

  return (
    <Card className="workspace-form-card remembered-card">
      <div className="form-card-heading">
        <Space size={8} wrap>
          <BulbOutlined />
          <h2 style={{ margin: 0 }}>来自你之前经历的一句话</h2>
          <Tag>规则提示 · 非 AI 判断</Tag>
        </Space>
        <p>
          这是把你自己确认过的经验再提一次，帮你回想。它不代表这次情况相同，
          也不说明对方的想法。
        </p>
      </div>

      {!activePrompt && answers.length > 0 && (
        <Alert
          type="success"
          showIcon
          message="这次已经回答过了"
          description="你的判断只保存在这里，不会分享给对方。"
        />
      )}

      {activePrompt && (
        <div className="remembered-prompt">
          <p className="remembered-question">{activePrompt.prompt}</p>
          <p className="muted-text">{activePrompt.caveat}</p>

          <div className="remembered-sources">
            <span>来自你的经验卡：</span>
            {activePrompt.source_cards.map((card) => (
              <Link key={card.id} to={`/events/${card.event_id}/card`}>
                {card.title}
              </Link>
            ))}
          </div>

          <Input.TextArea
            aria-label="对这条提示的补充说明"
            placeholder="想补充一句吗？可以留空。"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            maxLength={500}
            autoSize={{ minRows: 2, maxRows: 4 }}
            style={{ marginBottom: 12 }}
          />

          <Space wrap>
            {DECISIONS.map((item) => (
              <Button
                key={item.key}
                type={item.key === 'similar' ? 'primary' : 'default'}
                danger={item.key === 'muted'}
                loading={answerMutation.isPending}
                onClick={() =>
                  answerMutation.mutate({
                    observationId: activePrompt.observation_id,
                    decision: item.key,
                  })
                }
              >
                {item.label}
              </Button>
            ))}
          </Space>
        </div>
      )}

      {answers.length > 0 && (
        <div className="remembered-history">
          <span className="muted-text">
            这件事里你已经做过的判断（只有你能看到）：
          </span>
          {answers.map((answer) => (
            <Tag key={answer.id} color="blue">
              {answer.theme_label} · {answer.decision_label}
            </Tag>
          ))}
        </div>
      )}

      <Alert
        className="workspace-alert"
        type="info"
        showIcon
        message="这些提示从哪里来"
        description="只有你主动保存、勾选“允许长期观察”、并在「我的关系经验」里确认过的观察才会出现在这里。删除经验卡或取消授权后，相关提示会立即消失。"
      />
    </Card>
  );
}