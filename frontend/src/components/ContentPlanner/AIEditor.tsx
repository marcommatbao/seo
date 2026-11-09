import React, { useEffect, useState } from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Placeholder from '@tiptap/extension-placeholder';
import CharacterCount from '@tiptap/extension-character-count';
import { BriefData } from './useBriefGenerator';

interface AIEditorProps {
 brief: BriefData | null;
 rawStreamChunk?: string;
 isGenerating?: boolean;
}

export default function AIEditor({ brief, rawStreamChunk, isGenerating }: AIEditorProps) {
 // Translate the structured BriefData into an HTML string for the editor
 const buildHtmlFromBrief = (data: BriefData) => {
 let html = '';
 if (data.title_suggestions?.[0]) html += `<h1>${data.title_suggestions[0]}</h1>`;
 
 if (data.outline && data.outline.length > 0) {
 data.outline.forEach(node => {
 const level = node.type === 'H2' ? 'h2' : (node.type === 'H3' ? 'h3' : 'p');
 html += `<${level}>${node.text || node.type}</${level}>`;
 
 if (node.notes) {
 html += `<p><em>${node.notes}</em></p>`;
 }
 
 if (node.children) {
 node.children.forEach((child: any) => {
 const childLevel = child.type === 'H3' ? 'h3' : 'p';
 html += `<${childLevel}>${child.text || child.type}</${childLevel}>`;
 });
 }
 });
 }
 return html;
 };

 const editor = useEditor({
 immediatelyRender: false,
 extensions: [
 StarterKit,
 Placeholder.configure({
 placeholder: 'Bắt đầu viết nội dung của bạn với AI...',
 }),
 CharacterCount.configure({
 limit: null,
 }),
 ],
 content: brief ? buildHtmlFromBrief(brief) : '',
 editorProps: {
 attributes: {
 class: 'prose prose-invert prose-sm sm:prose-base focus:outline-none min-h-[500px] w-full max-w-none text-gray-300',
 },
 },
 });

 // Effect to update editor content when brief is fully generated
 useEffect(() => {
 if (editor && brief && !isGenerating) {
 editor.commands.setContent(buildHtmlFromBrief(brief));
 }
 }, [brief, editor, isGenerating]);

 if (!editor) return null;

 return (
 <div className="flex flex-col h-full bg-[#1A1D21] border border-gray-800 rounded-xl overflow-hidden shadow-xl">
 {/* TOOLBAR */}
 <div className="flex items-center gap-1 border-b border-gray-800 p-2 bg-[#22262a] sticky top-0 z-10">
 <button
 onClick={() => editor.chain().focus().toggleBold().run()}
 className={`p-2 rounded ${editor.isActive('bold') ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 title="Bold"
 >
 <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M14 12a4 4 0 0 0 0-8H6v8"/><path d="M15 20a4 4 0 0 0 0-8H6v8Z"/></svg>
 </button>
 <button
 onClick={() => editor.chain().focus().toggleItalic().run()}
 className={`p-2 rounded ${editor.isActive('italic') ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 title="Italic"
 >
 <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><line x1="19" x2="10" y1="4" y2="4"/><line x1="14" x2="5" y1="20" y2="20"/><line x1="15" x2="9" y1="4" y2="20"/></svg>
 </button>
 <button
 onClick={() => editor.chain().focus().toggleStrike().run()}
 className={`p-2 rounded ${editor.isActive('strike') ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 title="Strikethrough"
 >
 <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="16" x2="4" y1="4" y2="16"/><line x1="20" x2="8" y1="8" y2="20"/></svg>
 </button>
 
 <div className="w-px h-6 bg-gray-700 mx-1"></div>
 
 <button
 onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}
 className={`p-2 rounded font-bold text-xs ${editor.isActive('heading', { level: 2 }) ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 >
 H2
 </button>
 <button
 onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}
 className={`p-2 rounded font-bold text-xs ${editor.isActive('heading', { level: 3 }) ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 >
 H3
 </button>
 
 <div className="w-px h-6 bg-gray-700 mx-1"></div>
 
 <button
 onClick={() => editor.chain().focus().toggleBulletList().run()}
 className={`p-2 rounded ${editor.isActive('bulletList') ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 >
 <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="8" x2="21" y1="6" y2="6"/><line x1="8" x2="21" y1="12" y2="12"/><line x1="8" x2="21" y1="18" y2="18"/><line x1="3" x2="3.01" y1="6" y2="6"/><line x1="3" x2="3.01" y1="12" y2="12"/><line x1="3" x2="3.01" y1="18" y2="18"/></svg>
 </button>
 <button
 onClick={() => editor.chain().focus().toggleOrderedList().run()}
 className={`p-2 rounded ${editor.isActive('orderedList') ? 'bg-indigo-500/20 text-indigo-400' : 'text-gray-400 hover:bg-gray-700/50 hover:text-white'} transition-colors`}
 >
 <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="10" x2="21" y1="6" y2="6"/><line x1="10" x2="21" y1="12" y2="12"/><line x1="10" x2="21" y1="18" y2="18"/><path d="M4 6h1v4"/><path d="M4 10h2"/><path d="M6 18H4c0-1 2-2 2-3s-1-1.5-2-1"/></svg>
 </button>

 <div className="flex-1"></div>

 {/* Floating Metrics — chỉ hiện số liệu thật. E-E-A-T Score trước đây
 hardcode "98/100" bất kể nội dung viết gì (đứng cạnh số từ THẬT nên
 dễ hiểu nhầm là số đo thật) — bỏ hẳn vì component này không có dữ
 liệu chấm điểm thật để hiển thị lúc đang gõ (chấm điểm thật cần gọi
 API, không tính tức thời client-side được). */}
 {!isGenerating && (
 <div className="flex items-center gap-3 pr-2 border-l border-gray-700 pl-3">
 <div className="text-[11px] font-medium text-gray-400 flex flex-col items-end">
 <span className="text-gray-500">Từ vựng</span>
 <span className="text-gray-300 font-bold">{editor.storage.characterCount.words()} / {brief?.target_word_count || 1500}</span>
 </div>
 </div>
 )}
 </div>

 {/* RAW STREAMING OVERLAY / EDITOR CONTENT */}
 <div className="relative flex-1 bg-[#1A1D21] p-6 lg:p-10 overflow-y-auto">
 {isGenerating && (
 <div className="absolute inset-0 z-20 bg-[#1A1D21]/80 backdrop-blur-sm flex flex-col pt-20 px-10">
 <div className="max-w-2xl text-left font-mono text-sm text-indigo-300/80 leading-relaxed whitespace-pre-wrap">
 {rawStreamChunk || 'Đang chờ dữ liệu AI Streaming...'}
 <span className="animate-pulse">_</span>
 </div>
 </div>
 )}
 <div className="max-w-3xl mx-auto h-full text-base">
 <EditorContent editor={editor} />
 </div>
 </div>
 </div>
 );
}
