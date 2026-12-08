import { useState } from 'react';
import { waitForJob } from '@/services/jobs';
import type { AnalysisJob } from '@/types';

/** Runs background jobs from event handlers and exposes their progress and failure. */
export function useJobRunner(failureMessage: string) {
  const [isBusy, setIsBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);
  const [error, setError] = useState<string>();

  /** Resolves to true when the job succeeded; the failure message is kept in `error`. */
  const run = async (start: () => Promise<AnalysisJob>): Promise<boolean> => {
    setIsBusy(true);
    setError(undefined);
    setLog([]);
    try {
      await waitForJob(start, setLog, failureMessage);
      return true;
    } catch (e) {
      setError(e instanceof Error ? e.message : failureMessage);
      return false;
    } finally {
      setIsBusy(false);
    }
  };

  return { run, isBusy, log, error };
}
