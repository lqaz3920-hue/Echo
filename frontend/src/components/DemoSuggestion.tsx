export default function DemoSuggestion({
  value,
  onApply,
  disabled,
}: {
  value: string;
  onApply: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      className="demo-suggestion"
      disabled={disabled}
      onClick={() => onApply(value)}
    >
      <span className="demo-suggestion-action">填入示例</span>
      <span>{value}</span>
    </button>
  );
}
