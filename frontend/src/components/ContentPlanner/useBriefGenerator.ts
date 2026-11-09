import { useState, useCallback } from 'react';

export interface BriefData {
  title_suggestions?: string[];
  meta_description?: string;
  target_word_count?: number;
  reading_level?: string;
  tone_of_voice?: string;
  target_audience?: string;
  search_intent_analysis?: string;
  content_gap?: string[];
  outline?: any[];
  primary_keyword?: string;
  secondary_keywords?: string[];
  lsi_keywords?: string[];
  internal_link_suggestions?: string[];
  external_link_suggestions?: string[];
  cta_suggestion?: string;
  eeat_tips?: string[];
  competitor_insights?: string;
}

export function useBriefGenerator(workspaceId: number, itemId: number) {
  const [isGenerating, setIsGenerating] = useState(false);
  const [progress, setProgress] = useState(0);
  const [step, setStep] = useState<string>('');
  const [brief, setBrief] = useState<BriefData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rawChunk, setRawChunk] = useState<string>('');

  const generateBrief = useCallback(async (data: any) => {
    setIsGenerating(true);
    setProgress(10);
    setStep('Khởi tạo kết nối AI...');
    setError(null);
    setBrief(null);
    setRawChunk('');

    try {
      const API = process.env.NEXT_PUBLIC_API_URL ?? "";
      const endpoint = itemId
        ? `${API}/api/content/items/${itemId}/brief/generate-ai?workspace_id=${workspaceId}`
        : `${API}/api/content/brief/generate?workspace_id=${workspaceId}`;

      const response = await fetch(
        endpoint, 
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(data),
        }
      );

      if (!response.ok) {
        throw new Error('Kết nối tới Content AI thất bại');
      }

      if (!response.body) throw new Error('Trình duyệt không hỗ trợ Streams');

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let done = false;

      while (!done) {
        const { value, done: readerDone } = await reader.read();
        done = readerDone;
        if (value) {
          const chunk = decoder.decode(value, { stream: true });
          const messages = chunk.split('\n\n');
          
          for (const msg of messages) {
            if (msg.trim().startsWith('data: ')) {
              try {
                const eventData = JSON.parse(msg.replace('data: ', '').trim());
                
                if (eventData.event === 'start') {
                  setProgress(30);
                  setStep(`Scrape xong ${eventData.competitors} đối thủ. Bắt đầu generate bằng ${eventData.model}...`);
                } else if (eventData.event === 'chunk') {
                  setRawChunk(prev => prev + eventData.text);
                  setProgress(prev => Math.min(prev + 0.5, 95)); // Tiến trình giả lập
                } else if (eventData.event === 'complete') {
                  setBrief(eventData.brief);
                  setIsGenerating(false);
                  setProgress(100);
                  setStep('Hoàn tất!');
                } else if (eventData.event === 'error') {
                  setError(eventData.message);
                  setIsGenerating(false);
                }
              } catch (e) {
                // Ignore parse errors on incomplete chunk pieces
                console.warn("Parse stream error", e);
              }
            }
          }
        }
      }
      setIsGenerating(false);
    } catch (err: any) {
      setError(err.message || 'Lỗi không xác định khi generate');
      setIsGenerating(false);
    }
  }, [workspaceId, itemId]);

  return { generateBrief, isGenerating, progress, step, brief, error, rawChunk };
}
