"use client";
import { useState, useRef, useCallback } from "react";

const API = process.env.NEXT_PUBLIC_API_URL
  ?? "";

type Phase =
  | "idle"
  | "writing"
  | "generating_images"
  | "uploading"
  | "converting"
  | "done"
  | "error";

interface GenerateState {
  phase:          Phase;
  wordCount:      number;
  wordTarget:     number;
  imagesNeeded:   number;
  imagesDone:     number;
  uploadedCount:  number;
  errorMsg:       string;
  streamPreview:  string;  // live markdown preview
}

interface GenerateOptions {
  title:           string;
  primary_keyword: string;
  outline:         any[];
  word_count?:     number;
  secondary_kws?:  string[];
  lsi_kws?:        string[];
  tone?:           string;
  target_audience?:string;
  language?:       string;
  meta_description?:string;
  extra_notes?:    string;
  generate_images?:boolean;
  upload_to_wp?:   boolean;
  workspace_id:    string;
}

export function useGenerateArticle(
  onArticleReady: (tiptap: any, meta: any) => void,
) {
  const abortRef = useRef<AbortController | undefined>(undefined);
  const [state, setState] =
    useState<GenerateState>({
      phase:         "idle",
      wordCount:     0,
      wordTarget:    1500,
      imagesNeeded:  0,
      imagesDone:    0,
      uploadedCount: 0,
      errorMsg:      "",
      streamPreview: "",
    });

  const generate = useCallback(
    async (opts: GenerateOptions) => {
      abortRef.current?.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;

      setState({
        phase:         "writing",
        wordCount:     0,
        wordTarget:    opts.word_count || 1500,
        imagesNeeded:  0,
        imagesDone:    0,
        uploadedCount: 0,
        errorMsg:      "",
        streamPreview: "",
      });

      try {
        const res = await fetch(
          `${API}/api/content/ai/generate-article`
          + `?workspace_id=${opts.workspace_id}`,
          {
            method:  "POST",
            signal:  ctrl.signal,
            headers: { "Content-Type": "application/json" },
            body:    JSON.stringify(opts),
          }
        );
        if (!res.ok) throw new Error(await res.text());

        const reader  = res.body!.getReader();
        const decoder = new TextDecoder();
        let   buffer  = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const lines = buffer.split("\n");
          buffer = lines.pop() || "";

          for (const line of lines) {
            if (!line.startsWith("data: ")) continue;
            try {
              const data = JSON.parse(line.slice(6));
              _handleEvent(data, setState, onArticleReady);
            } catch { /* partial SSE frame — skip */ }
          }
        }
      } catch (e: any) {
        if (e.name !== "AbortError") {
          setState(s => ({
            ...s,
            phase:    "error",
            errorMsg: e.message,
          }));
        }
      }
    },
    [onArticleReady]
  );

  const cancel = useCallback(() => {
    abortRef.current?.abort();
    setState(s => ({ ...s, phase: "idle" }));
  }, []);

  return { state, generate, cancel };
}


function _handleEvent(
  data:          any,
  setState:      React.Dispatch<React.SetStateAction<GenerateState>>,
  onArticleReady:(tiptap: any, meta: any) => void,
) {
  switch (data.event) {

    case "writing_start":
      setState(s => ({
        ...s,
        phase:      "writing",
        wordTarget: data.word_target,
      }));
      break;

    case "writing_chunk":
      setState(s => ({
        ...s,
        wordCount:     data.word_count,
        streamPreview: s.streamPreview + data.text,
      }));
      break;

    case "writing_done":
      setState(s => ({
        ...s,
        wordCount:    data.word_count,
        imagesNeeded: data.images_needed,
        phase:        data.images_needed > 0
          ? "generating_images"
          : "converting",
      }));
      break;

    case "images_start":
      setState(s => ({
        ...s,
        phase:        "generating_images",
        imagesNeeded: data.count,
      }));
      break;

    case "image_ready":
      setState(s => ({
        ...s,
        imagesDone: s.imagesDone + 1,
      }));
      break;

    case "upload_start":
      setState(s => ({
        ...s, phase: "uploading",
      }));
      break;

    case "upload_image_done":
      setState(s => ({
        ...s,
        uploadedCount: s.uploadedCount + 1,
      }));
      break;

    case "upload_done":
      setState(s => ({
        ...s,
        uploadedCount: data.uploaded,
        phase:         "converting",
      }));
      break;

    case "article_ready":
      setState(s => ({
        ...s,
        phase:     "done",
        wordCount: data.word_count,
        imagesDone:data.images_done,
      }));
      onArticleReady(data.tiptap, {
        markdown:   data.markdown,
        image_map:  data.image_map,
        links:      data.links,
        word_count: data.word_count,
      });
      break;

    case "error":
      setState(s => ({
        ...s,
        phase:    "error",
        errorMsg: data.message,
      }));
      break;
  }
}
