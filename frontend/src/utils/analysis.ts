import type { AnalysisResponse, AnalysisCategory } from '../api/types';

const LABELS: Record<AnalysisCategory, string> = {
  fact: '用户所述的事实',
  inference: '用户的推测',
  expectation: '用户的期待',
  unknown: '用户标记的未知',
};

export function formatAnalysisPreview(
  analysis: AnalysisResponse | undefined,
): string {
  if (!analysis?.run || analysis.items.length === 0) {
    return '（尚未保留四类整理）';
  }
  const groups = (Object.keys(LABELS) as AnalysisCategory[])
    .map((category) => {
      const items = analysis.items.filter((item) => item.category === category);
      if (items.length === 0) return '';
      return [
        `【${LABELS[category]}】`,
        ...items.map((item) => `- ${item.text}`),
      ].join('\n');
    })
    .filter(Boolean);
  return [
    '以下“事实”是你当前保留的陈述，不是经过系统独立核实的客观真相。',
    ...groups,
  ].join('\n\n');
}
