import React, { useState } from 'react';
import { Bookmark, Check, CheckCircle2, Copy, ExternalLink, Globe, Mail, Phone, Send, X } from 'lucide-react';
import { JobDetail } from '../types';

interface JobDrawerProps {
  job: JobDetail | null;
  onClose: () => void;
  onToggleSave: (job: JobDetail) => void;
  onToggleApplied: (job: JobDetail) => void;
  onColdMail?: (email: string, company: string) => void;
}

export const JobDrawer: React.FC<JobDrawerProps> = ({
  job,
  onClose,
  onToggleSave,
  onToggleApplied,
  onColdMail,
}) => {
  const [copiedContact, setCopiedContact] = useState<string | null>(null);

  if (!job) return null;

  const handleCopy = (value: string) => {
    navigator.clipboard.writeText(value);
    setCopiedContact(value);
    setTimeout(() => setCopiedContact(null), 1500);
  };

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-zinc-200 bg-white shadow-2xl animate-in slide-in-from-right duration-200">
      {/* Drawer Header */}
      <div className="flex items-center justify-between border-b border-zinc-200 px-6 py-4">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs font-semibold text-zinc-500 uppercase tracking-wider">
            {job.source}
          </span>
          {job.company_domain && (
            <span className="font-mono text-xs text-zinc-400">· {job.company_domain}</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onToggleSave(job)}
            className={`flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium ${
              job.is_saved
                ? 'border-blue-200 bg-blue-50 text-blue-700'
                : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
            }`}
          >
            <Bookmark className={`h-3 w-3 ${job.is_saved ? 'fill-current' : ''}`} />
            <span>{job.is_saved ? 'Saved' : 'Save'}</span>
          </button>

          <button
            onClick={() => onToggleApplied(job)}
            className={`flex items-center gap-1 rounded border px-2.5 py-1 text-xs font-medium ${
              job.is_applied
                ? 'border-emerald-300 bg-emerald-50 text-emerald-800'
                : 'border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50'
            }`}
          >
            <CheckCircle2 className="h-3 w-3" />
            <span>{job.is_applied ? 'Applied' : 'Mark Applied'}</span>
          </button>

          <button
            onClick={onClose}
            className="rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Drawer Content */}
      <div className="flex-1 overflow-y-auto px-6 py-5">
        {/* Title & Metadata */}
        <div>
          <h2 className="text-xl font-bold tracking-tight text-zinc-900">{job.title}</h2>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-zinc-600">
            <span className="font-semibold text-zinc-800">{job.company}</span>
            <span>·</span>
            <span className="flex items-center gap-1">
              {job.is_remote && <Globe className="h-3.5 w-3.5 text-zinc-500" />}
              {job.location}
            </span>
            {job.stipend_or_salary && (
              <>
                <span>·</span>
                <span className="rounded bg-emerald-50 px-2 py-0.5 font-mono text-xs font-medium text-emerald-800 border border-emerald-200">
                  {job.stipend_or_salary}
                </span>
              </>
            )}
          </div>
        </div>

        {/* Apply CTA Button */}
        <div className="mt-4">
          <a
            href={job.apply_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex w-full items-center justify-center gap-2 rounded bg-zinc-900 px-4 py-2.5 text-xs font-medium text-white hover:bg-zinc-800 transition-colors"
          >
            <span>Apply Directly on Company Site</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>

        {/* Recruiter Contacts Box (High Priority) */}
        {job.contacts.length > 0 && (
          <div className="mt-5 rounded border border-amber-200 bg-amber-50/60 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-900 flex items-center gap-1.5">
              <Mail className="h-3.5 w-3.5 text-amber-700" />
              Verified Recruiter Contacts ({job.contacts.length})
            </h3>
            <p className="mt-0.5 text-[11px] text-amber-800/80">
              Directly extracted from the posting body. Reach out with your portfolio/resume.
            </p>

            <div className="mt-3 space-y-2">
              {job.contacts.map((c, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between rounded bg-white px-3 py-2 border border-amber-200/80"
                >
                  <div className="flex items-center gap-2 overflow-hidden">
                    {c.type === 'email' ? (
                      <Mail className="h-3.5 w-3.5 text-amber-700 flex-shrink-0" />
                    ) : (
                      <Phone className="h-3.5 w-3.5 text-amber-700 flex-shrink-0" />
                    )}
                    <a
                      href={c.type === 'email' ? `mailto:${c.value}` : `tel:${c.value}`}
                      className="font-mono text-xs font-medium text-zinc-900 hover:text-blue-600 truncate"
                    >
                      {c.value}
                    </a>
                    <span className="rounded bg-zinc-100 px-1 py-0.2 font-mono text-[9px] text-zinc-500">
                      {c.source.replace('_', ' ')}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5">
                    {c.type === 'email' && onColdMail && (
                      <button
                        onClick={() => onColdMail(c.value, job.company)}
                        className="flex items-center gap-1 rounded bg-zinc-900 text-white px-2 py-1 text-[11px] font-medium hover:bg-zinc-800 transition-colors"
                        title="Send cold outreach & resume"
                      >
                        <Send className="h-2.5 w-2.5" />
                        <span>Cold Pitch</span>
                      </button>
                    )}

                    <button
                      onClick={() => handleCopy(c.value)}
                      className="flex items-center gap-1 rounded border border-zinc-200 bg-zinc-50 px-2 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100"
                    >
                      {copiedContact === c.value ? (
                        <>
                          <Check className="h-3 w-3 text-emerald-600" />
                          <span className="text-emerald-700">Copied</span>
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" />
                          <span>Copy</span>
                        </>
                      )}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Eligibility & Tracks */}
        <div className="mt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Eligibility & Tags
          </h3>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <span className="rounded bg-zinc-900 px-2 py-0.5 text-xs font-medium text-white">
              {job.level.toUpperCase()}
            </span>
            {job.eligibility_tags.map((tag) => (
              <span
                key={tag}
                className="rounded border border-zinc-200 bg-zinc-50 px-2 py-0.5 font-mono text-xs text-zinc-700"
              >
                {tag}
              </span>
            ))}
            {job.tracks.map((t) => (
              <span
                key={t}
                className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-xs text-blue-800"
              >
                {t}
              </span>
            ))}
          </div>
        </div>

        {/* Job Description */}
        <div className="mt-6 border-t border-zinc-200 pt-5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-3">
            Role Description
          </h3>
          <div className="whitespace-pre-line text-xs leading-relaxed text-zinc-700 font-sans space-y-3">
            {job.description_text || 'No full description text available.'}
          </div>
        </div>
      </div>
    </div>
  );
};
