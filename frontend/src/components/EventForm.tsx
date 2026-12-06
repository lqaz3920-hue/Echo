import { Button, Form, Input, Select } from 'antd';
import type { EventPayload } from '../api/types';
import { demoEvent } from '../demo/examples';
import DemoSuggestion from './DemoSuggestion';

export type EventFormValues = {
  title: string;
  purpose: string;
  feeling: string;
  relationship_type?: string | null;
};

type Props = {
  initialValues?: Partial<EventFormValues>;
  submitLabel: string;
  onSubmit: (values: EventPayload) => void;
  loading?: boolean;
  onCancel?: () => void;
  demo?: boolean;
};

const relationshipOptions = [
  { value: '恋爱关系', label: '恋爱关系' },
  { value: '友情', label: '友情' },
  { value: '亲情', label: '亲情' },
  { value: '同事/同学', label: '同事 / 同学' },
  { value: '其他', label: '其他' },
];

export default function EventForm({
  initialValues,
  submitLabel,
  onSubmit,
  loading = false,
  onCancel,
  demo = false,
}: Props) {
  const [form] = Form.useForm<EventFormValues>();

  function suggestion(field: keyof typeof demoEvent, hint: string) {
    return demo
      ? <DemoSuggestion value={demoEvent[field]} onApply={(value) => form.setFieldValue(field, value)} />
      : hint;
  }

  return (
    <Form<EventFormValues>
      form={form}
      layout="vertical"
      requiredMark="optional"
      initialValues={{
        title: initialValues?.title ?? '',
        purpose: initialValues?.purpose ?? '',
        feeling: initialValues?.feeling ?? '',
        relationship_type: initialValues?.relationship_type ?? undefined,
      }}
      onFinish={(values) => {
        onSubmit({
          title: values.title,
          purpose: values.purpose,
          feeling: values.feeling,
          relationship_type: values.relationship_type ?? null,
        });
      }}
    >
      {demo && (
        <div className="demo-form-actions">
          <Button
            onClick={() => {
              for (const field of Object.keys(demoEvent) as (keyof typeof demoEvent)[]) {
                if (!form.getFieldValue(field)?.trim()) form.setFieldValue(field, demoEvent[field]);
              }
            }}
          >
            一键填入空白项
          </Button>
        </div>
      )}
      <Form.Item
        name="title"
        label="事件名称"
        rules={[
          { required: true, whitespace: true, message: '请写一个简短的事件名称' },
          { max: 120, message: '最多 120 个字' },
        ]}
        extra={suggestion('title', '用一句话标记这次回看，例如「约好周末见面，对方临时取消」。')}
      >
        <Input
          placeholder="例如：约好周末见面，对方临时取消"
          maxLength={120}
          showCount
          size="large"
          autoComplete="off"
        />
      </Form.Item>

      <Form.Item
        name="purpose"
        label="回看目的"
        rules={[
          {
            required: true,
            whitespace: true,
            message: '请写下你希望通过这次回看理解什么',
          },
          { max: 2000, message: '最多 2000 个字' },
        ]}
        extra={suggestion('purpose', '这是你此刻想理解的部分。')}
      >
        <Input.TextArea
          placeholder="例如：想理解自己的失落，也想练习怎么表达，而不是急着得出结论。"
          rows={4}
          maxLength={2000}
          showCount
        />
      </Form.Item>

      <Form.Item
        name="feeling"
        label="当前感受"
        rules={[
          {
            required: true,
            whitespace: true,
            message: '请写下此刻能辨认的感受',
          },
          { max: 2000, message: '最多 2000 个字' },
        ]}
        extra={suggestion('feeling', '可以包含情绪、身体感受，或暂时说不清的部分。')}
      >
        <Input.TextArea
          placeholder="例如：失落、有点生气，也有点不敢再约。"
          rows={3}
          maxLength={2000}
          showCount
        />
      </Form.Item>

      <Form.Item
        name="relationship_type"
        label="关系类型（可选）"
        extra={suggestion('relationship_type', '用于标记关系类型。')}
      >
        <Select
          allowClear
          placeholder="可以选择，也可以不填"
          options={relationshipOptions}
        />
      </Form.Item>

      <div className="form-actions">
        <Button
          type="primary"
          htmlType="submit"
          size="large"
          loading={loading}
        >
          {submitLabel}
        </Button>
        {onCancel && (
          <Button size="large" onClick={onCancel} disabled={loading}>
            取消
          </Button>
        )}
      </div>
    </Form>
  );
}
