import { Wifi, WifiOff, Bell } from 'lucide-react';
import { useAppStore } from '../../store';
import NotificationPanel from './NotificationPanel';

export default function Header() {
  const { wsConnected, badges, showNotifications, setShowNotifications } = useAppStore();

  const handleToggle = () => {
    setShowNotifications(!showNotifications);
  };

  return (
    <header className="h-16 bg-white/90 backdrop-blur-xl border-b border-slate-200/60 shadow-medical flex items-center justify-between px-5 md:px-6 sticky top-0 z-40">
      <div className="flex items-center gap-3">
        <div className={`flex items-center gap-2 bg-slate-50 border border-slate-100 rounded-lg px-2 py-1`}>
          {wsConnected ? (
            <>
              <Wifi size={14} className="text-health-500" />
              <span className="text-xs text-slate-600 hidden md:inline">已连接</span>
            </>
          ) : (
            <>
              <WifiOff size={14} className="text-slate-400" />
              <span className="text-xs text-slate-400 hidden md:inline">离线</span>
            </>
          )}
        </div>
      </div>

      <div className="flex items-center gap-3 relative">
        <button
          onClick={handleToggle}
          className="relative p-2 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-800 transition-all duration-200"
        >
          <Bell size={20} />
          {badges.notifications > 0 && (
            <span className="absolute top-0 right-0 w-4 h-4 bg-alert-500 text-white text-[9px] font-bold rounded-full flex items-center justify-center shadow-sm">
              {badges.notifications > 9 ? '9+' : badges.notifications}
            </span>
          )}
        </button>
        <NotificationPanel />
      </div>
    </header>
  );
}
