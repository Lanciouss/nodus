export type OwnerSession = { baseUrl: string; controllerId: string; tokenId: string; token: string; username: string; expiresAt: number };
export function parseOwnerSession(value: unknown): OwnerSession {
  const session = value as OwnerSession;
  if (!session || typeof session.baseUrl !== 'string' || typeof session.controllerId !== 'string' || !/^[a-zA-Z0-9_-]{1,80}$/.test(session.controllerId)
    || typeof session.tokenId !== 'string' || !/^[a-f0-9]{16}$/.test(session.tokenId) || typeof session.token !== 'string' || !/^[a-zA-Z0-9_-]{40,64}$/.test(session.token)
    || typeof session.username !== 'string' || !/^[a-zA-Z0-9_.-]{1,64}$/.test(session.username) || !Number.isFinite(session.expiresAt)) throw new Error('The controller returned an invalid account session.');
  const url = new URL(session.baseUrl);
  if (url.origin !== session.baseUrl || url.username || url.password || !(url.protocol === 'https:' || url.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname))) throw new Error('Use the private HTTPS controller app address.');
  return { baseUrl: session.baseUrl, controllerId: session.controllerId, tokenId: session.tokenId, token: session.token, username: session.username, expiresAt: session.expiresAt };
}
