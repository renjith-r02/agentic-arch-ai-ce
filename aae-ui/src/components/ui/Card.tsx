import type { HTMLAttributes, ReactNode } from 'react';
import { cx } from '@/utils/format';
import { Icon, type IconName } from '@/components/icons/Icon';
import styles from './Card.module.css';

interface CardProps extends HTMLAttributes<HTMLElement> {
  as?: 'section' | 'div' | 'article' | 'aside';
  padded?: boolean;
}

export function Card({ as: Tag = 'section', padded = true, className, ...rest }: CardProps) {
  return <Tag className={cx(styles.card, padded && styles.padded, className)} {...rest} />;
}

interface CardHeaderProps {
  title: ReactNode;
  icon?: IconName;
  subtitle?: ReactNode;
  actions?: ReactNode;
  level?: 2 | 3;
}

export function CardHeader({ title, icon, subtitle, actions, level = 2 }: CardHeaderProps) {
  const Heading = level === 2 ? 'h2' : 'h3';
  return (
    <header className={styles.header}>
      <div>
        <Heading className={styles.title}>
          {icon && <Icon name={icon} size={18} />}
          {title}
        </Heading>
        {subtitle && <p className={styles.subtitle}>{subtitle}</p>}
      </div>
      {actions && <div className={styles.actions}>{actions}</div>}
    </header>
  );
}
