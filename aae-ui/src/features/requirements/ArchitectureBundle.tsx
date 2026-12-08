import { useState } from 'react';
import { Card, CardHeader } from '@/components/ui';
import { ArchitectInputs } from './ArchitectInputs';
import { ArchitectureDiagrams } from './ArchitectureDiagrams';
import { ChangePlanSection } from './ChangePlanSection';
import { ImplementationBrief } from './ImplementationBrief';

type ArchitectureBundleProps = { projectId: string; reqRef: string; label: string };

/**
 * The Architecture section: architect inputs, then the change plan that follows them, then the diagrams drawn from the plan, then the
 * implementation brief that gathers everything. Changing a step refreshes the ones after it.
 */
export function ArchitectureBundle({ projectId, reqRef, label }: ArchitectureBundleProps) {
  const [version, setVersion] = useState(0);
  const handleChanged = () => setVersion((v) => v + 1);
  const handlePlanNeeded = () => document.getElementById('sec-plan')?.scrollIntoView({ behavior: 'smooth', block: 'start' });

  return (
    <Card id="sec-architecture">
      <CardHeader title="Architecture" icon="layers" subtitle="Architect inputs → change plan → architecture diagrams → implementation brief. Each step builds on the one before." />
      <ArchitectInputs projectId={projectId} reqRef={reqRef} onSaved={handleChanged} />
      <ChangePlanSection projectId={projectId} reqRef={reqRef} refreshKey={version} onChanged={handleChanged} />
      <ArchitectureDiagrams projectId={projectId} reqRef={reqRef} refreshKey={version} onPlanNeeded={handlePlanNeeded} />
      <ImplementationBrief projectId={projectId} reqRef={reqRef} label={label} refreshKey={String(version)} />
    </Card>
  );
}
