import { describe, it, expect } from 'vitest';
import { AxiosError } from 'axios';
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios';
import { RhymeMapError, describeRhymeMapError, toRhymeMapError } from './errors';

function axiosFailure(status: number, data: unknown): AxiosError {
  const config = { headers: {} } as InternalAxiosRequestConfig;
  const response: AxiosResponse = { status, statusText: '', data, headers: {}, config };
  return new AxiosError('Request failed', AxiosError.ERR_BAD_RESPONSE, config, {}, response);
}

describe('toRhymeMapError', () => {
  it('maps the typed map_range_invalid body', () => {
    const e = toRhymeMapError(axiosFailure(422, { detail: { error: 'map_range_invalid', message: 'no words' } }));
    expect(e).toBeInstanceOf(RhymeMapError);
    expect(e).toMatchObject({ kind: 'range_invalid', status: 422, message: 'no words' });
  });

  it('classes other failures by status', () => {
    expect(toRhymeMapError(axiosFailure(404, { detail: 'Snippet not found' }))).toMatchObject({ kind: 'not_found', message: 'Snippet not found' });
    expect(toRhymeMapError(axiosFailure(422, { detail: [{ msg: 'bad' }] }))).toMatchObject({ kind: 'invalid_request', message: 'bad' });
    expect(toRhymeMapError(axiosFailure(500, {}))).toMatchObject({ kind: 'server', status: 500 });
  });

  it('classes a missing response as network, passes RhymeMapError through, wraps the rest', () => {
    const config = { headers: {} } as InternalAxiosRequestConfig;
    expect(toRhymeMapError(new AxiosError('Network Error', AxiosError.ERR_NETWORK, config))).toMatchObject({ kind: 'network', status: null });
    const own = new RhymeMapError('save_failed', 'x');
    expect(toRhymeMapError(own)).toBe(own);
    expect(toRhymeMapError(new Error('boom'))).toMatchObject({ kind: 'unknown', message: 'boom' });
    expect(toRhymeMapError('weird')).toMatchObject({ kind: 'unknown', message: 'weird' });
  });
});

describe('describeRhymeMapError', () => {
  it('gives one line per kind', () => {
    expect(describeRhymeMapError(new RhymeMapError('range_invalid', 'no line with words'))).toBe('Rhyme map failed: those lines cannot be mapped (no line with words).');
    expect(describeRhymeMapError(new RhymeMapError('network', 'Network Error'))).toBe('Rhyme map failed: could not reach the server.');
    expect(describeRhymeMapError(new RhymeMapError('save_failed', 'score does not fit'))).toBe('Rhyme map failed: the edits could not be saved first (score does not fit).');
    expect(describeRhymeMapError(new RhymeMapError('server', ''))).toBe('Rhyme map failed: server error.');
  });
});
