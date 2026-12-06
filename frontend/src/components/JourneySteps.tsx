import { Link } from 'react-router-dom';
import { Tag } from 'antd';
import { CheckOutlined } from '@ant-design/icons';

export type JourneyStepKey =
  | 'self'
  | 'angles'
  | 'invite'
  | 'compare'
  | 'harvest';

export type JourneyStatus = 'done' | 'active' | 'todo';

export const JOURNEY_STEPS: Array<{
  key: JourneyStepKey;
  index: string;
  title: string;
  description: string;
  optional: boolean;
}> = [
  {
    key: 'self',
    index: '1',
    title: '先看看自己',
    description: '讲述一件事，整理事实、推测、期待和未知。',
    optional: false,
  },
  {
    key: 'angles',
    index: '2',
    title: '换几个角度',
    description: '看看可能解释，练习准备说的话，按需参考他人的经历。',
    optional: false,
  },
  {
    key: 'invite',
    index: '3',
    title: '如果愿意，邀请对方',
    description: '邀请对方独立填写，再分别决定分享什么。',
    optional: true,
  },
  {
    key: 'compare',
    index: '4',
    title: '看见两个版本',
    description: '核对双方明确分享的内容，重新看看自己原来的理解。',
    optional: true,
  },
  {
    key: 'harvest',
    index: '5',
    title: '留给自己的收获',
    description: '整理并主动保存经验卡，自己决定是否长期观察。',
    optional: false,
  },
];

export function journeyStep(key: JourneyStepKey) {
  return JOURNEY_STEPS.find((step) => step.key === key) ?? JOURNEY_STEPS[0];
}

export function JourneyTag({ step }: { step: JourneyStepKey }) {
  const item = journeyStep(step);
  return (
    <Tag className="stage-tag">
      第 {item.index} 步 · {item.title}
      {item.optional ? ' · 可选' : ''}
    </Tag>
  );
}

export function JourneySteps({
  eventId,
  current,
  statuses,
  compact = false,
}: {
  eventId?: string;
  current?: JourneyStepKey;
  statuses?: Partial<Record<JourneyStepKey, JourneyStatus>>;
  compact?: boolean;
}) {
  return (
    <ol className={`journey-list ${compact ? 'journey-list-compact' : ''}`}>
      {JOURNEY_STEPS.map((step) => {
        const status =
          statuses?.[step.key] ??
          (current === step.key ? 'active' : 'todo');
        const href =
          eventId && step.key !== 'harvest'
            ? step.key === 'self'
              ? `/events/${eventId}/review`
              : step.key === 'angles'
                ? `/events/${eventId}/worlds`
                : step.key === 'invite'
                  ? `/events/${eventId}/invite`
                  : `/events/${eventId}/diff`
            : eventId && step.key === 'harvest'
              ? `/events/${eventId}/card`
              : null;
        const body = (
          <>
            <span className="journey-index">
              {status === 'done' ? <CheckOutlined /> : step.index}
            </span>
            <span className="journey-copy">
              <strong>
                {step.title}
                {step.optional && <em>可选</em>}
              </strong>
              {!compact && <small>{step.description}</small>}
            </span>
            {status === 'active' && <span className="journey-current">当前</span>}
          </>
        );
        return (
          <li
            key={step.key}
            className={`journey-step journey-${status}`}
            aria-current={status === 'active' ? 'step' : undefined}
          >
            {href ? (
              <Link to={href} className="journey-link">
                {body}
              </Link>
            ) : (
              <div className="journey-link">{body}</div>
            )}
          </li>
        );
      })}
    </ol>
  );
}
