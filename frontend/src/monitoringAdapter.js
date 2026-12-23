import { demoSnapshot } from './mockData.js';

/** Read-only monitoring boundary. Supply a future GET-only source here. */
export class MonitoringAdapter {
  async getSnapshot() { throw new Error('Implement a read-only monitoring source.'); }
}

/** Demo source; never represents actual agent execution. */
export class DemoMonitoringAdapter extends MonitoringAdapter {
  async getSnapshot() {
    await new Promise(resolve => setTimeout(resolve, 350));
    return structuredClone(demoSnapshot);
  }
}

/** Future adapter contract: GET /monitoring/snapshot; map its response to this UI model. */
export class HttpMonitoringAdapter extends MonitoringAdapter {
  constructor(baseUrl) { super(); this.baseUrl = baseUrl.replace(/\/$/, ''); }
  async getSnapshot() {
    const response = await fetch(`${this.baseUrl}/monitoring/snapshot`, { method: 'GET', headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Monitoring request failed (${response.status}).`);
    return response.json();
  }
}

export const monitoringAdapter = new DemoMonitoringAdapter();
