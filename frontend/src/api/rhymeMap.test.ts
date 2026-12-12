import { describe, it, expect } from 'vitest';
import axios, { AxiosError } from 'axios';
import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from 'axios';
import { createRhymeMapApi } from './rhymeMap';
import { RhymeMapError } from '@/lib/rhyme/map/errors';
import { buildMapRequest, DEFAULT_MAP_OPTIONS } from '@/lib/rhyme/map/options';
import { mgroup, mmember, mresponse } from '@/lib/rhyme/map/fixtures';

function harness(respond: (config: InternalAxiosRequestConfig) => { status: number; data: unknown } | 'network') {
  const seen: { method?: string; url?: string; body: unknown }[] = [];
  const adapter: AxiosAdapter = async (config) => {
    seen.push({ method: config.method, url: config.url, body: JSON.parse(String(config.data)) });
    const r = respond(config);
    if (r === 'network') throw new AxiosError('Network Error', AxiosError.ERR_NETWORK, config);
    const response: AxiosResponse = { status: r.status, statusText: '', data: r.data, headers: {}, config };
    if (r.status >= 400) throw new AxiosError('Request failed', AxiosError.ERR_BAD_RESPONSE, config, {}, response);
    return response;
  };
  return { api: createRhymeMapApi(axios.create({ adapter })), seen };
}

const target = { canvasId: 'c1', snippetId: 'sn', lineStart: 0, lineEnd: 2 };

describe('rhymeMapApi', () => {
  it('POSTs the request and returns the body', async () => {
    const body = mresponse(0, ['cat sat', 'hat'], [mgroup(0, [mmember(0, 0, 1, [0]), mmember(1, 0, 1, [0])])]);
    const { api, seen } = harness(() => ({ status: 200, data: body }));
    const req = buildMapRequest(target, { ...DEFAULT_MAP_OPTIONS, match: 'prefix', prefixMode: 'spelling' });
    await expect(api.map(req)).resolves.toEqual(body);
    expect(seen).toEqual([{ method: 'post', url: '/api/nlp/rhyme-map', body: req }]);
    expect(seen[0].body).toMatchObject({ match: 'prefix', prefix_mode: 'spelling', min_score: 0.75 });
  });

  it('rejects map_range_invalid as a typed range error', async () => {
    const { api } = harness(() => ({ status: 422, data: { detail: { error: 'map_range_invalid', message: 'lines 0-0 have no words' } } }));
    const e = await api.map(buildMapRequest(target, DEFAULT_MAP_OPTIONS)).catch((x: unknown) => x);
    expect(e).toBeInstanceOf(RhymeMapError);
    expect(e).toMatchObject({ kind: 'range_invalid', status: 422, message: 'lines 0-0 have no words' });
  });

  it('rejects 404 and network failures with typed errors', async () => {
    const notFound = harness(() => ({ status: 404, data: { detail: 'Snippet not found' } }));
    await expect(notFound.api.map(buildMapRequest(target, DEFAULT_MAP_OPTIONS))).rejects.toMatchObject({ kind: 'not_found', status: 404 });
    const net = harness(() => 'network');
    await expect(net.api.map(buildMapRequest(target, DEFAULT_MAP_OPTIONS))).rejects.toMatchObject({ kind: 'network', status: null });
  });
});
