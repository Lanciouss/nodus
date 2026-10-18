const aliases: Record<string, string> = {
  ios: 'apple', ipados: 'apple', macos: 'apple', darwin: 'apple', 'mac os x': 'apple',
  windows: 'windows11', win32: 'windows11', win64: 'windows11', 'windows nt': 'windows11',
  archlinux: 'arch', 'arch linux': 'arch',
};

const known = new Set(['apple', 'windows11', 'arch', 'debian', 'linux', 'ubuntu', 'fedora', 'android']);

export function osLogoId(id?: string, idLike: string[] = []) {
  for (const value of [id, ...idLike]) {
    const key = value?.trim().toLowerCase();
    if (!key) continue;
    const canonical = aliases[key] ?? key;
    if (known.has(canonical)) return canonical;
  }
  return undefined;
}

export function clientOperatingSystem(userAgent: string, platform = '', touchPoints = 0) {
  if (/iPhone|iPad|iPod/i.test(userAgent) || platform === 'MacIntel' && touchPoints > 1) return 'ios';
  if (/Android/i.test(userAgent)) return 'android';
  if (/Windows/i.test(userAgent)) return 'windows';
  if (/Macintosh|Mac OS X/i.test(userAgent)) return 'macos';
  if (/Linux/i.test(userAgent)) return 'linux';
  return undefined;
}
