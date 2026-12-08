import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const svc = vi.hoisted(() => ({ list: vi.fn(), upload: vi.fn(), setCaption: vi.fn(), remove: vi.fn(), image: vi.fn() }));
vi.mock('@/services/attachmentService', () => ({ attachmentService: svc }));
const session = vi.hoisted(() => ({ writable: true }));
vi.mock('@/app/SessionContext', () => ({ useSession: () => ({ can: () => session.writable }) }));

import { Attachments } from './Attachments';

const att = (id: string, over = {}) => ({ id, requirementId: 'REQ-AAE-SUB-02', requirementTitle: 'Pay order', filename: `${id}.png`, contentType: 'image/png', size: 2048, width: 800, height: 600, caption: '', createdAt: '2026-11-19T10:00:00+00:00', createdBy: 'ann', scope: 'own', url: `/api/x/${id}`, ...over });
const file = (name: string, type = 'image/png') => new File([new Uint8Array([1, 2, 3])], name, { type });
const open = () => render(<Attachments projectId="aae" reqRef="REQ-AAE-SUB-02" />);

beforeEach(() => {
  vi.clearAllMocks();
  session.writable = true;
  URL.createObjectURL = vi.fn(() => 'blob:fake');
  URL.revokeObjectURL = vi.fn();
  svc.image.mockResolvedValue(new Blob(['x'], { type: 'image/png' }));
  svc.list.mockResolvedValue([att('a1', { caption: 'login' }), att('p1', { scope: 'parent', requirementId: 'REQ-AAE-01', filename: 'overview.png' })]);
});

describe('Attachments', () => {
  it('shows thumbnails with captions, marks inherited images, and can open one full size', async () => {
    open();
    const grid = await screen.findByRole('list', { name: 'Attached images' });
    const items = within(grid).getAllByRole('listitem');
    expect(items).toHaveLength(2);
    expect(items[0]).toHaveTextContent('a1.png');
    expect(items[0]).toHaveTextContent('800×600 · 2 KB');
    const inherited = items[1]!;
    expect(within(inherited).getByText('from the parent requirement')).toBeInTheDocument();
    expect(within(inherited).queryByLabelText('Delete overview.png')).not.toBeInTheDocument();  // an inherited image is edited on its own requirement
    await waitFor(() => expect(svc.image).toHaveBeenCalledWith('aae', 'a1', 360));
    fireEvent.click(screen.getByRole('button', { name: 'View a1.png' }));
    const viewer = await screen.findByRole('dialog', { name: 'a1.png' });
    expect(viewer).toHaveTextContent('login');
    await waitFor(() => expect(svc.image).toHaveBeenCalledWith('aae', 'a1', undefined));
    fireEvent.click(within(viewer).getByRole('button', { name: 'Close' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('uploads chosen images and reports files the server refused', async () => {
    svc.upload.mockResolvedValue({ uploaded: [att('n1')], rejected: [{ filename: 'fake.png', error: 'this is not a readable image', status: 400 }] });
    open();
    const input = await screen.findByLabelText('Choose images');
    fireEvent.change(input, { target: { files: [file('shot.png'), file('fake.png'), file('notes.pdf', 'application/pdf')] } });
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(1));
    expect(svc.upload.mock.calls[0]![2].map((f: File) => f.name)).toEqual(['shot.png', 'fake.png']);  // the PDF never leaves the browser
    expect(await screen.findByRole('alert')).toHaveTextContent('fake.png: this is not a readable image · 1 file(s) skipped: not an image');
    await waitFor(() => expect(svc.list).toHaveBeenCalledTimes(2));  // the list reloads
  });

  it('accepts dropped files and pasted screenshots, and refuses non-images', async () => {
    svc.upload.mockResolvedValue({ uploaded: [att('n1')], rejected: [] });
    open();
    const drop = await screen.findByLabelText(/Attach images/);
    fireEvent.drop(drop, { dataTransfer: { files: [file('dropped.jpg', 'image/jpeg')] } });
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(1));
    expect(svc.upload.mock.calls[0]![2][0].name).toBe('dropped.jpg');
    const pasted = file('image.png');  // the name browsers give clipboard screenshots
    fireEvent.paste(document.body, { clipboardData: { files: [pasted] } });
    fireEvent.paste(document.body, { clipboardData: { files: [] } });  // a text paste: ignored
    await waitFor(() => expect(svc.upload).toHaveBeenCalledTimes(2));
    expect(svc.upload.mock.calls[1]![2][0].name).toMatch(/^screenshot-\d+-1\.png$/);
    fireEvent.drop(drop, { dataTransfer: { files: [file('a.pdf', 'application/pdf')] } });
    expect(await screen.findByRole('alert')).toHaveTextContent('Only PNG, JPEG, GIF and WebP images can be attached.');
    expect(svc.upload).toHaveBeenCalledTimes(2);
  });

  it('edits captions on blur and deletes only after confirmation', async () => {
    svc.setCaption.mockResolvedValue(att('a1'));
    svc.remove.mockResolvedValue(undefined);
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    open();
    const caption = await screen.findByLabelText('Caption of a1.png');
    fireEvent.blur(caption);  // unchanged: nothing is saved
    expect(svc.setCaption).not.toHaveBeenCalled();
    fireEvent.change(caption, { target: { value: 'login screen' } });
    fireEvent.blur(caption);
    await waitFor(() => expect(svc.setCaption).toHaveBeenCalledWith('aae', 'a1', 'login screen'));
    fireEvent.click(screen.getByLabelText('Delete a1.png'));
    expect(confirm).toHaveBeenCalledWith('Delete a1.png?');
    expect(svc.remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText('Delete a1.png'));
    await waitFor(() => expect(svc.remove).toHaveBeenCalledWith('aae', 'a1'));
  });

  it('is read-only without write access to requirements', async () => {
    session.writable = false;
    open();
    await screen.findByRole('list', { name: 'Attached images' });
    expect(screen.queryByLabelText(/Attach images/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Caption of a1.png')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Delete a1.png')).not.toBeInTheDocument();
    expect(screen.getByText('login')).toBeInTheDocument();  // the caption is still shown
  });

  it('explains when there are no images yet', async () => {
    svc.list.mockResolvedValue([]);
    open();
    expect(await screen.findByText('No images attached yet.')).toBeInTheDocument();
  });
});
