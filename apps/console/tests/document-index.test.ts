import { expect, test } from 'vitest';
import { hasIndexedDocuments } from '../src/lib/server/document-index';

test('a parsed replacement uploaded after index activation does not make a stale index usable', () => {
  const index = { ready_at: '2026-10-22T12:00:00Z' };
  expect(hasIndexedDocuments(index, [
    { ingestion_state: 'completed', created_at: '2026-10-22T13:00:00Z' },
  ])).toBe(false);
  expect(hasIndexedDocuments(index, [
    { ingestion_state: 'completed', created_at: '2026-10-22T11:00:00Z' },
  ])).toBe(true);
});
