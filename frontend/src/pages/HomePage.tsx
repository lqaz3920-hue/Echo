import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  Alert,
  App as AntApp,
  Badge,
  Button,
  Card,
  Col,
  Modal,
  Row,
  Space,
  Tag,
} from 'antd';
import {
  ArrowRightOutlined,
  BookOutlined,
  EditOutlined,
  HeartOutlined,
  InfoCircleOutlined,
  LockOutlined,
  SafetyCertificateOutlined,
  StopOutlined,
  TeamOutlined,
} from '@ant-design/icons';
import { fetchHealth, fetchMeta, seedDemo } from '../api/client';
import { JourneySteps } from '../components/JourneySteps';

type Entry = {
  key: 'single' | 'shared' | 'insights';
  index: string;
  title: string;
  description: string;
  note: string;
  action: string;
  icon: ReactNode;
  tone: string;
};

const entries: Entry[] = [
  {
    key: 'single',
    index: '01',
    title: '回看一件事',
    description:
      '把一次误解、失望、疏远或告别，慢慢拆成事实、推测、期待和未知。先不急着得出结论。',
    note: '不需要对方参与，单人即可完成',
    action: '开始单人整理',
    icon: <EditOutlined />,
    tone: 'entry-single',
  },
  {
    key: 'shared',
    index: '02',
    title: '共同回看',
    description:
      '双方先独立讲述同一件事，各自确认可分享的范围，再一起查看信息差和理解分岔点。',
    note: '对方可以拒绝、暂停或退出',
    action: '了解共同回看',
    icon: <TeamOutlined />,
    tone: 'entry-shared',
  },
  {
    key: 'insights',
    index: '03',
    title: '我的关系经验',
    description:
      '事件结束后，把真正对自己有帮助的发现保存成经验卡。只有你主动确认，才会长期保留。',
    note: '只基于你确认过的经验卡',
    action: '查看我的经验',
    icon: <BookOutlined />,
    tone: 'entry-insights',
  },
];

const exampleItems = [
  {
    label: '事实',
    tone: 'fact',
    text: '周五晚上，对方发消息说“临时有事”，取消了周六下午的见面。这是我在聊天记录里能确认的内容。',
  },
  {
    label: '推测',
    tone: 'inference',
    text: '“对方不在意这次见面”，或者“对方只是最近太忙”。这两种解释都只是我的猜测。',
  },
  {
    label: '期待',
    tone: 'expectation',
    text: '我希望对方能提前一点说，也希望我们可以改约一个具体时间，而不是让这件事悬着。',
  },
  {
    label: '未知',
    tone: 'unknown',
    text: '对方当天发生了什么、取消时怎么想、之后是否还想见面，我都还不知道。',
  },
];

function modeTag(mode: string | undefined, kind: 'llm' | 'zhihu') {
  if (mode === 'real') {
    return {
      color: 'green',
      label: kind === 'llm' ? 'AI：真实接口' : '知乎：真实接口',
    };
  }
  if (mode === 'mock') {
    return {
      color: 'gold',
      label:
        kind === 'llm'
          ? 'AI：Mock（非真实模型）'
          : '知乎：Mock（非真实内容）',
    };
  }
  return {
    color: 'default',
    label: kind === 'llm' ? 'AI：未配置' : '知乎：未配置',
  };
}

export default function HomePage() {
  const navigate = useNavigate();
  const { message } = AntApp.useApp();
  const [activeEntry, setActiveEntry] = useState<Entry | null>(null);
  const [privacyOpen, setPrivacyOpen] = useState(false);
  const [exampleVisible, setExampleVisible] = useState(false);

  const healthQuery = useQuery({ queryKey: ['health'], queryFn: fetchHealth });
  const metaQuery = useQuery({ queryKey: ['meta'], queryFn: fetchMeta });
  const showSeededResults = Boolean(
    metaQuery.data?.modes.demo && metaQuery.data.features.demo_seeded_results !== false,
  );

  const llmTag = modeTag(metaQuery.data?.modes.llm, 'llm');
  const zhihuTag = modeTag(metaQuery.data?.modes.zhihu, 'zhihu');

  const demoMutation = useMutation({
    mutationFn: (variant: 'candidate' | 'insufficient') => seedDemo(variant),
    onSuccess: (data) => {
      message.success(data.label);
      navigate(data.path);
    },
    onError: (error) => {
      message.error(
        error instanceof Error ? error.message : '加载虚构演示失败。',
      );
    },
  });

  const healthStatus: 'processing' | 'error' | 'success' = healthQuery.isPending
    ? 'processing'
    : healthQuery.isError
      ? 'error'
      : 'success';

  const healthText = healthQuery.isPending
    ? '正在检测后端…'
    : healthQuery.isError
      ? '后端未连接'
      : `后端已连接 · v${healthQuery.data?.version ?? ''}`;

  useEffect(() => {
    if (!exampleVisible) return;
    const frame = window.requestAnimationFrame(() => {
      document
        .getElementById('example')
        ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [exampleVisible]);

  function showExample() {
    setActiveEntry(null);
    setPrivacyOpen(false);
    if (exampleVisible) {
      document
        .getElementById('example')
        ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    setExampleVisible(true);
  }

  function retryStatus() {
    void healthQuery.refetch();
    void metaQuery.refetch();
  }

  return (
    <div className="page-shell">
      <div className="page-glow page-glow-one" aria-hidden="true" />
      <div className="page-glow page-glow-two" aria-hidden="true" />

      <header className="site-header">
        <a
          className="brand"
          href="/"
          onClick={(event) => {
            event.preventDefault();
            window.scrollTo({ top: 0, behavior: 'smooth' });
          }}
        >
          <span className="brand-mark">未</span>
          <span className="brand-copy">
            <strong>未完待续</strong>
            <small>在关系里，看见自己</small>
          </span>
        </a>
        <nav className="site-nav" aria-label="页面导航">
          <Link className="nav-link" to="/events">
            我的事件
          </Link>
          <button type="button" onClick={() => setPrivacyOpen(true)}>
            隐私与安全
          </button>
        </nav>
      </header>

      <main className="page-main">
        <section className="hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <span className="eyebrow-dot" />
              AI × 陪伴与交互 · 知乎黑客松 S3
            </div>
            <h1>
              每段关系的经历，
              <br />
              <em>都可以成为更了解自己的机会。</em>
            </h1>
            <p className="hero-lead">
              一次临时取消的约定，让你怀疑对方不想见面。看到对方愿意分享的新信息后，你会怎么理解这件事？
            </p>
            <section aria-labelledby="judge-preview-title">
              <h2 id="judge-preview-title" className="hero-preview-title">评委快速体验</h2>
              <Space wrap size={12} className="hero-actions">
                {metaQuery.data?.modes.demo !== false ? (
                  <Button type="primary" size="large" onClick={() => navigate('/events/new?demo=1')}>
                    开始完整演示
                    <ArrowRightOutlined aria-hidden="true" />
                  </Button>
                ) : (
                  <Button type="primary" size="large" onClick={() => navigate('/events/new')}>
                    回看一件事
                  </Button>
                )}
                {showSeededResults && (
                  <Button
                    size="large"
                    loading={demoMutation.isPending && demoMutation.variables === 'candidate'}
                    disabled={demoMutation.isPending && demoMutation.variables !== 'candidate'}
                    onClick={() => demoMutation.mutate('candidate')}
                  >
                    加载候选关联演示
                    <ArrowRightOutlined aria-hidden="true" />
                  </Button>
                )}
              </Space>
              <p className="hero-preview-note">
                完整演示可点击填入虚构示例。
                {showSeededResults && '也可直接加载候选关联，查看双人对照的规则提示。'}
              </p>
            </section>
            <p className="hero-note">
              <LockOutlined />
              默认私密 · 可以不邀请对方 · 随时暂停或退出
            </p>
          </div>

          <div className="hero-visual" aria-label="双版本差异界面示意">
            <div className="visual-badge">界面示意 · 虚构</div>
            <div className="visual-card visual-card-left">
              <span className="visual-label">我的记得</span>
              <p>“对方临时取消了见面。”</p>
              <span className="visual-line" />
              <span className="visual-line visual-line-short" />
            </div>
            <div className="visual-card visual-card-right">
              <span className="visual-label">对方的记得</span>
              <p>“那天家里突然有事。”</p>
              <span className="visual-line" />
              <span className="visual-line visual-line-short" />
            </div>
            <div className="visual-gap">
              <span>信息差</span>
            </div>
            <p className="visual-caption">差异不是判决，是继续理解的材料。</p>
          </div>
        </section>

        <section className="status-strip" aria-label="系统状态">
          <div className="status-left">
            <Badge status={healthStatus} text={healthText} />
            <span className="status-separator" aria-hidden="true" />
            <span className="status-stage">
              匿名会话 · 评委体验版 · 仅使用虚构数据
            </span>
          </div>
          <div className="status-right">
            <Tag color={llmTag.color}>{llmTag.label}</Tag>
            <Tag color={zhihuTag.color}>{zhihuTag.label}</Tag>
            <Button type="link" size="small" onClick={retryStatus}>
              重新检测
            </Button>
          </div>
        </section>

        <div className="local-notice">
          <InfoCircleOutlined />
          <span>
            当前为演示版本，请使用虚构数据。匿名会话只与当前浏览器绑定；清除浏览器数据或更换设备后，
            暂时可能无法找回记录。
          </span>
        </div>

        {healthQuery.isError && (
          <Alert
            className="connection-alert"
            type="warning"
            showIcon
            message="暂时连不上服务"
            description={
              <div>
                <p>
                  页面已经打开，但服务暂时没有响应。可能是网络波动或服务正在重启，
                  稍后点“重新检测”即可恢复。已经填写的步骤会保留在当前浏览器里，
                  不会因为这次失败而发送任何内容。
                </p>
                <p>
                  如果长时间无法恢复，可以先看看下方的产品说明和虚构示例，
                  或稍后再来体验完整流程。
                </p>
              </div>
            }
          />
        )}

        <section className="entries-section" id="entries">
          <div className="section-heading">
            <div>
              <span className="section-kicker">从这里开始</span>
              <h2>三种进入方式，先从你愿意的那一步开始</h2>
            </div>
            <p>单人模式永远可用，不需要对方先接受邀请。</p>
          </div>

          <Row gutter={[20, 20]}>
            {entries.map((entry) => (
              <Col xs={24} md={8} key={entry.key}>
                <Card className={`entry-card ${entry.tone}`} hoverable>
                  <div className="entry-top">
                    <span className="entry-index">{entry.index}</span>
                    <span className="entry-icon">{entry.icon}</span>
                  </div>
                  <h3>{entry.title}</h3>
                  <p>{entry.description}</p>
                  <div className="entry-note">{entry.note}</div>
                  <Button
                    type={entry.key === 'single' ? 'primary' : 'default'}
                    block
                    onClick={() => {
                      if (entry.key === 'single') {
                        navigate('/events/new');
                      } else if (entry.key === 'insights') {
                        navigate('/insights');
                      } else {
                        setActiveEntry(entry);
                      }
                    }}
                  >
                    {entry.action}
                  </Button>
                </Card>
              </Col>
            ))}
          </Row>
        </section>

        <section className="journey-section" aria-label="其他虚构演示">
          <div className="section-heading">
            <div>
              <h2>{showSeededResults ? '当分享的信息还不够' : '看看怎样区分事实和推测'}</h2>
            </div>
            {showSeededResults && <p>用另一个虚构案例，看看系统如何提示信息不足。</p>}
          </div>
          <div className="review-narrative-actions">
            {showSeededResults && (
              <Button
                loading={demoMutation.isPending && demoMutation.variables === 'insufficient'}
                disabled={demoMutation.isPending && demoMutation.variables !== 'insufficient'}
                onClick={() => demoMutation.mutate('insufficient')}
              >
                加载信息不足演示
              </Button>
            )}
            <Button onClick={showExample}>查看虚构示例</Button>
          </div>
        </section>

        <section className="journey-section" aria-label="使用流程">
          <div className="section-heading">
            <div>
              <span className="section-kicker">一段经历可以这样走</span>
              <h2>从看见自己，到留下收获</h2>
            </div>
            <p>第 3、4 步是可选的；对方不参与，也不影响你完成自己的部分。</p>
          </div>
          <JourneySteps compact />
        </section>

        <section className="principles-section" aria-label="产品原则">
          <div className="principle">
            <SafetyCertificateOutlined />
            <h3>不判对错</h3>
            <p>不因为叙述不同就判断谁在说谎，也不预测关系结果。</p>
          </div>
          <div className="principle">
            <LockOutlined />
            <h3>默认私密</h3>
            <p>个人叙述、双方差异和经验卡默认私密，分享需要逐项确认。</p>
          </div>
          <div className="principle">
            <StopOutlined />
            <h3>可以退出</h3>
            <p>你可以拒绝、暂停或撤回分享；对方也不需要给出理由。</p>
          </div>
          <div className="principle">
            <HeartOutlined />
            <h3>不要求和好</h3>
            <p>系统不自动联系、不催促对方，也不把修复关系当作目标。</p>
          </div>
        </section>

        {exampleVisible && (
          <section className="example-section" id="example">
            <div className="section-heading">
              <div>
                <span className="section-kicker">体验示例</span>
                <h2>一次没有回的消息</h2>
              </div>
              <div className="example-actions">
                <Tag color="gold">虚构示例 · 非真实用户数据</Tag>
                <Button type="text" size="small" onClick={() => setExampleVisible(false)}>
                  收起示例
                </Button>
              </div>
            </div>

            <Alert
              className="example-alert"
              type="info"
              showIcon
              message="这是产品形态和分类方式的示意，不是 AI 生成结果"
              description="示例中的人物、事件和对话均为虚构，不代表任何真实用户，也不代表对方的真实想法。"
            />

            <div className="example-event">
              <div>
                <span className="example-label">事件名称</span>
                <strong>约好周末见面，对方临时取消</strong>
              </div>
              <div>
                <span className="example-label">回看目的</span>
                <span>想理解自己的失落，也想练习怎么表达</span>
              </div>
              <div>
                <span className="example-label">当前感受</span>
                <span>失落、有点生气，也有点不敢再约</span>
              </div>
            </div>

            <Row gutter={[16, 16]}>
              {exampleItems.map((item) => (
                <Col xs={24} sm={12} key={item.label}>
                  <div className={`example-card example-${item.tone}`}>
                    <span className="example-card-label">{item.label}</span>
                    <p>{item.text}</p>
                  </div>
                </Col>
              ))}
            </Row>

            <div className="example-footer">
              <p>
                在完整流程中，这些分类会由模型生成，你可以逐条编辑或删除，并决定哪些内容可以分享。
              </p>
              <Button type="primary" onClick={() => navigate('/events/new')}>
                现在回看一件事
              </Button>
            </div>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-main">
          <div>
            <strong>未完待续</strong>
            <p>在关系里看见自己。当前为演示版本，仅使用虚构数据测试。</p>
          </div>
          <div className="footer-links">
            <button type="button" onClick={() => setPrivacyOpen(true)}>
              隐私与安全
            </button>
          </div>
        </div>
        <p className="footer-fine">
          本产品不提供心理诊断、治疗或危机干预。如你正处于紧急危险中，请优先联系当地紧急服务或可信任的人。
        </p>
      </footer>

      <Modal
        open={activeEntry !== null}
        title={activeEntry ? activeEntry.title : ''}
        onCancel={() => setActiveEntry(null)}
        footer={
          <Space>
            <Button onClick={() => setActiveEntry(null)}>知道了</Button>
            <Button type="primary" onClick={() => navigate('/events')}>
              查看我的事件
            </Button>
          </Space>
        }
        centered
      >
        <div className="modal-body">
          <Alert
            type="info"
            showIcon
            message="双人流程已开放"
            description="发起人可以在事件详情页生成邀请；对方自愿加入后，双方先独立填写，再各自选择分享范围。"
          />
          <p>
            单人模式始终可用：创建事件、写下事件经过、生成四类整理、编辑或删除分类，
            都不需要对方参与。
          </p>
          <ul>
            <li>邀请链接不会包含你的私人叙述。</li>
            <li>分享范围由双方逐项确认，修改或撤回后旧分享失效。</li>
            <li>系统不会自动联系或催促对方。</li>
            <li>任何一方都可以拒绝、暂停或退出。</li>
          </ul>
        </div>
      </Modal>

      <Modal
        open={privacyOpen}
        title="隐私与安全"
        onCancel={() => setPrivacyOpen(false)}
        footer={
          <Button type="primary" onClick={() => setPrivacyOpen(false)}>
            我知道了
          </Button>
        }
        centered
        width={640}
      >
        <div className="modal-body">
          <Alert
            type="success"
            showIcon
            message="匿名会话、单人整理、换角度、双人对照与个人经验卡"
            description="身份只来自服务端 HttpOnly 会话 Cookie，不接受前端传入 user_id。事件保存在服务端数据库中，仅与当前浏览器会话绑定。"
          />
          <h4>匿名会话的限制</h4>
          <p>
            记录只与当前浏览器中的会话 Cookie 绑定。清除浏览器数据、使用无痕窗口或更换设备后，
            暂时可能无法找回记录。当前版本没有账号找回或跨设备同步功能。
          </p>
          <h4>演示用途</h4>
          <p>
            当前版本是黑客松评委体验版，公网可访问，但仅用于虚构数据演示；
            它不是面向真实用户的正式生产服务，也没有账号体系、人工客服或数据导出。
            请不要输入真实姓名、联系方式、学校、单位或其他敏感信息。
          </p>
          <h4>默认私密</h4>
          <p>
            个人叙述、双方差异和经验卡默认仅本人可见。任何向对方或第三方发送内容的行为，都需要明确同意。
          </p>
          <h4>不诊断、不裁决</h4>
          <p>
            本产品不提供心理诊断、治疗或危机干预，不判断谁对谁错，也不声称知道对方的真实想法。
          </p>
          <h4>退出与撤回</h4>
          <p>
            你可以拒绝邀请、暂停填写、撤回分享或删除自己的内容。共享材料撤回后，双方都不再看到对应差异。
          </p>
          <h4>第三方服务</h4>
          <p>
            进行单人整理前，会展示将要发送的事件经过和模型服务，并记录你的同意。
            Mock 模式不会发送到第三方；真实模型模式只发送事件经过，不发送事件名称、目的、感受、关系类型或身份信息。
            知乎搜索接入后也会遵循同样的同意流程。
          </p>
          <h4>安全提示</h4>
          <p>
            如果这段关系存在威胁、跟踪、胁迫或暴力，建议优先考虑自身安全，联系可信任的人或当地紧急服务，并且可以不使用双人流程。
          </p>
        </div>
      </Modal>
    </div>
  );
}
