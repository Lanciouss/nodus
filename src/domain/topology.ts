import type { Device } from './devices';

export type TopologyNode = { device: Device; x: number; y: number; parentId: string | null };
export function deviceTopology(devices: Device[], width: number): { nodes: TopologyNode[]; height: number } {
  const columns = Math.max(1, Math.min(4, Math.floor(width / 130)));
  const nodes: TopologyNode[] = [];
  const hubs = devices.filter(device => device.controller);
  let top = 145;
  for (const hub of hubs) {
    nodes.push({ device: hub, x: width / 2, y: top, parentId: null });
    const children = devices.filter(device => !device.controller && device.controllerId === hub.id);
    const count = Math.min(columns, children.length);
    children.forEach((device, i) => nodes.push({ device, x: width * ((i % columns) + .5) / count,
      y: top + 155 + Math.floor(i / columns) * 130, parentId: hub.id }));
    top += 170 + Math.ceil(children.length / columns) * 130;
  }
  const detached = devices.filter(device => !device.controller && !hubs.some(hub => hub.id === device.controllerId));
  detached.forEach((device, i) => nodes.push({ device, x: width * ((i % columns) + .5) / Math.min(columns, detached.length),
    y: top + Math.floor(i / columns) * 130, parentId: null }));
  return { nodes, height: Math.max(360, ...nodes.map(node => node.y + 100)) };
}
