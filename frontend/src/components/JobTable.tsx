import React, { useState } from 'react';
import { Bookmark, Check, Copy, ExternalLink, Mail, Phone } from 'lucide-react';
import { JobSummary } from '../types';

interface JobTableProps {
  jobs: JobSummary[];
  selectedJobId: number | null;
  onSelectJob: (job: JobSummary) => void;
  onToggleSave: (job: JobSummary, e: React.MouseEvent) => void;
}

export const JobTable: React.FC<JobTableProps> = ({
  jobs,
  selectedJobId,
  onSelectJob,
  onToggleSave,
}) => {
  const [copiedValue, setCopiedValue] = useState<string | null>(null);

  const handleCopy = (val: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(val);
    setCopiedValue(val);
    setTimeout(() => setCopiedValue(null), 1500);
  };

  const formatAge = (timeStr?: string | null): string => {
    if (!timeStr) return '';
    try {
      const now = new Date().getTime();
      const time = new Date(timeStr).getTime();
      if (isNaN(time)) return '';
      const diffSec = Math.max(0, Math.floor((now - time) / 1000));
      if (diffSec < 60) return `${diffSec}s`;
      const diffMin = Math.floor(diffSec / 60);
      if (diffMin < 60) return `${diffMin}m`;
      const diffHr = Math.floor(diffMin / 60);
      if (diffHr < 24) return `${diffHr}h`;
      const diffDays = Math.floor(diffHr / 24);
      return `${diffDays}d`;
    } catch {
      return '';
    }
  };

  const isRecentNew = (job: JobSummary): boolean => {
    try {
      const t = job.posted_at || job.discovered_at;
      const diffMs = Date.now() - new Date(t).getTime();
      return diffMs < 60 * 60 * 1000; // < 1 hour
    } catch {
      return false;
    }
  };

  if (jobs.length === 0) {
    return (
      <div className="flex h-64 flex-col items-center justify-center text-center p-6">
        <p className="text-sm font-semibold text-zinc-900">No student jobs match the current filters</p>
        <p className="mt-1 text-xs text-zinc-500 max-w-md">
          All foreign on-site roles are filtered out. Try switching to "All Qualifying" or clearing your search query to see active roles in India and Global Remote.
        </p>
      </div>
    );
  }

  return (
    <div className="w-full overflow-x-auto">
      <table className="w-full border-collapse text-left text-xs">
        <thead className="sticky top-0 z-10 border-b border-zinc-200 bg-zinc-50/90 text-[11px] font-semibold uppercase tracking-wider text-zinc-500 backdrop-blur-sm">
          <tr>
            <th className="py-2.5 pl-4 pr-3">Role & Company</th>
            <th className="px-3 py-2.5">Track</th>
            <th className="px-3 py-2.5">Eligibility</th>
            <th className="px-3 py-2.5">Location & Region</th>
            <th className="px-3 py-2.5">Recruiter Contact</th>
            <th className="px-3 py-2.5 text-right font-mono">Age</th>
            <th className="py-2.5 pl-3 pr-4 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-200/80 bg-white">
          {jobs.map((job) => {
            const isSelected = selectedJobId === job.id;
            const isNew = job.isNew || isRecentNew(job);
            const primaryContact = job.contacts[0];
            const isIndia = job.region === 'india';

            return (
              <tr
                key={job.id}
                onClick={() => onSelectJob(job)}
                className={`group cursor-pointer transition-colors ${
                  isSelected
                    ? 'bg-blue-50/70'
                    : 'hover:bg-zinc-50/80'
                } ${isNew ? 'border-l-2 border-emerald-500' : 'border-l-2 border-transparent'}`}
              >
                {/* Role & Company */}
                <td className="py-3 pl-4 pr-3 max-w-sm">
                  <div className="flex items-center gap-1.5">
                    {isNew && (
                      <span className="rounded bg-emerald-100 px-1 py-0.2 text-[10px] font-mono font-semibold text-emerald-800">
                        NEW
                      </span>
                    )}
                    <span className="font-semibold text-zinc-900 group-hover:text-blue-600 transition-colors">
                      {job.title}
                    </span>
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-zinc-500 text-[11px]">
                    <span className="font-medium text-zinc-800">{job.company}</span>
                    <span>·</span>
                    <span className="font-mono text-[10px] text-zinc-400">{job.source}</span>
                    {job.stipend_or_salary && (
                      <>
                        <span>·</span>
                        <span className={`rounded px-1.5 font-mono text-[10px] font-semibold border ${
                          job.stipend_or_salary.includes('₹') || job.stipend_or_salary.toLowerCase().includes('lpa')
                            ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                            : 'bg-zinc-100 text-zinc-700 border-zinc-200'
                        }`}>
                          {job.stipend_or_salary}
                        </span>
                      </>
                    )}
                  </div>
                </td>

                {/* Track */}
                <td className="px-3 py-3 whitespace-nowrap">
                  <div className="flex flex-wrap gap-1">
                    {job.tracks.slice(0, 2).map((t) => (
                      <span
                        key={t}
                        className="rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-[10px] text-zinc-700"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                </td>

                {/* Eligibility & Batch Tags */}
                <td className="px-3 py-3 whitespace-nowrap">
                  <div className="flex flex-wrap items-center gap-1">
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                        job.level === 'intern'
                          ? 'bg-blue-50 text-blue-700 border border-blue-200'
                          : 'bg-zinc-100 text-zinc-700'
                      }`}
                    >
                      {job.level === 'intern' ? 'Intern' : 'Fresher'}
                    </span>
                    {job.eligibility_tags
                      .filter((t) => t !== 'Intern' && t !== 'Remote' && t !== 'Fresher / 0-1 YOE' && t !== 'India' && t !== 'Global Remote')
                      .slice(0, 1)
                      .map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-zinc-50 border border-zinc-200 px-1 font-mono text-[10px] text-zinc-600"
                        >
                          {tag}
                        </span>
                      ))}
                  </div>
                </td>

                {/* Location & Region Badge */}
                <td className="px-3 py-3 whitespace-nowrap">
                  <div className="flex flex-col gap-0.5 text-[11px]">
                    <div className="flex items-center gap-1">
                      {isIndia ? (
                        <span className="inline-flex items-center gap-1 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 px-1.5 py-0.2 font-medium text-[10px]">
                          🇮🇳 India
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded bg-blue-50 text-blue-800 border border-blue-200 px-1.5 py-0.2 font-medium text-[10px]">
                          🌍 Global Remote
                        </span>
                      )}
                      {job.is_remote && (
                        <span className="text-[10px] text-zinc-500 font-mono">Remote</span>
                      )}
                    </div>
                    <span className="text-zinc-600 truncate max-w-[140px] text-[10px]">
                      {job.location}
                    </span>
                  </div>
                </td>

                {/* Recruiter Contact */}
                <td className="px-3 py-3 whitespace-nowrap">
                  {primaryContact ? (
                    <div className="inline-flex items-center gap-1.5 rounded border border-amber-200 bg-amber-50/70 px-2 py-0.5 text-[11px]">
                      {primaryContact.type === 'email' ? (
                        <Mail className="h-3 w-3 text-amber-700 flex-shrink-0" />
                      ) : (
                        <Phone className="h-3 w-3 text-amber-700 flex-shrink-0" />
                      )}
                      <span className="font-mono text-zinc-800">{primaryContact.value}</span>
                      <button
                        onClick={(e) => handleCopy(primaryContact.value, e)}
                        title="Copy to clipboard"
                        className="text-zinc-500 hover:text-zinc-900 ml-0.5"
                      >
                        {copiedValue === primaryContact.value ? (
                          <Check className="h-3 w-3 text-emerald-600" />
                        ) : (
                          <Copy className="h-3 w-3" />
                        )}
                      </button>
                    </div>
                  ) : (
                    <span className="text-zinc-300 font-mono">—</span>
                  )}
                </td>

                {/* Age */}
                <td
                  className="px-3 py-3 whitespace-nowrap text-right font-mono text-[11px] text-zinc-400"
                  title={job.posted_at ? `Posted: ${job.posted_at}` : `Discovered: ${job.discovered_at}`}
                >
                  {formatAge(job.posted_at || job.discovered_at)}
                </td>

                {/* Actions */}
                <td className="py-3 pl-3 pr-4 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1.5">
                    <button
                      onClick={(e) => onToggleSave(job, e)}
                      title={job.is_saved ? 'Remove bookmark' : 'Bookmark job'}
                      className={`rounded p-1 text-xs ${
                        job.is_saved
                          ? 'text-blue-600 hover:bg-blue-50'
                          : 'text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700'
                      }`}
                    >
                      <Bookmark className={`h-3.5 w-3.5 ${job.is_saved ? 'fill-current' : ''}`} />
                    </button>

                    <a
                      href={job.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      title="Apply on company site"
                      className="inline-flex items-center gap-1 rounded bg-zinc-900 px-2 py-1 font-medium text-white hover:bg-zinc-800 transition-colors"
                    >
                      <span>Apply</span>
                      <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
};
