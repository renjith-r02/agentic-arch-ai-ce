import { Link } from 'react-router-dom';
import { Card, PageHeader } from '@/components/ui';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';

/** Stand-in for sections that are in the navigation but not yet designed. */
export default function PlaceholderPage({ title }: { title: string }) {
  useDocumentTitle(title);
  return (
    <>
      <PageHeader title={title} description="This section is coming soon." />
      <Card>
        <p>
          No designs exist for <strong>{title}</strong> yet. Start from <Link to="/projects">Projects</Link>,{' '}
          <Link to="/requirements">Requirements</Link> or <Link to="/standards">Standards</Link>.
        </p>
      </Card>
    </>
  );
}
