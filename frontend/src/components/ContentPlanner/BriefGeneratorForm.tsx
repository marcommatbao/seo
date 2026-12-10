import React, { useState, useEffect } from 'react';
import { useBriefGenerator, BriefData } from './useBriefGenerator';
import AIEditor from './AIEditor';
import styles from '@/app/content-planner/ContentPlanner.module.css';

export default function BriefGeneratorForm({ workspaceId, itemId, initialKeyword = '' }: { workspaceId: number, itemId: number, initialKeyword?: string }) {
 const { generateBrief, isGenerating, progress, step, brief, error, rawChunk } = useBriefGenerator(workspaceId, itemId);
 
 const [existingBrief, setExistingBrief] = useState<BriefData | null>(null);

 useEffect(() => {
 const fetchExisting = async () => {
 try {
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 const res = await fetch(`${API}/api/v1/content-planner/items/${itemId}/brief?workspace_id=${workspaceId}`);
 if (res.ok) {
 const data = await res.json();
 setExistingBrief({
 title_suggestions: data.title ? [data.title] : [],
 meta_description: data.meta_description,
 outline: data.outline,
 content_gap: data.faq_items?.map((f: any) => f.question) || [],
 });
 }
 } catch (e) {
 // Safe to ignore if not exists
 }
 };
 if (itemId) fetchExisting();
 }, [itemId, workspaceId]);

 const [formData, setFormData] = useState({
 primary_keyword: initialKeyword,
 content_type: 'blog_post',
 target_audience: 'SEO marketers và chủ doanh nghiệp',
 tone_of_voice: 'professional',
 word_count: 1500,
 funnel_stage: 'tofu',
 search_intent: 'informational',
 language: 'vi'
 });

 const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
 setFormData(prev => ({ ...prev, [e.target.name]: e.target.value }));
 };

 const languageMap: Record<string, string> = {
 vi: 'Tiếng Việt',
 en: 'English',
 };

 const handleSubmit = (e: React.FormEvent) => {
 e.preventDefault();
 if (!formData.primary_keyword) return;

 generateBrief({
 keyword: formData.primary_keyword,
 content_type: formData.content_type,
 funnel_stage: formData.funnel_stage,
 search_intent: formData.search_intent,
 language: languageMap[formData.language] || formData.language,
 word_count: parseInt(formData.word_count.toString(), 10),
 extra_notes: formData.target_audience ? `Đối tượng: ${formData.target_audience}` : '',
 competitor_urls: [],
 });
 };

 const displayBrief = brief || existingBrief;

 return (
 <div className={`${styles.plannerControls} bg-[#111315] rounded-lg p-6 border border-gray-800`}>
 <h2 className="text-xl font-bold text-white mb-6">AI Brief Generator</h2>
 
 <form onSubmit={handleSubmit} className="space-y-4 mb-8">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Từ khoá chính *</label>
 <input
 type="text"
 name="primary_keyword"
 required
 value={formData.primary_keyword}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 placeholder="Ví dụ: cách xây dựng backlink"
 />
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Loại nội dung</label>
 <select
 name="content_type"
 value={formData.content_type}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 >
 <option value="blog_post">Blog Post</option>
 <option value="landing_page">Landing Page</option>
 <option value="product_page">Product Page</option>
 <option value="category_page">Category Page</option>
 <option value="pillar_page">Pillar Page</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Ngôn ngữ</label>
 <select
 name="language"
 value={formData.language}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 >
 <option value="vi">Tiếng Việt</option>
 <option value="en">English</option>
 </select>
 </div>
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Giọng văn (Tone)</label>
 <select
 name="tone_of_voice"
 value={formData.tone_of_voice}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 >
 <option value="professional">Chuyên nghiệp</option>
 <option value="conversational">Gần gũi, thân thiện</option>
 <option value="authoritative">Uy quyền, chuyên gia</option>
 <option value="educational">Giáo dục, hướng dẫn</option>
 </select>
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Search Intent</label>
 <select
 name="search_intent"
 value={formData.search_intent}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 >
 <option value="informational">📖 Thông tin (Informational)</option>
 <option value="commercial">🛒 Thương mại (Commercial)</option>
 <option value="transactional">💳 Giao dịch (Transactional)</option>
 <option value="navigational">🧭 Điều hướng (Navigational)</option>
 </select>
 </div>
 </div>

 <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Số từ mục tiêu</label>
 <input
 type="number"
 name="word_count"
 min={500}
 max={10000}
 value={formData.word_count}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 />
 </div>
 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Giai đoạn Phễu</label>
 <select
 name="funnel_stage"
 value={formData.funnel_stage}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 >
 <option value="tofu">🔍 Đầu phễu (TOFU/Awareness)</option>
 <option value="mofu">🤔 Giữa phễu (MOFU/Consideration)</option>
 <option value="bofu">💰 Cuối phễu (BOFU/Decision)</option>
 </select>
 </div>
 </div>

 <div>
 <label className="block text-[10px] text-gray-500 uppercase tracking-wider mb-1.5 font-medium">Đối tượng mục tiêu</label>
 <input
 type="text"
 name="target_audience"
 value={formData.target_audience}
 onChange={handleChange}
 className="w-full bg-[#1A1D21] border border-gray-700 rounded-lg px-3 py-2.5 text-white text-sm focus:border-blue-500/50 focus:outline-none transition-all"
 placeholder="Ai sẽ đọc bài viết này?"
 />
 </div>

 <button
 type="submit"
 disabled={isGenerating || !formData.primary_keyword}
 className={`w-full py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white 
 ${isGenerating || !formData.primary_keyword ? 'bg-indigo-400 cursor-not-allowed' : 'bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500'} transition-colors`}
 >
 {isGenerating ? `Đang tạo Brief... ${progress}%` : (existingBrief ? 'Tạo lại Brief Khác' : 'Create AI Brief')}
 </button>
 </form>

 {/* ERROR MESSAGE */}
 {error && (
 <div className="mb-6 bg-red-50 border-l-4 border-red-500 p-4">
 <p className="text-red-700">{error}</p>
 </div>
 )}

 {/* GENERATING PROGRESS */}
 {isGenerating && (
 <div className="mb-6">
 <div className="flex justify-between text-sm text-gray-600 mb-1">
 <span>Status: {step}</span>
 <span>{progress}%</span>
 </div>
 <div className="w-full bg-gray-200 rounded-full h-2.5">
 <div className="bg-indigo-600 h-2.5 rounded-full" style={{ width: `${progress}%`, transition: 'width 0.3s ease-in-out' }}></div>
 </div>
 <p className="text-xs text-gray-500 mt-2 italic animate-pulse">AI is currently analyzing intent and generating structures...</p>
 </div>
 )}

 {/* PREVIEW BRIEF (REALTIME OR FINAL) */}
 {(displayBrief?.title_suggestions || displayBrief?.outline || rawChunk) && (
 <div className="mt-8 border-t border-gray-800 pt-6">
 <AIEditor 
 brief={displayBrief || null} 
 rawStreamChunk={rawChunk} 
 isGenerating={isGenerating} 
 />
 </div>
 )}
 </div>
 );
}
