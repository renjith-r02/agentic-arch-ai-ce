import { repositoryService } from '@/services/repositoryService';
import { requirementsService } from '@/services/requirementsService';
import { useAsync } from '@/hooks/useAsync';
import { useJobRunner } from '@/hooks/useJobRunner';

/** The existing code a requirement touches: its impact analysis and the classes related to it by purpose, plus running the impact analysis. */
export function useTaskCode(projectId: string, reqRef: string) {
  const impact = useAsync(() => requirementsService.getImpact(projectId, reqRef), [projectId, reqRef]);
  const related = useAsync(() => repositoryService.relatedCode(projectId, reqRef), [projectId, reqRef]);
  const analysis = useJobRunner('Impact analysis failed.');

  const runImpact = async () => {
    if (await analysis.run(() => requirementsService.runImpact(projectId, reqRef))) impact.reload();
  };

  return {
    impact: impact.data ?? null,
    classes: related.data?.classes ?? [],
    isLoading: impact.loading || related.loading,
    loadError: related.error?.message,
    analysis,
    runImpact,
  };
}
