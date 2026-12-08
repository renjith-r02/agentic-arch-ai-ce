import { cx, initials } from '@/utils/format';
import styles from './Avatar.module.css';

interface AvatarProps {
  name: string;
  size?: 'sm' | 'md' | 'lg';
  tone?: 'blue' | 'slate';
}

export function Avatar({ name, size = 'md', tone = 'slate' }: AvatarProps) {
  return (
    <span className={cx(styles.avatar, styles[size], styles[tone])} aria-hidden>
      {initials(name)}
    </span>
  );
}
