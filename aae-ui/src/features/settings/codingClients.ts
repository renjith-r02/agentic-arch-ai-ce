import type { CodingClient } from '@/types';

/** What each coding tool is called, and the file it reads the project instructions from. */
export const CLIENT_LABEL: Record<CodingClient, string> = {
  claude: 'Claude Code',
  copilot: 'GitHub Copilot',
  antigravity: 'Antigravity',
  other: 'Other tool',
};
