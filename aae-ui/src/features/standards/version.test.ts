import { describe, expect, it } from 'vitest';
import { bumpVersion } from './version';

describe('bumpVersion', () => {
  it('matches the server rules', () => {
    expect(bumpVersion(null, 'Minor')).toBe('1.0');
    expect(bumpVersion('1.4', 'Major')).toBe('2.0');
    expect(bumpVersion('1.4', 'Minor')).toBe('1.5');
    expect(bumpVersion('1.4', 'Patch')).toBe('1.4.1');
    expect(bumpVersion('1.4.1', 'Patch')).toBe('1.4.2');
  });
});
