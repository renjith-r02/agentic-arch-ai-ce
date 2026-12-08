import { Link } from 'react-router-dom';
import { PageHeader } from '@/components/ui';

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" description="The page you were looking for doesn't exist." />
      <Link to="/projects">Go to projects</Link>
    </>
  );
}
