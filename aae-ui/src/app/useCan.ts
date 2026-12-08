import type { AccessArea } from '@/types';
import { useSession } from './SessionContext';

/** Whether the signed-in user may read / write an area of the current project. True while access enforcement is off (the API is the authority). */
export function useCan(area: AccessArea, level: 'read' | 'write' = 'write'): boolean {
  const { can } = useSession();
  return can ? can(area, level) : true;
}
