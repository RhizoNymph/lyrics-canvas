/**
 * Typed failures of the rhyme map (POST /api/nlp/rhyme-map): the endpoint's `map_range_invalid` code, status
 * classes, no response (`network`), and `save_failed` when the editor's pending edits could not be saved
 * before asking (the server maps the stored snippet).
 */
import axios from 'axios';
import { parseServerDetail } from '@/lib/tags/serverDetail';
import { isRhymeMapErrorBody } from '@/types/rhymeMap';

export type RhymeMapErrorKind = 'network' | 'not_found' | 'range_invalid' | 'invalid_request' | 'server' | 'save_failed' | 'unknown';

export class RhymeMapError extends Error {
  readonly kind: RhymeMapErrorKind;
  readonly status: number | null;

  constructor(kind: RhymeMapErrorKind, message: string, status: number | null = null) {
    super(message);
    this.name = 'RhymeMapError';
    this.kind = kind;
    this.status = status;
  }
}

function kindForStatus(status: number): RhymeMapErrorKind {
  if (status === 404) return 'not_found';
  if (status === 422 || status === 400) return 'invalid_request';
  return 'server';
}

export function toRhymeMapError(err: unknown): RhymeMapError {
  if (err instanceof RhymeMapError) return err;
  if (axios.isAxiosError(err)) {
    const response = err.response;
    if (response === undefined) return new RhymeMapError('network', err.message || 'Network error');
    const body = (response.data as { detail?: unknown } | null)?.detail;
    if (isRhymeMapErrorBody(body)) return new RhymeMapError('range_invalid', body.message, response.status);
    const detail = parseServerDetail(response.data);
    return new RhymeMapError(kindForStatus(response.status), detail.message ?? err.message, response.status);
  }
  if (err instanceof Error) return new RhymeMapError('unknown', err.message);
  return new RhymeMapError('unknown', String(err));
}

const CAUSES: Readonly<Record<RhymeMapErrorKind, string>> = {
  network: 'could not reach the server',
  not_found: 'the snippet was not found',
  range_invalid: 'those lines cannot be mapped',
  invalid_request: 'the request was rejected',
  server: 'server error',
  save_failed: 'the edits could not be saved first',
  unknown: 'unexpected error',
};

/** One user-facing line. */
export function describeRhymeMapError(error: RhymeMapError): string {
  const detail = error.kind === 'network' || error.message === '' ? '' : ` (${error.message})`;
  return `Rhyme map failed: ${CAUSES[error.kind]}${detail}.`;
}
