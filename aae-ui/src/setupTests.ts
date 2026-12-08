import '@testing-library/jest-dom/vitest';

// Node 22+ ships an experimental `localStorage` global that shadows jsdom's and is unusable without a file: give the tests a plain in-memory one.
if (typeof globalThis.localStorage?.clear !== 'function') {
  const data = new Map<string, string>();
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem: (k: string) => data.get(k) ?? null,
      setItem: (k: string, v: string) => void data.set(k, String(v)),
      removeItem: (k: string) => void data.delete(k),
      clear: () => data.clear(),
      key: (i: number) => [...data.keys()][i] ?? null,
      get length() {
        return data.size;
      },
    } satisfies Storage,
  });
}
