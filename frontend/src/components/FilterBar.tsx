import React from 'react';
import { Bookmark, Clock, Globe, Mail } from 'lucide-react';
import { JobStats } from '../types';

interface FilterBarProps {
  level: 'intern' | 'fresher' | '';
  onLevelChange: (lvl: 'intern' | 'fresher' | '') => void;
  track: string;
  onTrackChange: (t: string) => void;
  batch: string;
  onBatchChange: (b: string) => void;
  hasContactOnly: boolean;
  onHasContactChange: (val: boolean) => void;
  remoteOnly: boolean;
  onRemoteChange: (val: boolean) => void;
  savedOnly: boolean;
  onSavedChange: (val: boolean) => void;
  sortBy: 'recent' | 'relevance';
  onSortByChange: (sort: 'recent' | 'relevance') => void;
  stats: JobStats;
  totalFiltered: number;
}

const TRACKS = [
  { id: 'all', label: 'All Tech Tracks' },
  { id: 'ai-ml', label: 'AI / ML & GenAI' },
  { id: 'fullstack', label: 'Full Stack' },
  { id: 'backend', label: 'Backend' },
  { id: 'frontend', label: 'Frontend' },
  { id: 'ece-embedded', label: 'ECE / Embedded' },
  { id: 'data', label: 'Data Engineering' },
  { id: 'devops-cloud', label: 'DevOps / Cloud' },
  { id: 'swe-core', label: 'SWE Core' },
];

export const FilterBar: React.FC<FilterBarProps> = ({
  level,
  onLevelChange,
  track,
  onTrackChange,
  batch,
  onBatchChange,
  hasContactOnly,
  onHasContactChange,
  remoteOnly,
  onRemoteChange,
  savedOnly,
  onSavedChange,
  sortBy,
  onSortByChange,
  stats,
  totalFiltered,
}) => {
  return (
    <div className="flex flex-col gap-2 border-b border-zinc-200 bg-zinc-50/70 px-4 py-2 sm:flex-row sm:items-center sm:justify-between">
      {/* Primary Role & Track Selection */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Level Segments */}
        <div className="inline-flex rounded border border-zinc-200 bg-white p-0.5 text-xs shadow-xs">
          <button
            onClick={() => onLevelChange('')}
            className={`rounded px-2.5 py-1 font-medium transition-colors ${
              level === '' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
            }`}
          >
            All Roles
          </button>
          <button
            onClick={() => onLevelChange('intern')}
            className={`rounded px-2.5 py-1 font-medium transition-colors ${
              level === 'intern' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
            }`}
          >
            Internships (3rd Yr) ({stats.intern_count})
          </button>
          <button
            onClick={() => onLevelChange('fresher')}
            className={`rounded px-2.5 py-1 font-medium transition-colors ${
              level === 'fresher' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
            }`}
          >
            Freshers / SDE-1 ({stats.fresher_count})
          </button>
        </div>

        <div className="hidden h-4 w-px bg-zinc-300 md:block" />

        {/* Clean Track Dropdown */}
        <div className="flex items-center gap-1.5">
          <select
            value={track}
            onChange={(e) => onTrackChange(e.target.value)}
            className="h-7.5 rounded border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-800 shadow-2xs focus:border-zinc-400 focus:outline-none"
          >
            {TRACKS.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
        </div>

        {/* Clean Batch Dropdown */}
        <div className="flex items-center gap-1.5">
          <select
            value={batch}
            onChange={(e) => onBatchChange(e.target.value)}
            className="h-7.5 rounded border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-800 shadow-2xs focus:border-zinc-400 focus:outline-none"
          >
            <option value="all">All Batches</option>
            <option value="2027">2027 Batch (3rd Year)</option>
            <option value="2026">2026 Batch (4th Year / Final)</option>
            <option value="2028">2028 Batch (2nd Year)</option>
          </select>
        </div>
      </div>

      {/* Relevant Toggles & Counters */}
      <div className="flex flex-wrap items-center gap-2 pt-1 sm:pt-0">
        <button
          onClick={() => onHasContactChange(!hasContactOnly)}
          className={`flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
            hasContactOnly
              ? 'border-amber-500 bg-amber-50 text-amber-800'
              : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
          }`}
          title="Filter jobs with direct recruiter email or phone"
        >
          <Mail className="h-3 w-3 text-amber-600" />
          <span>Recruiter Mail ({stats.with_contact_count})</span>
        </button>

        <button
          onClick={() => onRemoteChange(!remoteOnly)}
          className={`flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
            remoteOnly
              ? 'border-zinc-900 bg-zinc-900 text-white'
              : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
          }`}
          title="Filter remote opportunities"
        >
          <Globe className="h-3 w-3" />
          <span>Remote Only</span>
        </button>

        <button
          onClick={() => onSavedChange(!savedOnly)}
          className={`flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
            savedOnly
              ? 'border-blue-600 bg-blue-50 text-blue-700'
              : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
          }`}
        >
          <Bookmark className="h-3 w-3" />
          <span>Saved</span>
        </button>

        <div className="hidden h-4 w-px bg-zinc-300 md:block" />

        {/* Sort: Recent First */}
        <div className="inline-flex rounded border border-zinc-200 bg-white p-0.5 text-xs shadow-xs">
          <button
            onClick={() => onSortByChange('recent')}
            className={`flex items-center gap-1 rounded px-2 py-0.5 font-medium transition-colors ${
              sortBy === 'recent' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
            }`}
            title="Sort by most recent postings"
          >
            <Clock className="h-3 w-3" />
            <span>Recent</span>
          </button>
          <button
            onClick={() => onSortByChange('relevance')}
            className={`flex items-center gap-1 rounded px-2 py-0.5 font-medium transition-colors ${
              sortBy === 'relevance' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:text-zinc-900'
            }`}
            title="Sort by student match score"
          >
            <span>Match</span>
          </button>
        </div>

        <div className="ml-1 font-mono text-[11px] text-zinc-500">
          <span className="font-semibold text-zinc-700">{totalFiltered} open</span>
        </div>
      </div>
    </div>
  );
};
