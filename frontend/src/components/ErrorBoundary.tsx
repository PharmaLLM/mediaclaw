import { Component, ErrorInfo, ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[ErrorBoundary]', error, info.componentStack);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;

      return (
        <div className="flex flex-col items-center justify-center min-h-[50vh] text-slate-500 gap-4">
          <AlertTriangle size={48} className="text-alert-500" />
          <div className="text-center">
            <p className="text-lg font-medium text-slate-700">页面发生错误</p>
            <p className="text-sm mt-1 text-slate-400 max-w-md">{this.state.error?.message || '未知错误'}</p>
          </div>
          <button
            onClick={this.handleReset}
            className="px-4 py-2 rounded-lg bg-medical-600 hover:bg-medical-500 text-white text-sm flex items-center gap-2 transition-colors shadow-sm"
          >
            <RefreshCw size={14} /> 重新加载
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
