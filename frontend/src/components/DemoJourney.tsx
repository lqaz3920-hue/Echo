import { NavLink } from 'react-router-dom';

export default function DemoJourney({ eventId }: { eventId: string }) {
  const event = `/events/${eventId}`;
  const steps = [
    [`${event}/review`, '单人整理'],
    [`${event}/worlds`, '可能世界'],
    [`${event}/rehearse`, '表达练习'],
    [`${event}/invite`, '邀请'],
    [`${event}/together`, '双人回看'],
    [`${event}/diff`, '双版本对照'],
    [`${event}/zhihu`, '知乎参考'],
    [`${event}/card`, '经验卡'],
    ['/insights?demo=1', '长期观察'],
  ];

  return (
    <nav className="demo-journey" aria-label="评委完整演示">
      <p><strong>评委完整演示</strong> · 点击输入框旁的示例即可填入，保存和分享由你确认。</p>
      <ul>
        {steps.map(([path, label]) => (
          <li key={path}><NavLink to={path}>{label}</NavLink></li>
        ))}
      </ul>
    </nav>
  );
}
