import { useEffect, useState } from 'react';
import { Alert, Button, Checkbox, Modal } from 'antd';
import type { MetaResponse } from '../api/types';

type Props = {
  open: boolean;
  title: string;
  preview: string;
  provider: MetaResponse['llm'] | undefined;
  warning?: string | null;
  error?: string | null;
  loading?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
};

export default function LlmConsentModal({
  open,
  title,
  preview,
  provider,
  warning,
  error,
  loading = false,
  onCancel,
  onConfirm,
}: Props) {
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    if (!open) setChecked(false);
  }, [open]);

  const isMock = provider?.mode !== 'real';
  const ready = Boolean(provider && (isMock || provider.configured));

  return (
    <Modal
      open={open}
      title={title}
      onCancel={onCancel}
      centered
      width={640}
      footer={[
        <Button key="cancel" onClick={onCancel}>
          取消
        </Button>,
        <Button
          key="confirm"
          type="primary"
          loading={loading}
          disabled={!checked || !ready}
          onClick={onConfirm}
        >
          同意并生成
        </Button>,
      ]}
    >
      <div className="modal-body consent-modal">
        {!provider ? (
          <Alert
            type="warning"
            showIcon
            message="模型配置暂不可用"
            description="请确认后端 /api/v1/meta 可访问后重试。"
          />
        ) : isMock ? (
          <Alert
            type="info"
            showIcon
            message="Mock 演示模式"
            description="本次不会把内容发送给第三方模型；结果会明确标注为“Mock 生成，非真实模型”。"
          />
        ) : (
          <Alert
            type={provider.configured ? 'warning' : 'error'}
            showIcon
            message={
              provider.configured ? '将发送给第三方模型服务' : '模型尚未配置'
            }
            description={
              provider.configured
                ? `将发送给 ${provider.provider} / ${provider.model}，仅用于本次生成。不会发送你的身份信息。`
                : '服务端缺少模型 API Key，无法生成。请先配置或切回 Mock。'
            }
          />
        )}

        {warning && (
          <Alert
            type="warning"
            showIcon
            message="这会替换已有结果"
            description={warning}
          />
        )}

        {error && (
          <Alert
            type="error"
            showIcon
            message="生成失败"
            description={error}
          />
        )}

        <h4>将要发送的内容</h4>
        <div className="consent-preview">{preview}</div>

        <Checkbox
          checked={checked}
          onChange={(event) => setChecked(event.target.checked)}
          disabled={!ready}
        >
          我理解并同意上述处理范围
          {isMock ? '；本次为 Mock，不发送第三方。' : '；文本会发送给所配置的模型服务。'}
        </Checkbox>
      </div>
    </Modal>
  );
}
