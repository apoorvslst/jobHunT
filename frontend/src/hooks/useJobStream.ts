import { useEffect, useRef, useState } from 'react';
import { JobSummary } from '../types';

interface UseJobStreamOptions {
  onNewJobs?: (jobs: JobSummary[]) => void;
  soundEnabled?: boolean;
  notificationsEnabled?: boolean;
}

export function useJobStream({ onNewJobs, soundEnabled, notificationsEnabled }: UseJobStreamOptions) {
  const [connectionState, setConnectionState] = useState<'live' | 'reconnecting' | 'offline'>('reconnecting');
  const eventSourceRef = useRef<EventSource | null>(null);

  // Play subtle 880Hz audio chime for real-time drop
  const playChime = () => {
    try {
      const AudioContextClass = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AudioContextClass) return;
      const ctx = new AudioContextClass();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(880, ctx.currentTime);
      gain.gain.setValueAtTime(0.05, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.12);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.12);
    } catch {
      // AudioContext might be blocked until user gesture
    }
  };

  useEffect(() => {
    let reconnectTimer: ReturnType<typeof setTimeout>;

    const connect = () => {
      setConnectionState('reconnecting');
      const es = new EventSource('/api/stream');
      eventSourceRef.current = es;

      es.onopen = () => {
        setConnectionState('live');
      };

      es.addEventListener('connected', () => {
        setConnectionState('live');
      });

      es.addEventListener('new_jobs', (e) => {
        try {
          const payload = JSON.parse(e.data);
          const incoming: JobSummary[] = payload.jobs || [];
          if (incoming.length > 0) {
            if (soundEnabled) {
              playChime();
            }
            if (notificationsEnabled && 'Notification' in window && Notification.permission === 'granted') {
              const first = incoming[0];
              new Notification(`New ${first.level.toUpperCase()} role: ${first.title}`, {
                body: `${first.company} · ${first.location}${first.contacts.length ? ` · Contact: ${first.contacts[0].value}` : ''}`,
                icon: '/favicon.ico',
              });
            }
            onNewJobs?.(incoming);
          }
        } catch (err) {
          console.error('Failed parsing SSE payload:', err);
        }
      });

      es.onerror = () => {
        setConnectionState('offline');
        es.close();
        reconnectTimer = setTimeout(connect, 4000);
      };
    };

    connect();

    return () => {
      clearTimeout(reconnectTimer);
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, [onNewJobs, soundEnabled, notificationsEnabled]);

  return { connectionState };
}
