import React, { useEffect, useRef } from 'react';
import {
  Bell,
  BellOff,
  RefreshCw,
  Search,
  Settings2,
  Volume2,
  VolumeX,
  Mail,
  X,
} from 'lucide-react';

interface HeaderProps {
  currentView: 'jobs' | 'outreach';
  onViewChange: (v: 'jobs' | 'outreach') => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  connectionState: 'live' | 'reconnecting' | 'offline';
  sourcesCount: number;
  onOpenSources: () => void;
  onRefresh: () => void;
  isRefreshing: boolean;
  soundEnabled: boolean;
  onToggleSound: () => void;
  notificationsEnabled: boolean;
  onToggleNotifications: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  currentView,
  onViewChange,
  searchQuery,
  onSearchChange,
  connectionState,
  sourcesCount: _sourcesCount,
  onOpenSources,
  onRefresh,
  isRefreshing,
  soundEnabled,
  onToggleSound,
  notificationsEnabled,
  onToggleNotifications,
}) => {
  const searchInputRef = useRef<HTMLInputElement>(null);

  // Focus search input on pressing '/'
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === '/' && document.activeElement !== searchInputRef.current) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200 bg-white/95 backdrop-blur-sm">
      {/* Main Top Bar */}
      <div className="flex h-13 w-full items-center justify-between px-4 gap-3">
        {/* Brand & Clean Status */}
        <div className="flex items-center gap-2.5">
          <span className="font-mono text-base font-extrabold tracking-tight text-zinc-900">
            job<span className="text-emerald-600">HunT</span>
          </span>

          <span className="flex items-center gap-1 text-[11px] font-mono text-zinc-500">
            <span className={`h-2 w-2 rounded-full ${connectionState === 'live' ? 'bg-emerald-500 animate-pulse' : 'bg-amber-500'}`} />
            <span>Live</span>
          </span>

          {/* View Mode Switcher */}
          <div className="hidden sm:inline-flex rounded border border-zinc-200 bg-zinc-100 p-0.5 text-xs">
            <button
              onClick={() => onViewChange('jobs')}
              className={`rounded px-2.5 py-1 font-medium transition-colors ${
                currentView === 'jobs' ? 'bg-white text-zinc-900 shadow-xs' : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              Jobs Feed
            </button>
            <button
              onClick={() => onViewChange('outreach')}
              className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-medium transition-colors ${
                currentView === 'outreach' ? 'bg-white text-zinc-900 shadow-xs' : 'text-zinc-600 hover:text-zinc-900'
              }`}
            >
              <Mail className="h-3.5 w-3.5 text-emerald-600" />
              <span>Cold Mailer</span>
            </button>
          </div>
        </div>

        {/* Center Search Input */}
        <div className="relative mx-2 flex-1 max-w-xl">
          <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
          <input
            ref={searchInputRef}
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search roles in Bengaluru, Pune, Hyderabad, AI/ML, ECE, recruiter mail... (/)"
            className="h-8.5 w-full rounded border border-zinc-200 bg-zinc-50/80 pl-8 pr-8 text-xs text-zinc-900 placeholder-zinc-400 focus:border-zinc-400 focus:bg-white focus:outline-none"
          />

          {searchQuery && (
            <button
              onClick={() => onSearchChange('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-xs text-zinc-400 hover:text-zinc-600 p-0.5"
              title="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-1.5">
          <button
            onClick={onRefresh}
            disabled={isRefreshing}
            title="Poll feeds for live drops"
            className="flex h-8 items-center gap-1 rounded border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 active:bg-zinc-100 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? 'animate-spin text-blue-600' : 'text-zinc-500'}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>

          <button
            onClick={onToggleSound}
            title={soundEnabled ? 'Mute drop chime' : 'Enable audio chime on new drops'}
            className={`flex h-8 w-8 items-center justify-center rounded border text-xs ${
              soundEnabled
                ? 'border-zinc-300 bg-zinc-100 text-zinc-800'
                : 'border-zinc-200 bg-white text-zinc-400 hover:text-zinc-600'
            }`}
          >
            {soundEnabled ? <Volume2 className="h-3.5 w-3.5" /> : <VolumeX className="h-3.5 w-3.5" />}
          </button>

          <button
            onClick={onToggleNotifications}
            title={notificationsEnabled ? 'Desktop notifications enabled' : 'Enable desktop notifications'}
            className={`flex h-8 w-8 items-center justify-center rounded border text-xs ${
              notificationsEnabled
                ? 'border-blue-200 bg-blue-50 text-blue-600'
                : 'border-zinc-200 bg-white text-zinc-400 hover:text-zinc-600'
            }`}
          >
            {notificationsEnabled ? <Bell className="h-3.5 w-3.5" /> : <BellOff className="h-3.5 w-3.5" />}
          </button>

          <button
            onClick={onOpenSources}
            title="Manage feeds & add companies"
            className="flex h-8 items-center gap-1.5 rounded border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 active:bg-zinc-100"
          >
            <Settings2 className="h-3.5 w-3.5 text-zinc-500" />
            <span className="hidden md:inline">Sources</span>
          </button>
        </div>
      </div>
    </header>
  );
};
