import { useEffect, useId, useState } from 'react';
import type Mermaid from 'mermaid';
import { Button } from '@/components/ui';
import styles from './Diagrams.module.css';

let initialised: Promise<typeof Mermaid> | undefined;

/** Loads Mermaid on first use (it is large) and configures it once. `strict` security level sanitises labels. */
function loadMermaid() {
  initialised ??= import('mermaid').then((m) => {
    m.default.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'neutral', flowchart: { htmlLabels: false, curve: 'basis' }, sequence: { useMaxWidth: true } });
    return m.default;
  });
  return initialised;
}

interface Props {
  source: string;
  title: string;
}

/** Renders Mermaid source as SVG, with view-source / copy / download SVG. Shows the error and the source when it cannot be rendered. */
export function MermaidDiagram({ source, title }: Props) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '');
  const [svg, setSvg] = useState<string>();
  const [error, setError] = useState<string>();
  const [showSource, setShowSource] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setSvg(undefined);
    setError(undefined);
    loadMermaid()
      .then(async (mermaid) => {
        await mermaid.parse(source);
        const out = await mermaid.render(`mmd${uid}${Math.abs(hash(source))}`, source);
        if (!cancelled) setSvg(out.svg);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      });
    return () => {
      cancelled = true;
    };
  }, [source, uid]);

  const download = () => {
    if (!svg) return;
    const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title.replace(/[^\w.-]+/g, '-').toLowerCase()}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className={styles.diagram}>
      {!svg && !error && <p className={styles.muted}>Rendering diagram…</p>}
      {error && (
        <p role="alert" className={styles.renderError}>
          This diagram could not be rendered ({error.split('\n')[0]}). Regenerate the diagrams, or fix the source below.
        </p>
      )}
      {svg && <div className={styles.svg} role="img" aria-label={title} dangerouslySetInnerHTML={{ __html: svg }} />}
      <div className={styles.toolbar}>
        <Button size="sm" onClick={() => setShowSource((s) => !s)} aria-expanded={showSource}>{showSource ? 'Hide source' : 'View source'}</Button>
        <Button size="sm" onClick={() => void navigator.clipboard.writeText(source).then(() => setCopied(true))}>{copied ? 'Copied' : 'Copy Mermaid'}</Button>
        <Button size="sm" onClick={download} disabled={!svg}>Download SVG</Button>
      </div>
      {(showSource || error) && <pre className={styles.source}>{source}</pre>}
    </div>
  );
}

function hash(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
  return h;
}
