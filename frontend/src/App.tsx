import React, { useCallback, useEffect, useState } from 'react';
import {
  addSource,
  deleteSource,
  fetchJobDetail,
  fetchJobs,
  fetchSources,
  patchJob,
  patchSource,
  triggerPollNow,
} from './api';
import { FilterBar } from './components/FilterBar';
import { Header } from './components/Header';
import { JobDrawer } from './components/JobDrawer';
import { JobTable } from './components/JobTable';
import { RecruiterOutreach } from './components/RecruiterOutreach';
import { SourcesModal } from './components/SourcesModal';
import { useJobStream } from './hooks/useJobStream';
import { JobDetail, JobStats, JobSummary, SourceOut } from './types';

export const App: React.FC = () => {
  // User View Mode: 'jobs' (main job feed) or 'outreach' (cold mailer)
  const [currentView, setCurrentView] = useState<'jobs' | 'outreach'>('jobs');
  const [outreachTarget, setOutreachTarget] = useState<{ email?: string; company?: string }>({});

  // Query Filters State
  const [searchQuery, setSearchQuery] = useState('');
  const [level, setLevel] = useState<'intern' | 'fresher' | ''>('');
  const [track, setTrack] = useState('all');
  const [batch, setBatch] = useState('all');
  const [hasContactOnly, setHasContactOnly] = useState(false);
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [savedOnly, setSavedOnly] = useState(false);
  const [sortBy, setSortBy] = useState<'recent' | 'relevance'>('recent');

  // Data State
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [stats, setStats] = useState<JobStats>({
    total_active: 0,
    india_count: 0,
    remote_global_count: 0,
    intern_count: 0,
    fresher_count: 0,
    with_contact_count: 0,
    last_24h_count: 0,
  });
  const [selectedJob, setSelectedJob] = useState<JobDetail | null>(null);
  const [sources, setSources] = useState<SourceOut[]>([]);
  const [isSourcesModalOpen, setIsSourcesModalOpen] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);

  // User Settings State (Persisted in localStorage)
  const [soundEnabled, setSoundEnabled] = useState<boolean>(() => {
    return localStorage.getItem('jobh_sound') !== 'false';
  });
  const [notificationsEnabled, setNotificationsEnabled] = useState<boolean>(() => {
    return localStorage.getItem('jobh_notify') === 'true';
  });

  // Load sources list
  const loadSources = useCallback(async () => {
    try {
      const data = await fetchSources();
      setSources(data);
    } catch (e) {
      console.error('Failed loading sources:', e);
    }
  }, []);

  // Load jobs with active filters
  const loadJobs = useCallback(async () => {
    try {
      const data = await fetchJobs({
        q: searchQuery,
        level,
        track,
        batch,
        has_contact: hasContactOnly,
        remote: remoteOnly,
        saved: savedOnly,
        sort_by: sortBy,
        limit: 150,
      });
      setJobs(data.items);
      setStats(data.stats);
    } catch (e) {
      console.error('Failed loading jobs:', e);
    }
  }, [searchQuery, level, track, batch, hasContactOnly, remoteOnly, savedOnly, sortBy]);

  useEffect(() => {
    loadJobs();
    loadSources();
  }, [loadJobs, loadSources]);

  // Real-time EventSource listener
  const handleIncomingJobs = useCallback((incoming: JobSummary[]) => {
    setJobs((prev) => {
      const existingIds = new Set(prev.map((j) => j.id));
      const fresh = incoming.filter((j) => !existingIds.has(j.id)).map((j) => ({ ...j, isNew: true }));
      if (fresh.length === 0) return prev;
      return [...fresh, ...prev];
    });

    setStats((prev) => ({
      ...prev,
      total_active: prev.total_active + incoming.length,
      last_24h_count: prev.last_24h_count + incoming.length,
      with_contact_count: prev.with_contact_count + incoming.filter((j) => j.has_contact).length,
      india_count: prev.india_count + incoming.filter((j) => j.region === 'india').length,
      remote_global_count: prev.remote_global_count + incoming.filter((j) => j.region === 'remote_global').length,
      intern_count: prev.intern_count + incoming.filter((j) => j.level === 'intern').length,
      fresher_count: prev.fresher_count + incoming.filter((j) => j.level === 'fresher').length,
    }));
  }, []);

  const { connectionState } = useJobStream({
    onNewJobs: handleIncomingJobs,
    soundEnabled,
    notificationsEnabled,
  });

  // Toggle user audio preference
  const handleToggleSound = () => {
    const next = !soundEnabled;
    setSoundEnabled(next);
    localStorage.setItem('jobh_sound', String(next));
  };

  // Toggle browser notification permission
  const handleToggleNotifications = async () => {
    if (!notificationsEnabled) {
      if ('Notification' in window) {
        const perm = await Notification.requestPermission();
        if (perm === 'granted') {
          setNotificationsEnabled(true);
          localStorage.setItem('jobh_notify', 'true');
        }
      }
    } else {
      setNotificationsEnabled(false);
      localStorage.setItem('jobh_notify', 'false');
    }
  };

  // Select a job and load its full details into the drawer
  const handleSelectJob = async (job: JobSummary) => {
    try {
      const detail = await fetchJobDetail(job.id);
      setSelectedJob(detail);
    } catch {
      setSelectedJob({ ...job, description_text: '' });
    }
  };

  // Toggle bookmark / saved
  const handleToggleSave = async (job: JobSummary | JobDetail, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    const newSaved = !job.is_saved;
    setJobs((prev) => prev.map((j) => (j.id === job.id ? { ...j, is_saved: newSaved } : j)));
    if (selectedJob && selectedJob.id === job.id) {
      setSelectedJob((prev) => (prev ? { ...prev, is_saved: newSaved } : null));
    }
    await patchJob(job.id, { is_saved: newSaved });
  };

  // Toggle applied status
  const handleToggleApplied = async (job: JobDetail) => {
    const newApplied = !job.is_applied;
    setJobs((prev) => prev.map((j) => (j.id === job.id ? { ...j, is_applied: newApplied } : j)));
    setSelectedJob((prev) => (prev ? { ...prev, is_applied: newApplied } : null));
    await patchJob(job.id, { is_applied: newApplied });
  };

  // Trigger manual background sweep
  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      await triggerPollNow();
      setTimeout(async () => {
        await loadJobs();
        await loadSources();
        setIsRefreshing(false);
      }, 1500);
    } catch {
      setIsRefreshing(false);
    }
  };

  // Keyboard navigation: j/k selection, Enter to open, Esc to close
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (document.activeElement?.tagName === 'INPUT' || document.activeElement?.tagName === 'TEXTAREA') {
        return;
      }
      if (e.key === 'Escape') {
        setSelectedJob(null);
        setIsSourcesModalOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <div className="min-h-screen bg-zinc-50 flex flex-col font-sans">
      {/* Top Header with Navigation Tabs */}
      <Header
        currentView={currentView}
        onViewChange={setCurrentView}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        connectionState={connectionState}
        sourcesCount={sources.filter((s) => s.enabled).length}
        onOpenSources={() => setIsSourcesModalOpen(true)}
        onRefresh={handleRefresh}
        isRefreshing={isRefreshing}
        soundEnabled={soundEnabled}
        onToggleSound={handleToggleSound}
        notificationsEnabled={notificationsEnabled}
        onToggleNotifications={handleToggleNotifications}
      />

      {currentView === 'jobs' ? (
        <>
          {/* Filter Toolbar */}
          <FilterBar
            level={level}
            onLevelChange={setLevel}
            track={track}
            onTrackChange={setTrack}
            batch={batch}
            onBatchChange={setBatch}
            hasContactOnly={hasContactOnly}
            onHasContactChange={setHasContactOnly}
            remoteOnly={remoteOnly}
            onRemoteChange={setRemoteOnly}
            savedOnly={savedOnly}
            onSavedChange={setSavedOnly}
            sortBy={sortBy}
            onSortByChange={setSortBy}
            stats={stats}
            totalFiltered={jobs.length}
          />

          {/* Main Job Table View */}
          <main className="flex-1 w-full max-w-7xl mx-auto px-4 py-3">
            <div className="rounded border border-zinc-200 bg-white shadow-xs overflow-hidden">
              <JobTable
                jobs={jobs}
                selectedJobId={selectedJob?.id ?? null}
                onSelectJob={handleSelectJob}
                onToggleSave={handleToggleSave}
              />
            </div>
          </main>
        </>
      ) : (
        /* Recruiter Contact Finder & Direct Cold Mailer View */
        <main className="flex-1 w-full flex flex-col">
          <RecruiterOutreach
            initialRecruiterEmail={outreachTarget.email}
            initialCompany={outreachTarget.company}
          />
        </main>
      )}

      {/* Slide-over Job Details Drawer */}
      {selectedJob && (
        <JobDrawer
          job={selectedJob}
          onClose={() => setSelectedJob(null)}
          onToggleSave={handleToggleSave}
          onToggleApplied={handleToggleApplied}
          onColdMail={(email, company) => {
            setSelectedJob(null);
            setOutreachTarget({ email, company });
            setCurrentView('outreach');
          }}
        />
      )}

      {/* Sources Management Modal */}
      <SourcesModal
        isOpen={isSourcesModalOpen}
        onClose={() => setIsSourcesModalOpen(false)}
        sources={sources}
        onToggleSource={async (id, enabled) => {
          await patchSource(id, { enabled });
          await loadSources();
        }}
        onDeleteSource={async (id) => {
          await deleteSource(id);
          await loadSources();
        }}
        onAddSource={async (source) => {
          await addSource(source);
          await loadSources();
          await loadJobs();
        }}
        onPollNow={handleRefresh}
        isPolling={isRefreshing}
      />
    </div>
  );
};
