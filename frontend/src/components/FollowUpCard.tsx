import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { App as AntApp, Button, Card, Collapse, Input, Space, Tag } from 'antd';
import { MessageOutlined } from '@ant-design/icons';
import { deleteFollowUp, getFollowUp, saveFollowUp } from '../api/client';
import type { Communicated, GotNewInfo, Helpfulness } from '../api/types';

type Props = {
  eventId: string;
};

const COMMUNICATED: { key: Communicated; label: string }[] = [
  { key: 'yes', label: '已经聊过了' },
  { key: 'no', label: '还没有聊' },
  { key: 'planned', label: '打算找时间聊' },
];

const NEW_INFO: { key: GotNewInfo; label: string }[] = [
  { key: 'yes', label: '知道了新信息' },
  { key: 'no', label: '没有新信息' },
  { key: 'unclear', label: '还不太确定' },
];

const HELPFUL: { key: Helpfulness; label: string }[] = [
  { key: 'helpful', label: '对这次有帮助' },
  { key: 'neutral', label: '说不上来' },
  { key: 'not_helpful', label: '这次没帮上' },
];

/**
 * 沟通后反馈：完全可选、可折叠、可删除。
 *
 * 刻意不做的事：
 * - 不判断关系有没有变好；
 * - 不把“没聊”“没帮上”当作失败；
 * - 不根据一次反馈生成任何结论。
 */
export default function FollowUpCard({ eventId }: Props) {
  const { message } = AntApp.useApp();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [communicated, setCommunicated] = useState<Communicated>('planned');
  const [gotNewInfo, setGotNewInfo] = useState<GotNewInfo>('unclear');
  const [helpfulness, setHelpfulness] = useState<Helpfulness>('neutral');
  const [note, setNote] = useState('');

  const feedbackQuery = useQuery({
    queryKey: ['follow-up', eventId],
    queryFn: () => getFollowUp(eventId),
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      saveFollowUp(eventId, {
        communicated,
        got_new_info: gotNewInfo,
        helpfulness,
        feeling_note: note,
      }),
    onSuccess: () => {
      message.success('已记下。这些只有你能看到。');
      void queryClient.invalidateQueries({ queryKey: ['follow-up', eventId] });
    },
    onError: (error) =>
      message.error(error instanceof Error ? error.message : '保存失败，请重试。'),
  });

  const deleteMutation = useMutation({
    mutationFn: () => deleteFollowUp(eventId),
    onSuccess: () => {
      message.success('这条反馈已删除。');
      setNote('');
      void queryClient.invalidateQueries({ queryKey: ['follow-up', eventId] });
    },
  });

  const saved = feedbackQuery.data ?? null;

  return (
    <Card className="detail-card">
      <div className="form-card-heading">
        <Space size={8} wrap>
          <MessageOutlined />
          <h2 style={{ margin: 0 }}>后来怎么样了？</h2>
          <Tag>可选 · 随时可删</Tag>
        </Space>
        <p>
          如果你们后来聊过，可以在这里留一句。没有聊、还没准备好，也完全可以跳过。
          这里不评价关系有没有变好，也不要求任何结果。
        </p>
      </div>

      {saved && (
        <div className="follow-up-saved">
          <Space wrap size={6}>
            <Tag color="blue">{saved.communicated_label}</Tag>
            <Tag color="blue">{saved.got_new_info_label}</Tag>
            <Tag color={saved.helpfulness === 'helpful' ? 'green' : 'default'}>
              {saved.helpfulness_label}
            </Tag>
          </Space>
          {saved.feeling_note && (
            <p className="preserve-lines muted-text">{saved.feeling_note}</p>
          )}
          <Space wrap>
            <Button size="small" onClick={() => setOpen(true)}>
              修改
            </Button>
            <Button
              size="small"
              danger
              loading={deleteMutation.isPending}
              onClick={() => deleteMutation.mutate()}
            >
              删除这条反馈
            </Button>
          </Space>
        </div>
      )}

      {!saved && (
        <Collapse
          ghost
          activeKey={open ? ['form'] : []}
          onChange={(keys) =>
            setOpen(Array.isArray(keys) ? keys.includes('form') : keys === 'form')
          }
          items={[
            {
              key: 'form',
              label: open ? '收起' : '留一条反馈（可选）',
              children: (
                <div className="follow-up-form">
                  <div className="follow-up-row">
                    <span className="follow-up-label">你们聊过了吗</span>
                    <Space wrap size={6}>
                      {COMMUNICATED.map((item) => (
                        <Button
                          key={item.key}
                          size="small"
                          type={communicated === item.key ? 'primary' : 'default'}
                          onClick={() => setCommunicated(item.key)}
                        >
                          {item.label}
                        </Button>
                      ))}
                    </Space>
                  </div>

                  <div className="follow-up-row">
                    <span className="follow-up-label">有没有新信息</span>
                    <Space wrap size={6}>
                      {NEW_INFO.map((item) => (
                        <Button
                          key={item.key}
                          size="small"
                          type={gotNewInfo === item.key ? 'primary' : 'default'}
                          onClick={() => setGotNewInfo(item.key)}
                        >
                          {item.label}
                        </Button>
                      ))}
                    </Space>
                  </div>

                  <div className="follow-up-row">
                    <span className="follow-up-label">这次对你有帮助吗</span>
                    <Space wrap size={6}>
                      {HELPFUL.map((item) => (
                        <Button
                          key={item.key}
                          size="small"
                          type={helpfulness === item.key ? 'primary' : 'default'}
                          onClick={() => setHelpfulness(item.key)}
                        >
                          {item.label}
                        </Button>
                      ))}
                    </Space>
                  </div>

                  <Input.TextArea
                    aria-label="补充说明"
                    placeholder="想补一句吗？可以留空。"
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    maxLength={500}
                    autoSize={{ minRows: 2, maxRows: 4 }}
                  />

                  <Space>
                    <Button
                      type="primary"
                      loading={saveMutation.isPending}
                      onClick={() => saveMutation.mutate()}
                    >
                      保存反馈
                    </Button>
                    <span className="muted-text">只有你能看到，不会分享给对方。</span>
                  </Space>
                </div>
              ),
            },
          ]}
        />
      )}
    </Card>
  );
}