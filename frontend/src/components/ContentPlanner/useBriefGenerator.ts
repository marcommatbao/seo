import { requestBriefGeneration } from '@/lib/briefGeneration';
import { readAuthoringStream, STREAM_WAIT_MESSAGE } from '@/lib/authoringWorkflow';
import { useState, useCallback, useRef, useEffect } from 'react';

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
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, [workspaceId, itemId]);
  const [isGenerating, setIsGenerating] = useState(false);
  const [progress, setProgress] = useState(0);
  const [step, setStep] = useState<string>('');
  const [brief, setBrief] = useState<BriefData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rawChunk, setRawChunk] = useState<string>('');

  const generateBrief = useCallback(async (data: any) => {
    if (active.current) return;
    if (!workspaceId) { setError("Hãy chọn workspace."); return; }
    const controller = new AbortController(); active.current = controller;
    const deadline = setTimeout(() => controller.abort(), 120000);
    const idle = setTimeout(() => controller.abort(), 60000);
    setIsGenerating(true);
    setProgress(10);
    setStep('Khởi tạo kết nối AI...');
    setError(null);
    setRawChunk('');

    try {
      const API = process.env.NEXT_PUBLIC_API_URL ?? "";
      const endpoint = itemId
        ? `${API}/api/content/items/${itemId}/brief/generate-ai?workspace_id=${workspaceId}`
        : `${API}/api/content/brief/generate?workspace_id=${workspaceId}`;

      const response = await requestBriefGeneration(endpoint, data, controller.signal);
      if (!response) return;

      clearTimeout(idle);
      await readAuthoringStream(response, controller, eventData => {
        if (active.current !== controller) return;
        if (eventData.event === 'chunk') setRawChunk(prev => prev + eventData.text);
        if (eventData.event === 'complete') { setBrief(eventData.brief); setProgress(100); setStep('Hoàn tất!'); }
      });
    } catch (err: any) {
      if (active.current === controller) setError(controller.signal.aborted ? STREAM_WAIT_MESSAGE : err.message);
    } finally {
      clearTimeout(deadline); clearTimeout(idle);
      if (active.current === controller) { active.current = null; setIsGenerating(false); }
    }
  }, [workspaceId, itemId]);

  return { generateBrief, isGenerating, progress, step, brief, error, rawChunk };
}
