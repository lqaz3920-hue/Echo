import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import DemoJourney from './DemoJourney';

export default function WorkspaceShell({
  children,
  demoEventId,
}: {
  children: ReactNode;
  demoEventId?: string;
}) {
  return (
    <div className="workspace-shell">
      <header className="workspace-header">
        <Link className="brand" to="/">
          <span className="brand-mark">未</span>
          <span className="brand-copy">
            <strong>未完待续</strong>
            <small>在关系里，看见自己</small>
          </span>
        </Link>
        <nav className="workspace-nav" aria-label="事件导航">
          <Link to="/events">我的事件</Link>
          <Link className="workspace-nav-primary" to="/events/new">
            新建事件
          </Link>
        </nav>
      </header>

      <main className="workspace-main">
        {demoEventId && <DemoJourney eventId={demoEventId} />}
        {children}
      </main>

      <footer className="workspace-footer">
        <div className="workspace-footer-row">
          <span className="workspace-footer-tag">匿名会话 · 仅当前浏览器</span>
          <span>演示环境 · 虚构数据测试</span>
        </div>
        <p>
          当前版本为演示环境，仅用于虚构数据测试。清除浏览器数据、使用无痕窗口或更换设备后，
          暂时可能无法找回记录。请不要输入真实姓名、联系方式或其他敏感信息。
        </p>
      </footer>
    </div>
  );
}
