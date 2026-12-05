import { afterEach, describe, expect, it, vi } from 'vitest';
import { voxguardApi, VoxGuardApiError } from '../api/client';

describe('voxguardApi client', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('requests /api/v1/audits with query params and parses response', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          items: [],
          total: 0,
          limit: 10,
          offset: 0,
          compliance_disclaimer: 'Prototype disclaimer',
        }),
        { status: 200, headers: { 'content-type': 'application/json' } }
      )
    );
    vi.stubGlobal('fetch', fetchMock);

    const res = await voxguardApi.listAudits({
      limit: 10,
      offset: 0,
      outcome: 'indeterminate',
    });

    expect(res.total).toBe(0);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/audits?limit=10&offset=0&outcome=indeterminate',
      expect.objectContaining({
        headers: expect.objectContaining({ Accept: 'application/json' }),
      })
    );
  });

  it('throws structured VoxGuardApiError on backend error envelope', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: 'CONVERSATION_ID_CONFLICT',
              message: 'conversation_id already exists with a different payload.',
            },
          }),
          { status: 409, headers: { 'content-type': 'application/json' } }
        )
      )
    );

    await expect(
      voxguardApi.submitAudit({
        conversation_id: 'conv-1',
        metadata: { agent_id: 'AGT-1', queue: 'General', channel: 'inbound_voice' },
        turns: [{ turn_id: 't1', speaker: 'agent', text: 'Hello' }],
      })
    ).rejects.toMatchObject({
      name: 'VoxGuardApiError',
      status: 409,
      code: 'CONVERSATION_ID_CONFLICT',
    });
  });

  it('throws NETWORK_ERROR when fetch rejects', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('Connection refused')));

    try {
      await voxguardApi.getHealth();
      expect.unreachable('Expected VoxGuardApiError');
    } catch (err) {
      expect(err).toBeInstanceOf(VoxGuardApiError);
      expect((err as VoxGuardApiError).code).toBe('NETWORK_ERROR');
    }
  });
});
