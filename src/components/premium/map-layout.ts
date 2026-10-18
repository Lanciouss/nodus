import type { Device } from '@/domain/devices';
import { deviceTopology } from '@/domain/topology';
import { tokens as t } from '@/theme/tokens';

export function mapLayout(devices: Device[], width: number, availableHeight: number, compact = false) {
  const layout = deviceTopology(devices, width);
  const simple = devices.filter(device => device.controller).length === 1 && layout.nodes.length <= 5
    && layout.nodes.every(node => node.device.controller || node.parentId);
  if (compact) {
    const rows = [...new Set(layout.nodes.map(node => node.y))].sort((a, b) => a - b);
    const height = Math.max(360, availableHeight, 110 + Math.max(0, rows.length - 1) * 140 + 110);
    return { height, nodes: layout.nodes.map(node => ({ ...node,
      y: rows.length === 1 ? height * .5 : rows.length === 2 ? (rows.indexOf(node.y) === 0 ? height * .3 + 10 : height - 110)
        : 110 + rows.indexOf(node.y) * (height - 220) / (rows.length - 1),
    })) };
  }
  const height = Math.max(simple ? Math.min(availableHeight, 560) : availableHeight, layout.height + t.space.huge);
  if (!simple) return { height, nodes: layout.nodes };
  const childRows = [...new Set(layout.nodes.filter(node => !node.device.controller).map(node => node.y))].sort((a, b) => a - b);
  if (childRows.length > 1) {
    return { height: Math.max(height, 470 + (childRows.length - 1) * 160), nodes: layout.nodes.map(node => ({ ...node,
      y: node.device.controller ? 180 : 370 + childRows.indexOf(node.y) * 160,
    })) };
  }
  const maxY = Math.max(...layout.nodes.map(node => node.y), 300);
  return { height, nodes: layout.nodes.map(node => ({ ...node,
    y: height * (.36 + (node.y - 145) / Math.max(155, maxY - 145) * .4),
  })) };
}
