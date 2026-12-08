import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ previewImport: vi.fn(), importGrouped: vi.fn() }));
vi.mock('@/services/standardsService', () => ({ standardsService: svc }));

import { RulesPanel } from './RulesPanel';
import type { StandardContent, StandardRule } from '@/types';

const rule = (id: string, title: string, level: StandardRule['level'] = 'Required'): StandardRule => ({ id, title, description: `${title} detail`, level, tags: [] });
const empty = { metadata: { owner: '', appliesTo: '', tags: [] }, notes: '' };

/** A stateful host so the panel behaves as in the page: onChange feeds the content back. */
function Host({ initial, readOnly = false, onChange, grouping, onGrouped }: { initial: StandardRule[]; readOnly?: boolean; onChange: (c: StandardContent) => void; grouping?: boolean; onGrouped?: () => void }) {
  const [content, setContent] = useState<StandardContent>({ ...empty, rules: initial });
  return <RulesPanel content={content} readOnly={readOnly} standardId={grouping ? 'security-python' : 'coding-python'} {...(grouping ? { category: 'security' as const, techStack: 'Python', by: 'Alex', onGrouped } : {})} onChange={(c) => { setContent(c); onChange(c); }} />;
}
const titles = () => screen.queryAllByRole('listitem').map((li) => li.querySelector('strong')?.textContent).filter(Boolean);
const lastTitles = (fn: ReturnType<typeof vi.fn>) => (fn.mock.calls.at(-1)![0] as StandardContent).rules.map((r) => r.title);

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  svc.previewImport.mockResolvedValue({
    method: 'parser', warnings: ['1 introduction line(s) before the first list item were ignored.'],
    rules: [{ title: 'Name tests after behaviour', description: 'tests must say what they check', level: 'Required', exists: false },
            { title: 'Keep functions short', description: 'under 40 lines', level: 'Recommended', exists: false },
            { title: 'Format and lint', description: 'already here', level: 'Required', exists: true }],
  });
});

describe('Import rules from text', () => {
  const openDialog = async (initial = [rule('r1', 'Format and lint')], onChange = vi.fn()) => {
    render(<Host initial={initial} onChange={onChange} />);
    fireEvent.click(screen.getByRole('button', { name: /Import from text/ }));
    return { dialog: await screen.findByRole('dialog', { name: 'Import rules from text' }), onChange };
  };

  it('previews the rules read from the text, leaving the ones already there unticked, and adds the chosen ones to the draft', async () => {
    const { dialog, onChange } = await openDialog();
    expect(within(dialog).getByRole('button', { name: 'Preview rules' })).toBeDisabled();  // nothing pasted yet
    fireEvent.change(within(dialog).getByLabelText('Text'), { target: { value: '1. Name tests after behaviour: ...' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Preview rules' }));
    await waitFor(() => expect(svc.previewImport).toHaveBeenCalledWith('coding-python', '1. Name tests after behaviour: ...', false));
    expect(await within(dialog).findByRole('status')).toHaveTextContent('introduction line');
    expect(within(dialog).getByLabelText('Add rule 1')).toBeChecked();
    expect(within(dialog).getByLabelText('Add rule 3')).not.toBeChecked();
    expect(within(dialog).getByText('already in the standard')).toBeInTheDocument();
    // review: rename one, change a level, drop one
    fireEvent.change(within(dialog).getByLabelText('Title of rule 1'), { target: { value: 'Name tests after what they check' } });
    fireEvent.change(within(dialog).getByLabelText('Level of rule 2'), { target: { value: 'Optional' } });
    expect(within(dialog).getByRole('button', { name: 'Add 2 rules to the draft' })).toBeEnabled();
    fireEvent.click(within(dialog).getByLabelText('Add rule 2'));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Add 1 rule to the draft' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(lastTitles(onChange)).toEqual(['Format and lint', 'Name tests after what they check']);
    const added = (onChange.mock.calls.at(-1)![0] as StandardContent).rules[1]!;
    expect(added).toMatchObject({ description: 'tests must say what they check', level: 'Required', tags: [] });
    expect(added.id).toMatch(/^new-/);  // a client id: the server assigns the real one when the draft is saved
    expect(screen.getByRole('status')).toHaveTextContent('Added 1 imported rule. Save the draft to keep them.');
  });

  it('can replace the existing rules, and asks the model only when told to', async () => {
    const { dialog, onChange } = await openDialog([rule('r1', 'Old one'), rule('r2', 'Old two')]);
    fireEvent.change(within(dialog).getByLabelText('Text'), { target: { value: 'prose' } });
    fireEvent.click(within(dialog).getByLabelText(/Use AI to structure free-form text/));
    expect(within(dialog).getByText(/costs tokens/)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Preview rules' }));
    await waitFor(() => expect(svc.previewImport).toHaveBeenCalledWith('coding-python', 'prose', true));
    fireEvent.click(await within(dialog).findByLabelText('Replace the 2 existing rules instead of adding to them'));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Add 2 rules to the draft' }));  // the 3rd already exists in the standard: unticked
    expect(lastTitles(onChange)).toEqual(['Name tests after behaviour', 'Keep functions short']);
    expect(screen.getByRole('status')).toHaveTextContent('Replaced the rules with 2 imported rules');
  });

  it('loads a text file into the box, shows read errors, and cannot add nothing', async () => {
    const { dialog } = await openDialog([]);
    const file = new File(['- must do x'], 'rules.md', { type: 'text/markdown' });
    Object.defineProperty(file, 'text', { value: async () => '- must do x' });
    fireEvent.change(within(dialog).getByLabelText('Load a text file'), { target: { files: [file] } });
    await waitFor(() => expect(within(dialog).getByLabelText('Text')).toHaveValue('- must do x'));
    svc.previewImport.mockRejectedValueOnce(new Error('AI structuring needs an LLM key (Settings)'));
    fireEvent.click(within(dialog).getByRole('button', { name: 'Preview rules' }));
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('AI structuring needs an LLM key');
    expect(within(dialog).getByRole('button', { name: 'Add rules' })).toBeDisabled();
    svc.previewImport.mockResolvedValueOnce({ method: 'parser', warnings: ['No rules could be read from the text.'], rules: [] });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Preview rules' }));
    expect(await within(dialog).findByText('No rules were found.')).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Add rules' })).toBeDisabled();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('is not offered on a published (read-only) version', () => {
    render(<Host initial={[rule('r1', 'A rule')]} readOnly onChange={vi.fn()} />);
    expect(screen.queryByRole('button', { name: /Import from text/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Delete all/ })).not.toBeInTheDocument();
  });
});

describe('Delete rules', () => {
  it('deletes one rule only after confirmation', () => {
    const onChange = vi.fn();
    render(<Host initial={[rule('r1', 'Keep me'), rule('r2', 'Remove me')]} onChange={onChange} />);
    const menu = () => fireEvent.click(screen.getByRole('button', { name: 'Actions for Remove me' }));
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    menu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Delete' }));
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('Delete the rule "Remove me"?'));
    expect(onChange).not.toHaveBeenCalled();
    expect(titles()).toEqual(['Keep me', 'Remove me']);
    menu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Delete' }));
    expect(lastTitles(onChange)).toEqual(['Keep me']);
    expect(screen.getByRole('status')).toHaveTextContent('Deleted "Remove me".');
  });

  it('deletes all rules after confirming how many, and is disabled when there are none', () => {
    const onChange = vi.fn();
    render(<Host initial={[rule('r1', 'One'), rule('r2', 'Two'), rule('r3', 'Three')]} onChange={onChange} />);
    vi.mocked(window.confirm).mockReturnValueOnce(false);
    fireEvent.click(screen.getByRole('button', { name: 'Delete all rules' }));
    expect(window.confirm).toHaveBeenCalledWith(expect.stringContaining('Delete all 3 rules from this draft?'));
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Delete all rules' }));
    expect(lastTitles(onChange)).toEqual([]);
    expect(screen.getByText('No rules yet.')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Deleted all 3 rules.');
    expect(screen.getByRole('button', { name: 'Delete all rules' })).toBeDisabled();
  });

  describe('grouped by category', () => {
    const mixed = [
      { title: 'Encrypt traffic', description: 'TLS', level: 'Required', category: 'security', exists: false },
      { title: 'Use type hints', description: '', level: 'Recommended', category: 'coding', exists: false },
      { title: 'Cover new code', description: 'unit tests', level: 'Required', category: 'testing', exists: false },
    ];
    const preview = async (onChange = vi.fn(), onGrouped = vi.fn()) => {
      svc.previewImport.mockResolvedValue({ method: 'parser', warnings: [], rules: mixed });
      render(<Host initial={[]} onChange={onChange} grouping onGrouped={onGrouped} />);
      fireEvent.click(screen.getByRole('button', { name: /Import from text/ }));
      const dialog = await screen.findByRole('dialog', { name: 'Import rules from text' });
      fireEvent.change(within(dialog).getByLabelText('Text'), { target: { value: '- a\n- b\n- c' } });
      fireEvent.click(within(dialog).getByRole('button', { name: 'Preview rules' }));
      await within(dialog).findByLabelText('Category of rule 1');
      return { dialog, onChange, onGrouped };
    };

    it('shows the recognised category of each rule, keeps this standard\'s rules here and files the others in their standards', async () => {
      svc.importGrouped.mockResolvedValue({ method: 'reviewed', warnings: [], unplaced: [], groups: [
        { category: 'coding', standardId: 'coding-python', created: false, added: 1, skippedDuplicates: 0, total: 7 },
        { category: 'testing', standardId: 'testing-python', created: true, added: 1, skippedDuplicates: 0, total: 1 }] });
      const { dialog, onChange, onGrouped } = await preview();
      expect(within(dialog).getByLabelText('Category of rule 1')).toHaveValue('security');
      expect(within(dialog).getByLabelText('Category of rule 2')).toHaveValue('coding');
      fireEvent.change(within(dialog).getByLabelText('Category of rule 3'), { target: { value: 'architecture' } });  // the user can correct it
      fireEvent.click(within(dialog).getByRole('button', { name: 'Add 1 here and file 2 in other standards' }));
      await waitFor(() => expect(svc.importGrouped).toHaveBeenCalledWith([
        { title: 'Use type hints', description: '', level: 'Recommended', category: 'coding' },
        { title: 'Cover new code', description: 'unit tests', level: 'Required', category: 'architecture' }], 'Python', 'Alex'));
      await waitFor(() => expect(lastTitles(onChange)).toEqual(['Encrypt traffic']));
      expect(onGrouped).toHaveBeenCalled();
      expect(screen.getByRole('status')).toHaveTextContent('Filed 1 in coding (coding-python), 1 in testing (testing-python) as drafts.');
    });

    it('can be switched off: every rule goes into this standard', async () => {
      const { dialog, onChange } = await preview();
      fireEvent.click(within(dialog).getByLabelText(/Group automatically/));
      expect(within(dialog).queryByLabelText('Category of rule 1')).not.toBeInTheDocument();
      fireEvent.click(within(dialog).getByRole('button', { name: 'Add 3 rules to the draft' }));
      await waitFor(() => expect(lastTitles(onChange)).toEqual(['Encrypt traffic', 'Use type hints', 'Cover new code']));
      expect(svc.importGrouped).not.toHaveBeenCalled();
    });

    it('keeps the dialog open and shows the error when filing fails', async () => {
      svc.importGrouped.mockRejectedValue(new Error('boom'));
      const { dialog, onChange } = await preview();
      fireEvent.click(within(dialog).getByRole('button', { name: /file 2 in other standards/ }));
      expect(await within(dialog).findByRole('alert')).toHaveTextContent('boom');
      expect(onChange).not.toHaveBeenCalled();
    });
  });
});
