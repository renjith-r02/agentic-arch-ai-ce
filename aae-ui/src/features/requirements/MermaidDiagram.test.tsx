import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mm = vi.hoisted(() => ({ initialize: vi.fn(), parse: vi.fn(), render: vi.fn() }));
vi.mock('mermaid', () => ({ default: mm }));

import { MermaidDiagram } from './MermaidDiagram';

beforeEach(() => {
  vi.clearAllMocks();
  mm.parse.mockResolvedValue({ diagramType: 'flowchart-v2' });
  mm.render.mockResolvedValue({ svg: '<svg data-testid="svg"><text>orders</text></svg>' });
});

describe('MermaidDiagram', () => {
  it('renders the SVG, can show and copy the source', async () => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn().mockResolvedValue(undefined) } });
    render(<MermaidDiagram source={'flowchart LR\n a-->b'} title="Component view" />);
    expect(await screen.findByRole('img', { name: 'Component view' })).toBeInTheDocument();
    expect(mm.initialize).toHaveBeenCalledWith(expect.objectContaining({ startOnLoad: false, securityLevel: 'strict' }));
    expect(mm.parse).toHaveBeenCalledWith('flowchart LR\n a-->b');
    expect(screen.queryByText(/a-->b/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'View source' }));
    expect(screen.getByText(/a-->b/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Copy Mermaid' }));
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith('flowchart LR\n a-->b'));
    expect(screen.getByRole('button', { name: 'Download SVG' })).toBeEnabled();
  });

  it('explains when a diagram cannot be rendered and shows its source', async () => {
    mm.parse.mockRejectedValue(new Error('Parse error on line 2'));
    render(<MermaidDiagram source="flowchart LR\n a-->" title="Broken" />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Parse error on line 2');
    expect(screen.getByText(/a-->/)).toBeInTheDocument(); // source is shown so it can be fixed
    expect(screen.getByRole('button', { name: 'Download SVG' })).toBeDisabled();
  });
});
