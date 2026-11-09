"use client";
import React, { useState, useRef, useEffect, useCallback } from "react";
import { usePathname } from "next/navigation";
import { markdownBoldToHtml } from "@/lib/sanitize";

const API = process.env.NEXT_PUBLIC_API_URL ?? "";

interface Message {
 id: string;
 role: "user" | "assistant";
 content: string;
 timestamp: Date;
}

interface Suggestion {
 icon: string;
 text: string;
}

export default function AIChatWidget() {
 const [open, setOpen] = useState(false);
 const [messages, setMessages] = useState<Message[]>([]);
 const [input, setInput] = useState("");
 const [loading, setLoading] = useState(false);
 const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
 const messagesEndRef = useRef<HTMLDivElement>(null);
 const inputRef = useRef<HTMLInputElement>(null);
 const pathname = usePathname();

 // Scroll to bottom on new messages
 useEffect(() => {
 messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
 }, [messages]);

 // Focus input when opened
 useEffect(() => {
 if (open) inputRef.current?.focus();
 }, [open]);

 // Fetch contextual suggestions
 useEffect(() => {
 fetch(`${API}/api/v1/ai-chat/suggestions?current_page=${pathname || ""}`)
 .then(r => r.json())
 .then(data => setSuggestions(Array.isArray(data) ? data : []))
 .catch(() => {});
 }, [pathname]);

 const sendMessage = useCallback(async (text: string) => {
 if (!text.trim() || loading) return;

 const userMsg: Message = {
 id: Date.now().toString(),
 role: "user",
 content: text.trim(),
 timestamp: new Date(),
 };
 setMessages(prev => [...prev, userMsg]);
 setInput("");
 setLoading(true);

 // Prepare history
 const history = messages.map(m => ({ role: m.role, content: m.content }));

 // Get workspace_id from localStorage if available
 let wsId: number | undefined;
 try {
 const stored = localStorage.getItem("selected_workspace_id");
 if (stored) wsId = parseInt(stored);
 } catch { /* localStorage blocked (private mode) — workspace stays undefined */ }

 try {
 const res = await fetch(`${API}/api/v1/ai-chat/chat`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 message: text.trim(),
 history,
 workspace_id: wsId || 1,
 current_page: pathname || "",
 }),
 });

 if (!res.ok) throw new Error(`Lỗi ${res.status}`);

 const reader = res.body?.getReader();
 if (!reader) throw new Error("No reader");
 const decoder = new TextDecoder();

 let buffer = "";
 let fullText = "";
 const aiMsgId = (Date.now() + 1).toString();

 // Add placeholder AI message
 setMessages(prev => [...prev, {
 id: aiMsgId,
 role: "assistant",
 content: "",
 timestamp: new Date(),
 }]);

 while (true) {
 const { done, value } = await reader.read();
 if (done) break;
 buffer += decoder.decode(value, { stream: true });

 const lines = buffer.split("\n");
 buffer = lines.pop() || "";

 for (const line of lines) {
 if (!line.startsWith("data: ")) continue;
 try {
 const evt = JSON.parse(line.slice(6));
 if (evt.type === "chunk") {
 fullText += evt.text;
 setMessages(prev =>
 prev.map(m => m.id === aiMsgId ? { ...m, content: fullText } : m)
 );
 } else if (evt.type === "error") {
 setMessages(prev =>
 prev.map(m => m.id === aiMsgId ? { ...m, content: `⚠️ ${evt.text}` } : m)
 );
 }
 } catch { /* skip */ }
 }
 }
 } catch (err: any) {
 setMessages(prev => [...prev, {
 id: (Date.now() + 1).toString(),
 role: "assistant",
 content: `⚠️ Lỗi: ${err.message}`,
 timestamp: new Date(),
 }]);
 } finally {
 setLoading(false);
 }
 }, [loading, messages, pathname]);

 const handleKeyDown = (e: React.KeyboardEvent) => {
 if (e.key === "Enter" && !e.shiftKey) {
 e.preventDefault();
 sendMessage(input);
 }
 };

 const clearChat = () => {
 setMessages([]);
 };

 // Simple markdown renderer for chat
 const renderContent = (text: string) => {
 if (!text) return <span style={{ color: "#888" }}>●●●</span>;
 return text.split("\n").map((line, i) => {
 if (line.startsWith("## ") || line.startsWith("### ")) {
 return <div key={i} style={{ fontWeight: 700, color: "#e2e2e2", margin: "8px 0 4px", fontSize: "13px" }}>{line.replace(/^#+\s/, "")}</div>;
 }
 if (/^\d+\.\s/.test(line)) {
 return <div key={i} style={{ fontWeight: 600, color: "#e2e2e2", margin: "6px 0 2px", fontSize: "13px" }}>{line}</div>;
 }
 if (line.startsWith("- ") || line.startsWith("* ")) {
 return <div key={i} style={{ paddingLeft: "12px", fontSize: "13px", lineHeight: 1.6 }}>• {line.slice(2)}</div>;
 }
 if (line.trim() === "") return <br key={i} />;
 // Bold — sanitized: escapes HTML first, then applies **bold** only
 const bold = markdownBoldToHtml(line);
 return <div key={i} style={{ fontSize: "13px", lineHeight: 1.6 }} dangerouslySetInnerHTML={{ __html: bold }} />;
 });
 };

 return (
 <>
 {/* ── FAB Button ── */}
 <button
 onClick={() => setOpen(o => !o)}
 style={{
 position: "fixed",
 bottom: 24,
 right: 24,
 width: 56,
 height: 56,
 borderRadius: "50%",
 background: open ? "#333" : "linear-gradient(135deg, #7c3aed 0%, #a78bfa 50%, #06b6d4 100%)",
 border: "none",
 cursor: "pointer",
 display: "flex",
 alignItems: "center",
 justifyContent: "center",
 fontSize: 24,
 boxShadow: "0 4px 24px rgba(124,58,237,0.4)",
 transition: "all 0.3s cubic-bezier(0.4,0,0.2,1)",
 transform: open ? "rotate(45deg)" : "rotate(0deg)",
 zIndex: 9999,
 }}
 title="GenSeo AI Chat"
 >
 {open ? "✕" : "🤖"}
 </button>

 {/* ── Chat Panel ── */}
 {open && (
 <div style={{
 position: "fixed",
 bottom: 92,
 right: 24,
 width: 400,
 maxWidth: "calc(100vw - 48px)",
 height: 560,
 maxHeight: "calc(100vh - 120px)",
 background: "#0f0f10",
 border: "1px solid rgba(124,58,237,0.3)",
 borderRadius: "16px",
 display: "flex",
 flexDirection: "column",
 boxShadow: "0 8px 48px rgba(0,0,0,0.6), 0 0 0 1px rgba(124,58,237,0.15)",
 zIndex: 9998,
 animation: "chatSlideUp 0.3s cubic-bezier(0.4,0,0.2,1)",
 overflow: "hidden",
 }}>
 {/* Header */}
 <div style={{
 padding: "12px 16px",
 borderBottom: "1px solid rgba(255,255,255,0.08)",
 display: "flex",
 flexDirection: "column",
 gap: "8px",
 background: "linear-gradient(135deg, rgba(124,58,237,0.15), rgba(6,182,212,0.08))",
 }}>
 <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
 <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
 <div style={{
 width: 32, height: 32, borderRadius: "10px",
 background: "linear-gradient(135deg, #7c3aed, #06b6d4)",
 display: "flex", alignItems: "center", justifyContent: "center",
 fontSize: 16,
 }}>🤖</div>
 <div>
 <div style={{ fontSize: "14px", fontWeight: 700, color: "#e2e2e2" }}>GenSeo AI</div>
 <div style={{ fontSize: "10px", color: "#10b981", display: "flex", alignItems: "center", gap: 4 }}>
 <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#10b981", display: "inline-block" }} />
 Chuyên gia SEO thực chiến
 </div>
 </div>
 </div>
 {messages.length > 0 && (
 <button
 onClick={clearChat}
 style={{
 background: "rgba(255,255,255,0.06)",
 border: "1px solid rgba(255,255,255,0.1)",
 borderRadius: "6px",
 color: "#888",
 fontSize: "11px",
 padding: "4px 8px",
 cursor: "pointer",
 transition: "all 0.2s",
 }}
 onMouseEnter={e => e.currentTarget.style.color = "#fff"}
 onMouseLeave={e => e.currentTarget.style.color = "#888"}
 >🗑 Lần mới</button>
 )}
 </div>
 
 {/* Context Badge */}
 <div style={{
 background: "rgba(0,0,0,0.3)",
 border: "1px solid rgba(6,182,212,0.2)",
 borderRadius: "6px",
 padding: "4px 8px",
 display: "flex",
 alignItems: "center",
 gap: 6,
 fontSize: "10px",
 color: "#a5b4fc",
 }}>
 <span style={{ animation: "pulse 2s infinite" }}>⚡</span>
 <span>Đang phân tích dữ liệu dự án <span style={{ color: "#fff", opacity: 0.5 }}>• Tích hợp Context động</span></span>
 </div>
 </div>

 {/* Messages */}
 <div style={{
 flex: 1,
 overflowY: "auto",
 padding: "12px 14px",
 display: "flex",
 flexDirection: "column",
 gap: 12,
 }}>
 {messages.length === 0 && (
 <div style={{ textAlign: "center", padding: "20px 8px" }}>
 <div style={{ fontSize: 40, marginBottom: 12 }}>🧠</div>
 <div style={{ fontSize: "14px", fontWeight: 700, color: "#e2e2e2", marginBottom: 4 }}>
 Xin chào! Tôi là GenSeo AI
 </div>
 <div style={{ fontSize: "12px", color: "#888", lineHeight: 1.5, marginBottom: 16 }}>
 Trợ lý SEO chuyên nghiệp. Hỏi tôi bất cứ điều gì về SEO!
 </div>
 {/* Suggestions */}
 <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
 {suggestions.map((s, i) => (
 <button
 key={i}
 onClick={() => sendMessage(s.text)}
 style={{
 background: "rgba(255,255,255,0.04)",
 border: "1px solid rgba(255,255,255,0.08)",
 borderRadius: "10px",
 padding: "8px 12px",
 color: "#bbb",
 fontSize: "12px",
 cursor: "pointer",
 textAlign: "left",
 transition: "all 0.2s",
 display: "flex",
 alignItems: "center",
 gap: 8,
 }}
 onMouseEnter={e => { e.currentTarget.style.background = "rgba(124,58,237,0.15)"; e.currentTarget.style.borderColor = "rgba(124,58,237,0.3)"; }}
 onMouseLeave={e => { e.currentTarget.style.background = "rgba(255,255,255,0.04)"; e.currentTarget.style.borderColor = "rgba(255,255,255,0.08)"; }}
 >
 <span>{s.icon}</span> {s.text}
 </button>
 ))}
 </div>
 </div>
 )}

 {messages.map(msg => (
 <div
 key={msg.id}
 style={{
 display: "flex",
 justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
 }}
 >
 <div style={{
 maxWidth: "85%",
 padding: "10px 14px",
 borderRadius: msg.role === "user" ? "14px 14px 4px 14px" : "14px 14px 14px 4px",
 background: msg.role === "user"
 ? "linear-gradient(135deg, #7c3aed, #6d28d9)"
 : "rgba(255,255,255,0.06)",
 border: msg.role === "user" ? "none" : "1px solid rgba(255,255,255,0.08)",
 color: "#e2e2e2",
 fontSize: "13px",
 lineHeight: 1.5,
 wordBreak: "break-word",
 }}>
 {msg.role === "user" ? msg.content : renderContent(msg.content)}
 </div>
 </div>
 ))}

 {loading && messages[messages.length - 1]?.role === "user" && (
 <div style={{ display: "flex", justifyContent: "flex-start" }}>
 <div style={{
 padding: "12px 16px",
 borderRadius: "14px 14px 14px 4px",
 background: "rgba(255,255,255,0.06)",
 border: "1px solid rgba(255,255,255,0.08)",
 }}>
 <div style={{ display: "flex", gap: 4, alignItems: "center" }}>
 <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#a78bfa", animation: "blink 1.2s infinite" }} />
 <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#a78bfa", animation: "blink 1.2s infinite 0.2s" }} />
 <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#a78bfa", animation: "blink 1.2s infinite 0.4s" }} />
 </div>
 </div>
 </div>
 )}

 <div ref={messagesEndRef} />
 </div>

 {/* Input */}
 <div style={{
 padding: "12px 14px",
 borderTop: "1px solid rgba(255,255,255,0.08)",
 display: "flex",
 gap: 8,
 background: "rgba(255,255,255,0.02)",
 }}>
 <input
 ref={inputRef}
 value={input}
 onChange={e => setInput(e.target.value)}
 onKeyDown={handleKeyDown}
 placeholder="Hỏi về SEO..."
 disabled={loading}
 style={{
 flex: 1,
 background: "rgba(255,255,255,0.06)",
 border: "1px solid rgba(255,255,255,0.1)",
 borderRadius: "10px",
 padding: "10px 14px",
 color: "#e2e2e2",
 fontSize: "13px",
 outline: "none",
 }}
 />
 <button
 onClick={() => sendMessage(input)}
 disabled={!input.trim() || loading}
 style={{
 width: 40,
 height: 40,
 borderRadius: "10px",
 background: input.trim() && !loading ? "linear-gradient(135deg, #7c3aed, #06b6d4)" : "#222",
 border: "none",
 cursor: input.trim() && !loading ? "pointer" : "not-allowed",
 fontSize: 16,
 display: "flex",
 alignItems: "center",
 justifyContent: "center",
 transition: "all 0.2s",
 }}
 >
 ▲
 </button>
 </div>
 </div>
 )}

 <style>{`
 @keyframes chatSlideUp {
 from { opacity: 0; transform: translateY(20px) scale(0.95); }
 to { opacity: 1; transform: translateY(0) scale(1); }
 }
 @keyframes blink {
 0%, 100% { opacity: 0.3; }
 50% { opacity: 1; }
 }
 `}</style>
 </>
 );
}
