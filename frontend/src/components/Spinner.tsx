interface SpinnerProps {
  size?: number;
  className?: string;
}

export default function Spinner({ size = 16, className = '' }: SpinnerProps) {
  return (
    <div
      className={`border-2 border-current/30 border-t-current rounded-full animate-spin ${className}`}
      style={{ width: size, height: size }}
    />
  );
}
