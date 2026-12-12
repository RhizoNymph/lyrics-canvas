/**
 * `POST /api/nlp/rhyme-map` (docs/features/rhyme_map.md). Built over an injected axios instance (tests use a
 * mock adapter); `client.ts` binds it to the app instance. Rejects with a `RhymeMapError` only.
 */
import type { AxiosInstance } from 'axios';
import { toRhymeMapError } from '@/lib/rhyme/map/errors';
import type { RhymeMapRequest, RhymeMapResponse } from '@/types/rhymeMap';

export interface RhymeMapApi {
  map(req: RhymeMapRequest): Promise<RhymeMapResponse>;
}

export function createRhymeMapApi(http: AxiosInstance): RhymeMapApi {
  return {
    map: async (req) => {
      try {
        return (await http.post<RhymeMapResponse>('/api/nlp/rhyme-map', req)).data;
      } catch (err) {
        throw toRhymeMapError(err);
      }
    },
  };
}
