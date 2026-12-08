import styles from './Sidebar.module.css';

export function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className={styles.logo}>
      <svg width="34" height="28" viewBox="0 0 34 28" aria-hidden>
        <path d="M11 1 1 27h6.5L14 9.5z" fill="#1463ff" />
        <path d="M15 1h4l10 26h-6.5L17.5 13z" fill="#4c8dff" />
        <path d="M8.5 20h13l-2-5h-9z" fill="#9fc0ff" />
      </svg>
      {!compact && (
        <div>
          <div className={styles.logoTitle}>Agentic Architecture Evolution</div>
          <div className={styles.logoTag}>Build. Standardize. Accelerate.</div>
        </div>
      )}
    </div>
  );
}
