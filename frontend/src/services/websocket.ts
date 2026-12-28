import type { WSPayload } from '../types';

type WSMessageType = keyof WSPayload;

type WSMessage = {
  type: WSMessageType;
  payload: WSPayload[WSMessageType];
  timestamp: number;
};

type EventHandler<T = WSPayload[WSMessageType] | null> = (payload: T) => void;

class WebSocketService {
  private ws: WebSocket | null = null;
  private url: string;
  private handlers: Map<string, EventHandler[]> = new Map();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 10;
  private reconnectDelay = 1000;
  private isManualClose = false;
  private heartbeatInterval: ReturnType<typeof setInterval> | null = null;

  constructor(url: string) {
    this.url = url;
  }

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.isManualClose = false;
    const wsUrl = this.url.startsWith('ws') ? this.url : `ws://${window.location.host.replace(/:\d+/, ':8000')}/ws`;

    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        console.log('[WS] Connected');
        this.reconnectAttempts = 0;
        this.startHeartbeat();
        this.emit('connected', null);
      };

      this.ws.onmessage = (event) => {
        try {
          const msg: WSMessage = JSON.parse(event.data);
          if (msg.type === 'pong') return;
          const handlers = this.handlers.get(msg.type) || [];
          handlers.forEach((h) => h(msg.payload));
        } catch {
          console.warn('[WS] Failed to parse message:', event.data);
        }
      };

      this.ws.onclose = () => {
        console.log('[WS] Disconnected');
        this.stopHeartbeat();
        if (!this.isManualClose) {
          this.reconnect();
        }
      };

      this.ws.onerror = (error) => {
        if (!(error as unknown as { isTrusted?: boolean }).isTrusted) {
          console.warn('[WS] Connection error:', error);
        }
      };
    } catch (e) {
      console.error('[WS] Failed to connect:', e);
      this.reconnect();
    }
  }

  private reconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.log('[WS] Max reconnect attempts reached');
      return;
    }
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts);
    this.reconnectAttempts++;
    console.log(`[WS] Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts})`);
    setTimeout(() => this.connect(), delay);
  }

  disconnect() {
    this.isManualClose = true;
    this.stopHeartbeat();
    this.ws?.close();
    this.ws = null;
  }

  send(type: string, payload: Record<string, unknown>) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ type, payload, timestamp: Date.now() }));
    }
  }

  on(eventType: string, handler: EventHandler) {
    if (!this.handlers.has(eventType)) {
      this.handlers.set(eventType, []);
    }
    this.handlers.get(eventType)!.push(handler);
  }

  off(eventType: string, handler: EventHandler) {
    const handlers = this.handlers.get(eventType);
    if (handlers) {
      this.handlers.set(
        eventType,
        handlers.filter((h) => h !== handler)
      );
    }
  }

  private emit(eventType: string, payload: WSPayload[WSMessageType]) {
    const handlers = this.handlers.get(eventType) || [];
    handlers.forEach((h) => h(payload));
  }

  private startHeartbeat() {
    this.stopHeartbeat();
    this.heartbeatInterval = setInterval(() => {
      this.send('ping', {});
    }, 30000);
  }

  private stopHeartbeat() {
    if (this.heartbeatInterval) {
      clearInterval(this.heartbeatInterval);
      this.heartbeatInterval = null;
    }
  }

  isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';
export const wsService = new WebSocketService(WS_URL);
