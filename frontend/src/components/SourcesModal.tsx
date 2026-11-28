import React, { useState } from 'react';
import { AlertCircle, CheckCircle2, Clock, Plus, RefreshCw, Trash2, X } from 'lucide-react';
import { SourceOut } from '../types';

interface SourcesModalProps {
  isOpen: boolean;
  onClose: () => void;
  sources: SourceOut[];
  onToggleSource: (id: number, enabled: boolean) => void;
  onDeleteSource: (id: number) => void;
  onAddSource: (source: { adapter: string; identifier: string; display_name: string; poll_interval_sec?: number }) => Promise<void>;
  onPollNow: () => void;
  isPolling: boolean;
}

export const SourcesModal: React.FC<SourcesModalProps> = ({
  isOpen,
  onClose,
  sources,
  onToggleSource,
  onDeleteSource,
  onAddSource,
  onPollNow,
  isPolling,
}) => {
  const [activeTab, setActiveTab] = useState<'list' | 'add'>('list');
  const [adapter, setAdapter] = useState('greenhouse');
  const [identifier, setIdentifier] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [pollInterval, setPollInterval] = useState(90);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isOpen) return null;

  const handleAddSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!identifier.trim() || !displayName.trim()) {
      setErrorMsg('Identifier and Display Name are required.');
      return;
    }
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      await onAddSource({
        adapter,
        identifier: identifier.trim(),
        display_name: displayName.trim(),
        poll_interval_sec: Number(pollInterval),
      });
      setIdentifier('');
      setDisplayName('');
      setActiveTab('list');
    } catch (err: unknown) {
      if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Failed to add source');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-xs p-4">
      <div className="w-full max-w-2xl rounded-lg border border-zinc-200 bg-white shadow-xl flex flex-col max-h-[85vh]">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-zinc-200 px-6 py-4">
          <div>
            <h2 className="text-base font-bold text-zinc-900">Job Sources & ATS Feed Poller</h2>
            <p className="text-xs text-zinc-500">
              Directly polls public ATS JSON APIs & developer feeds every 90–180 seconds.
            </p>
          </div>
          <button onClick={onClose} className="rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tab Strip */}
        <div className="flex items-center justify-between border-b border-zinc-200 px-6 py-2 bg-zinc-50">
          <div className="flex gap-2">
            <button
              onClick={() => setActiveTab('list')}
              className={`rounded px-3 py-1 text-xs font-medium ${
                activeTab === 'list' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:bg-zinc-200'
              }`}
            >
              Configured Sources ({sources.length})
            </button>
            <button
              onClick={() => setActiveTab('add')}
              className={`flex items-center gap-1 rounded px-3 py-1 text-xs font-medium ${
                activeTab === 'add' ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:bg-zinc-200'
              }`}
            >
              <Plus className="h-3 w-3" />
              <span>Add Company Board</span>
            </button>
          </div>

          <button
            onClick={onPollNow}
            disabled={isPolling}
            className="flex items-center gap-1 rounded border border-zinc-300 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-3 w-3 ${isPolling ? 'animate-spin text-blue-600' : ''}`} />
            <span>Poll All Now</span>
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {activeTab === 'list' ? (
            <div className="space-y-2">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-zinc-200 text-zinc-400 font-mono text-[10px] uppercase">
                    <tr>
                      <th className="pb-2">Company / Feed</th>
                      <th className="pb-2">Adapter</th>
                      <th className="pb-2">Status</th>
                      <th className="pb-2 text-right">Jobs Found</th>
                      <th className="pb-2 text-right">Interval</th>
                      <th className="pb-2 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {sources.map((s) => (
                      <tr key={s.id} className="hover:bg-zinc-50">
                        <td className="py-2 font-medium text-zinc-900">
                          <div>{s.display_name}</div>
                          <div className="text-[10px] font-mono text-zinc-400 truncate max-w-xs">{s.identifier}</div>
                        </td>
                        <td className="py-2 font-mono text-zinc-600">{s.adapter}</td>
                        <td className="py-2">
                          {s.last_status === 'ok' && (
                            <span className="inline-flex items-center gap-1 text-emerald-600 font-mono text-[10px]">
                              <CheckCircle2 className="h-3 w-3" /> OK
                            </span>
                          )}
                          {s.last_status === 'not_modified' && (
                            <span className="inline-flex items-center gap-1 text-zinc-500 font-mono text-[10px]">
                              <Clock className="h-3 w-3" /> 304 Cache
                            </span>
                          )}
                          {s.last_status === 'error' && (
                            <span
                              className="inline-flex items-center gap-1 text-rose-600 font-mono text-[10px]"
                              title={s.last_error || 'Error'}
                            >
                              <AlertCircle className="h-3 w-3" /> Error
                            </span>
                          )}
                          {s.last_status === 'pending' && (
                            <span className="text-zinc-400 font-mono text-[10px]">Pending</span>
                          )}
                        </td>
                        <td className="py-2 text-right font-mono text-zinc-700">{s.jobs_found_count}</td>
                        <td className="py-2 text-right font-mono text-zinc-500">{s.poll_interval_sec}s</td>
                        <td className="py-2 text-right">
                          <div className="flex items-center justify-end gap-2">
                            <label className="relative inline-flex items-center cursor-pointer">
                              <input
                                type="checkbox"
                                checked={s.enabled}
                                onChange={(e) => onToggleSource(s.id, e.target.checked)}
                                className="sr-only peer"
                              />
                              <div className="w-7 h-4 bg-zinc-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-zinc-300 after:border after:rounded-full after:h-3 after:w-3 after:transition-all peer-checked:bg-zinc-900"></div>
                            </label>

                            <button
                              onClick={() => onDeleteSource(s.id)}
                              title="Delete source"
                              className="p-1 text-zinc-400 hover:text-rose-600"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <form onSubmit={handleAddSubmit} className="space-y-4">
              {errorMsg && (
                <div className="rounded border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 flex-shrink-0" />
                  <span>{errorMsg}</span>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-zinc-700">ATS Adapter</label>
                <select
                  value={adapter}
                  onChange={(e) => setAdapter(e.target.value)}
                  className="mt-1 block w-full rounded border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs text-zinc-900 focus:border-zinc-400 focus:bg-white focus:outline-none"
                >
                  <option value="greenhouse">Greenhouse (boards-api.greenhouse.io)</option>
                  <option value="lever">Lever (api.lever.co)</option>
                  <option value="ashby">Ashby (api.ashbyhq.com)</option>
                  <option value="smartrecruiters">SmartRecruiters (api.smartrecruiters.com)</option>
                  <option value="hackernews">Hacker News Query (HN Algolia)</option>
                  <option value="rss">Career RSS / Atom Feed</option>
                  <option value="github">GitHub Repo Raw JSON / Markdown Table</option>
                </select>
                <p className="mt-1 text-[11px] text-zinc-500">
                  Select the underlying platform the company uses for careers.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700">
                  Identifier / Board Slug / URL
                </label>
                <input
                  type="text"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  placeholder="e.g. anthropic, razorpay, linear, or full feed URL"
                  className="mt-1 block w-full rounded border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs font-mono text-zinc-900 focus:border-zinc-400 focus:bg-white focus:outline-none"
                />
                <p className="mt-1 text-[11px] text-zinc-500 font-mono">
                  Example: for boards.greenhouse.io/anthropic enter 'anthropic'.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700">Display Name</label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="e.g. Anthropic"
                  className="mt-1 block w-full rounded border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs text-zinc-900 focus:border-zinc-400 focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700">Poll Interval (seconds)</label>
                <input
                  type="number"
                  min={30}
                  max={3600}
                  value={pollInterval}
                  onChange={(e) => setPollInterval(Number(e.target.value))}
                  className="mt-1 block w-24 rounded border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs font-mono text-zinc-900 focus:border-zinc-400 focus:bg-white focus:outline-none"
                />
              </div>

              <div className="pt-2 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setActiveTab('list')}
                  className="rounded border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="rounded bg-zinc-900 px-4 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50"
                >
                  {isSubmitting ? 'Verifying Board...' : 'Test & Save Source'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
