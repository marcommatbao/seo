import React, { useState } from "react";
import { X, Save, FileEdit, Loader2 } from "lucide-react";
import { toast } from "sonner";

export const TimelineAnnotationModal = ({ 
 workspaceId, 
 site, 
 keyword, 
 onClose,
 onSaved
}: { 
 workspaceId: number;
 site: string;
 keyword: string | null;
 onClose: () => void;
 onSaved: () => void;
}) => {
 const [date, setDate] = useState(() => {
 const today = new Date();
 return today.toISOString().split("T")[0];
 });
 const [description, setDescription] = useState("");
 const [saving, setSaving] = useState(false);

 const handleSave = async () => {
 if (!description.trim()) {
 toast.error("Vui lòng nhập nội dung annotation");
 return;
 }
 setSaving(true);
 try {
 const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? ""}/api/v1/rank-tracker/annotations`, {
 method: "POST",
 headers: { "Content-Type": "application/json" },
 body: JSON.stringify({
 workspace_id: workspaceId,
 site: site,
 keyword: keyword,
 annotation_date: new Date(date).toISOString(),
 description: description
 })
 });
 if (res.ok) {
 toast.success("Thêm timeline annotation thành công");
 onSaved();
 onClose();
 } else {
 toast.error("Lỗi khi thêm annotation");
 }
 } catch (e) {
 console.error(e);
 toast.error("Đã xảy ra lỗi");
 } finally {
 setSaving(false);
 }
 };

 return (
 <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-xl w-full max-w-md p-6 shadow-2xl">
 <div className="flex justify-between items-center mb-6">
 <div className="flex items-center gap-2 font-bold text-white">
 <FileEdit size={18} className="text-violet-400" />
 Add Timeline Annotation
 </div>
 <button onClick={onClose} className="text-gray-400 hover:text-white">
 <X size={20} />
 </button>
 </div>

 <div className="space-y-4 text-sm">
 <div>
 <label className="block text-gray-400 mb-1">Mục tiêu</label>
 <div className="bg-[#111315] p-2 rounded border border-gray-800 text-gray-300">
 {keyword ? `Keyword: ${keyword}` : `Site-wide: ${site}`}
 </div>
 </div>

 <div>
 <label className="block text-gray-400 mb-1">Ngày (Date)</label>
 <input 
 type="date"
 value={date}
 onChange={e => setDate(e.target.value)}
 className="w-full bg-[#111315] border border-gray-700 text-white rounded-lg px-3 py-2 focus:border-violet-500 outline-none"
 />
 <p className="text-[10px] text-gray-500 mt-1">Dấu chấm sự kiện sẽ xuất hiện trên đường sparkline vào đúng ngày này.</p>
 </div>

 <div>
 <label className="block text-gray-400 mb-1">Mô tả (VD: Cập nhật title, disavow link...)</label>
 <textarea
 value={description}
 onChange={e => setDescription(e.target.value)}
 rows={3}
 className="w-full bg-[#111315] border border-gray-700 text-white rounded-lg px-3 py-2 focus:border-violet-500 outline-none resize-none"
 placeholder="Nội dung tối ưu..."
 />
 </div>

 <div className="flex justify-end gap-2 pt-2">
 <button onClick={onClose} className="px-4 py-2 rounded-lg text-gray-400 hover:bg-white/5">
 Hủy
 </button>
 <button disabled={saving} onClick={handleSave} className="flex items-center gap-2 px-4 py-2 bg-violet-600 hover:bg-violet-500 text-white rounded-lg font-medium transition-colors">
 {saving ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />}
 Lưu Annotation
 </button>
 </div>
 </div>
 </div>
 </div>
 );
};
