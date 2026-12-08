import type { AnalysisJob } from '@/types';
import { requirementsService } from './requirementsService';

const POLL_INTERVAL_MS = 1500;

/**
 * Starts a background job and waits until it has finished.
 *
 * @param start Starts the job (a POST that answers 202 with the queued job).
 * @param onProgress Receives the job's progress log after every poll.
 * @param failureMessage Used when the job failed without saying why.
 * @throws Error when the job failed.
 */
export async function waitForJob(start: () => Promise<AnalysisJob>, onProgress?: (log: string[]) => void, failureMessage = 'The job failed.'): Promise<AnalysisJob> {
  let job = await start();
  while (job.status === 'queued' || job.status === 'running') {
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
    job = await requirementsService.getJob(job.id);
    onProgress?.(job.progress);
  }
  if (job.status === 'failed') throw new Error(job.error ?? failureMessage);
  return job;
}
