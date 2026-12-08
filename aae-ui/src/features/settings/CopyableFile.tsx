import { useState } from 'react';
import { Button } from '@/components/ui';
import styles from './Settings.module.css';

type CopyableFileProps = { path: string; description: string; content: string };

/** A generated file: its path, what it is for, and its text with a Copy button. */
export function CopyableFile({ path, description, content }: CopyableFileProps) {
  const [isCopied, setIsCopied] = useState(false);
  const handleCopy = () => void navigator.clipboard.writeText(content).then(() => setIsCopied(true));

  return (
    <section className={styles.file} aria-label={path}>
      <div className={styles.fileHead}>
        <div>
          <code>{path}</code>
          <p className={styles.muted}>{description}</p>
        </div>
        <Button size="sm" leftIcon="file" onClick={handleCopy} aria-label={`Copy ${path}`}>{isCopied ? 'Copied' : 'Copy'}</Button>
      </div>
      <pre className={styles.fileBody}>{content}</pre>
    </section>
  );
}
