import type { AttachmentRejected, RequirementAttachment } from '@/types';
import { api, fetchBlob, upload } from './http';

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;
const req = (projectId: string, ref: string) => `${base(projectId)}/requirements/${encodeURIComponent(ref)}/attachments`;

export const attachmentService = {
  /** The requirement's images. */
  list(projectId: string, ref: string): Promise<RequirementAttachment[]> {
    return api<RequirementAttachment[]>(req(projectId, ref));
  },
  /** PNG / JPEG / GIF / WebP, up to 10 MB each. Files that are not real images come back in `rejected` without failing the others. */
  upload(projectId: string, ref: string, files: File[], caption = ''): Promise<{ uploaded: RequirementAttachment[]; rejected: AttachmentRejected[] }> {
    const form = new FormData();
    files.forEach((f) => form.append('files', f, f.name));
    if (caption) form.append('caption', caption);
    return upload(req(projectId, ref), form);
  },
  setCaption(projectId: string, id: string, caption: string): Promise<RequirementAttachment> {
    return api<RequirementAttachment>(`${base(projectId)}/attachments/${encodeURIComponent(id)}`, { method: 'PATCH', body: { caption } });
  },
  remove(projectId: string, id: string): Promise<void> {
    return api<void>(`${base(projectId)}/attachments/${encodeURIComponent(id)}`, { method: 'DELETE' });
  },
  /** The image (optionally scaled so its longest side is at most `maxDimension`). */
  image(projectId: string, id: string, maxDimension?: number): Promise<Blob> {
    return fetchBlob(`${base(projectId)}/attachments/${encodeURIComponent(id)}/content`, { maxDimension: maxDimension ? String(maxDimension) : undefined });
  },
};
