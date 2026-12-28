export const CHANNEL_COLORS: Record<string, { bg: string; text: string; light: string; gradient: string }> = {
  douyin: { bg: '#3B82F6', text: 'text-blue-600', light: 'bg-blue-50', gradient: 'from-blue-500 to-blue-600' },
  xiaohongshu: { bg: '#EF4444', text: 'text-red-600', light: 'bg-red-50', gradient: 'from-red-500 to-red-600' },
  wechat: { bg: '#10B981', text: 'text-emerald-600', light: 'bg-emerald-50', gradient: 'from-emerald-500 to-emerald-600' },
  video_account: { bg: '#8B5CF6', text: 'text-violet-600', light: 'bg-violet-50', gradient: 'from-violet-500 to-violet-600' },
};

export const CHANNEL_LABELS: Record<string, string> = {
  douyin: '抖音',
  xiaohongshu: '小红书',
  wechat: '微信',
  video_account: '视频号',
};
