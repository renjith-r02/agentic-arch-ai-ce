import { useCallback, useEffect, useRef, useState } from 'react';
import { requirementsService } from '@/services/requirementsService';
import type { AnalysisJob } from '@/types';

/** Polls an analysis job until it succeeds or fails. */
export function useJobPolling(intervalMs = 1500) {
  const [job, setJob] = useState<AnalysisJob>();
  const [error, setError] = useState<string>();
  const timer = useRef<number>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const poll = useCallback(
    (id: string) => {
      timer.current = window.setTimeout(async () => {
        try {
          const j = await requirementsService.getJob(id);
          setJob(j);
          if (j.status === 'queued' || j.status === 'running') poll(id);
          else if (j.status === 'failed') setError(j.error ?? 'The analysis failed.');
        } catch (e) {
          setError(e instanceof Error ? e.message : 'Lost contact with the API.');
        }
      }, intervalMs);
    },
    [intervalMs],
  );

  const track = useCallback(
    (j: AnalysisJob) => {
      setError(undefined);
      setJob(j);
      poll(j.id);
    },
    [poll],
  );
  const reset = useCallback(() => {
    window.clearTimeout(timer.current);
    setJob(undefined);
    setError(undefined);
  }, []);

  return { job, error, setError, track, reset, running: job?.status === 'queued' || job?.status === 'running' };
}
