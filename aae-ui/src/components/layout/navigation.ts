import type { IconName } from '@/components/icons/Icon';

export interface NavItem {
  to: string;
  label: string;
  icon: IconName;
}

export const primaryNav: NavItem[] = [
  { to: '/overview', label: 'Overview', icon: 'home' },
  { to: '/projects', label: 'Projects', icon: 'folder' },
  { to: '/requirements', label: 'Requirements', icon: 'file' },
  { to: '/repositories', label: 'Repositories', icon: 'github' },
  { to: '/architecture', label: 'Architecture', icon: 'layers' },
  { to: '/standards', label: 'Standards', icon: 'shield' },
  { to: '/tickets', label: 'Tickets', icon: 'ticket' },
  { to: '/settings', label: 'Settings', icon: 'settings' },
];
