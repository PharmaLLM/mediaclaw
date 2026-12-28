const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

export interface StreamEvent {
  type: 'thinking' | 'intent' | 'content' | 'tools_used' | 'suggestions' | 'done' | 'error';
  content?: string;
  intent?: string;
  confidence?: number;
  tools?: Array<{ tool: string; result: unknown }>;
  full_text?: string;
}

export async function streamChat(
  content: string,
  callbacks: {
    onChunk: (chunk: string) => void;
    onThinking: (msg: string) => void;
    onIntent: (intent: string, confidence: number) => void;
    onDone: (fullText: string) => void;
    onError: (error: string) => void;
  },
): Promise<void> {
  try {
    const response = await fetch(`${API_BASE}/api/stream/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ content }),
    });

    if (!response.ok) {
      callbacks.onError(`HTTP ${response.status}: ${response.statusText}`);
      return;
    }

    const reader = response.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const jsonStr = line.slice(6);
        try {
          const event: StreamEvent = JSON.parse(jsonStr);
          switch (event.type) {
            case 'thinking':
              callbacks.onThinking(event.content || '');
              break;
            case 'intent':
              callbacks.onIntent(event.intent || '', event.confidence || 0);
              break;
            case 'content':
              callbacks.onChunk(event.content || '');
              break;
            case 'error':
              callbacks.onError(event.content || 'Unknown error');
              break;
            case 'done':
              callbacks.onDone(event.full_text || '');
              break;
          }
        } catch {
          // Skip malformed JSON lines
        }
      }
    }
  } catch (e) {
    callbacks.onError(String(e));
  }
}