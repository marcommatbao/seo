"use client";

import React, { useState, useEffect } from "react";
import { useAuth } from "@/hooks/useAuth";
import { UserCog, Plus, Shield, User, Lock, Mail, Activity, Trash2, Edit } from "lucide-react";
import { toast } from "sonner";

interface UserModel {
 id: number;
 email: string;
 display_name: string;
 role: string;
 is_active: boolean;
 login_count: number;
 last_login: string | null;
 created_at: string;
}

export default function UserManagementPage() {
 const API = process.env.NEXT_PUBLIC_API_URL ?? "";
 const { user, getToken } = useAuth();
 const [users, setUsers] = useState<UserModel[]>([]);
 const [loading, setLoading] = useState(true);
 const [showAddModal, setShowAddModal] = useState(false);

 // Form State
 const [email, setEmail] = useState("");
 const [displayName, setDisplayName] = useState("");
 const [password, setPassword] = useState("");
 const [role, setRole] = useState("editor");

 // Edit Form State
 const [editingUser, setEditingUser] = useState<UserModel | null>(null);
 const [editEmail, setEditEmail] = useState("");
 const [editDisplayName, setEditDisplayName] = useState("");
 const [editPassword, setEditPassword] = useState("");
 const [editRole, setEditRole] = useState("editor");
 const [editIsActive, setEditIsActive] = useState(true);

 useEffect(() => {
 fetchUsers();
 }, []);

 const fetchUsers = async () => {
 try {
 const res = await fetch(`${API}/api/v1/auth/users`, {
 headers: { "Authorization": `Bearer ${getToken()}` }
 });
 if (res.ok) {
 setUsers(await res.json());
 }
 } catch (err) {
 toast.error("Không thể tải danh sách người dùng");
 } finally {
 setLoading(false);
 }
 };

 const handleAddUser = async (e: React.FormEvent) => {
 e.preventDefault();
 const res = await fetch(`${API}/api/v1/auth/register`, {
 method: "POST",
 headers: { 
 "Content-Type": "application/json",
 "Authorization": `Bearer ${getToken()}`
 },
 body: JSON.stringify({
 email, display_name: displayName, password, role, is_active: true, workspace_ids: []
 })
 });
 
 if (res.ok) {
 toast.success("Thêm người dùng thành công");
 setShowAddModal(false);
 setEmail(""); setDisplayName(""); setPassword("");
 fetchUsers();
 } else {
 const data = await res.json();
 toast.error(data.detail || "Lỗi khi thêm người dùng");
 }
 };

 const openEditModal = (u: UserModel) => {
 setEditingUser(u);
 setEditEmail(u.email);
 setEditDisplayName(u.display_name);
 setEditPassword(""); // leaving empty means no change
 setEditRole(u.role);
 setEditIsActive(u.is_active);
 };

 const handleEditUser = async (e: React.FormEvent) => {
 e.preventDefault();
 if (!editingUser) return;
 
 const body: any = {
 email: editEmail,
 display_name: editDisplayName,
 role: editRole,
 is_active: editIsActive
 };
 if (editPassword) body.password = editPassword;

 const res = await fetch(`${API}/api/v1/auth/users/${editingUser.id}`, {
 method: "PATCH",
 headers: { 
 "Content-Type": "application/json",
 "Authorization": `Bearer ${getToken()}`
 },
 body: JSON.stringify(body)
 });
 
 if (res.ok) {
 toast.success("Cập nhật người dùng thành công");
 setEditingUser(null);
 fetchUsers();
 } else {
 const data = await res.json();
 toast.error(data.detail || "Lỗi khi cập nhật người dùng");
 }
 };

 const handleDelete = async (id: number) => {
 if (!confirm("Chắc chắn muốn xóa user này?")) return;
 const res = await fetch(`${API}/api/v1/auth/users/${id}`, {
 method: "DELETE",
 headers: { "Authorization": `Bearer ${getToken()}` }
 });
 if (res.ok) {
 toast.success("Đã xóa người dùng");
 fetchUsers();
 } else {
 const data = await res.json();
 toast.error(data.detail || "Lỗi khi xóa");
 }
 };

 if (user?.role !== "superadmin" && user?.role !== "admin") {
 return <div className="p-6 text-white">Bạn không có quyền truy cập trang này.</div>;
 }

 return (
 <div className="min-h-screen bg-[#111315] text-gray-300 p-3 md:p-6 space-y-6 pt-20">
 <div className="flex justify-between items-center bg-[#1A1D21] border border-gray-800 p-6 rounded-2xl">
 <div>
 <h1 className="text-xl md:text-2xl font-bold text-white flex items-center gap-3">
 <UserCog size={24} className="text-violet-500" /> User Management
 </h1>
 <p className="text-gray-500 text-sm mt-1">Quản lý tài khoản Internal (Team & Admin)</p>
 </div>
 <button 
 onClick={() => setShowAddModal(true)}
 className="bg-violet-600 hover:bg-violet-500 text-white font-bold py-2.5 px-4 rounded-xl flex items-center gap-2 transition-colors cursor-pointer"
 >
 <Plus size={16} /> Thêm User Mới
 </button>
 </div>

 <div className="bg-[#1A1D21] border border-gray-800 rounded-2xl overflow-hidden">
 <div className="overflow-x-auto">
 <table className="w-full text-sm text-left">
 <thead className="bg-[#111315]/50 border-b border-gray-800 text-gray-500 text-xs">
 <tr>
 <th className="px-6 py-4 font-medium">Người dùng</th>
 <th className="px-6 py-4 font-medium">Vai trò</th>
 <th className="px-6 py-4 font-medium">Trạng thái</th>
 <th className="px-6 py-4 font-medium">Đăng nhập lân cuối</th>
 <th className="px-6 py-4 font-medium text-right">Thao tác</th>
 </tr>
 </thead>
 <tbody className="divide-y divide-gray-800/50">
 {users.map(u => (
 <tr key={u.id} className="hover:bg-[#111315]/30 transition-colors">
 <td className="px-6 py-4">
 <div className="flex items-center gap-3">
 <div className="w-9 h-9 rounded-full bg-violet-600/20 text-violet-500 flex items-center justify-center font-bold text-xs ring-1 ring-violet-500/30">
 {u.display_name.substring(0, 2).toUpperCase()}
 </div>
 <div>
 <div className="text-white font-medium flex items-center gap-2">
 {u.display_name} 
 {u.role === "superadmin" && <Shield size={12} className="text-amber-500" />}
 </div>
 <div className="text-xs text-gray-500 flex items-center gap-1"><Mail size={10} /> {u.email}</div>
 </div>
 </div>
 </td>
 <td className="px-6 py-4">
 <span className={`px-2.5 py-1 text-[10px] font-bold rounded-lg border
 ${u.role === 'superadmin' ? 'bg-amber-500/10 text-amber-500 border-amber-500/20' : 
 u.role === 'admin' ? 'bg-violet-500/10 text-violet-400 border-violet-500/20' :
 'bg-cyan-500/10 text-cyan-400 border-cyan-500/20'}`}>
 {u.role.toUpperCase()}
 </span>
 </td>
 <td className="px-6 py-4">
 {u.is_active ? 
 <span className="flex items-center gap-1.5 text-xs text-emerald-400"><div className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> Active</span> : 
 <span className="flex items-center gap-1.5 text-xs text-red-400"><div className="w-1.5 h-1.5 rounded-full bg-red-400" /> Bị khóa</span>}
 </td>
 <td className="px-6 py-4">
 <div className="text-xs text-gray-400">
 {u.last_login ? new Date(u.last_login).toLocaleString('vi-VN') : "Chưa từng đăng nhập"}
 </div>
 <div className="text-[10px] text-gray-600 flex items-center gap-1 mt-0.5"><Activity size={10} /> {u.login_count} logins</div>
 </td>
 <td className="px-6 py-4 text-right flex items-center justify-end gap-2">
 <button onClick={() => openEditModal(u)} className="p-2 bg-gray-800 text-gray-400 hover:text-white hover:bg-gray-700 rounded-lg transition-colors cursor-pointer" title="Chỉnh sửa"><Edit size={14} /></button>
 {u.role !== 'superadmin' && u.id !== user?.id && (
 <button onClick={() => handleDelete(u.id)} className="p-2 bg-red-500/10 text-red-500 hover:bg-red-500 hover:text-white rounded-lg transition-colors" title="Xóa"><Trash2 size={14} /></button>
 )}
 </td>
 </tr>
 ))}
 </tbody>
 </table>
 </div>
 </div>

 {/* Add User Modal */}
 {showAddModal && (
 <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/60 backdrop-blur-sm">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-3xl p-6 w-full max-w-md shadow-2xl relative">
 <h3 className="text-white font-bold text-lg mb-5 flex items-center gap-2"><User size={18} className="text-violet-500" /> Thêm người dùng nội bộ</h3>
 
 <form onSubmit={handleAddUser} className="space-y-4">
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Tên hiển thị</label>
 <input required value={displayName} onChange={e=>setDisplayName(e.target.value)} type="text" className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none" placeholder="Nguyễn Văn A" />
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Email</label>
 <input required value={email} onChange={e=>setEmail(e.target.value)} type="email" className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none" placeholder="user@genseo.ai" />
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Mật khẩu</label>
 <div className="relative">
 <Lock size={14} className="absolute left-3 top-3 text-gray-500" />
 <input required value={password} onChange={e=>setPassword(e.target.value)} type="password" minLength={6} className="w-full bg-[#111315] border border-gray-700 rounded-xl pl-9 pr-4 py-2 text-white focus:border-violet-500 focus:outline-none" placeholder="••••••••" />
 </div>
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Vai trò (Role)</label>
 <select value={role} onChange={e=>setRole(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none">
 <option value="editor">Editor (Viết bài, xem data)</option>
 <option value="admin">Admin (Toàn quyền quản trị cơ bản)</option>
 <option value="viewer">Viewer (Chỉ xem)</option>
 </select>
 </div>

 <div className="flex justify-end gap-3 mt-6">
 <button type="button" onClick={() => setShowAddModal(false)} className="px-4 py-2 text-sm text-gray-400 hover:text-white transition-colors cursor-pointer">Hủy</button>
 <button type="submit" className="px-5 py-2 text-sm font-bold bg-violet-600 hover:bg-violet-500 text-white rounded-xl transition-colors cursor-pointer">Tạo User</button>
 </div>
 </form>
 </div>
 </div>
 )}

 {/* Edit User Modal */}
 {editingUser && (
 <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/60 backdrop-blur-sm">
 <div className="bg-[#1A1D21] border border-gray-800 rounded-3xl p-6 w-full max-w-md shadow-2xl relative">
 <h3 className="text-white font-bold text-lg mb-5 flex items-center gap-2"><UserCog size={18} className="text-violet-500" /> Chỉnh sửa người dùng</h3>
 
 <form onSubmit={handleEditUser} className="space-y-4">
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Tên hiển thị</label>
 <input required value={editDisplayName} onChange={e=>setEditDisplayName(e.target.value)} type="text" className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none" />
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Email</label>
 <input required value={editEmail} onChange={e=>setEditEmail(e.target.value)} type="email" className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none" />
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Mật khẩu mới (để trống nếu không đổi)</label>
 <div className="relative">
 <Lock size={14} className="absolute left-3 top-3 text-gray-500" />
 <input value={editPassword} onChange={e=>setEditPassword(e.target.value)} type="password" minLength={6} className="w-full bg-[#111315] border border-gray-700 rounded-xl pl-9 pr-4 py-2 text-white focus:border-violet-500 focus:outline-none" placeholder="••••••••" />
 </div>
 </div>
 <div>
 <label className="text-xs text-gray-400 mb-1 block">Vai trò (Role)</label>
 <select value={editRole} onChange={e=>setEditRole(e.target.value)} className="w-full bg-[#111315] border border-gray-700 rounded-xl px-4 py-2 text-white focus:border-violet-500 focus:outline-none">
 <option value="editor">Editor (Viết bài, xem data)</option>
 <option value="admin">Admin (Toàn quyền quản trị cơ bản)</option>
 <option value="viewer">Viewer (Chỉ xem)</option>
 </select>
 </div>
 <div className="flex items-center gap-2 mt-3 p-2 bg-[#111315] rounded-xl border border-gray-800">
 <input type="checkbox" id="editIsActive" checked={editIsActive} onChange={e=>setEditIsActive(e.target.checked)} className="w-4 h-4 rounded bg-[#1A1D21] border-gray-700 text-violet-500 focus:ring-violet-500 focus:ring-offset-gray-900" />
 <label htmlFor="editIsActive" className="text-sm text-gray-300 font-medium cursor-pointer flex-1">Tài khoản Active (Cho phép đăng nhập)</label>
 </div>

 <div className="flex justify-end gap-3 mt-6">
 <button type="button" onClick={() => setEditingUser(null)} className="px-4 py-2 text-sm text-gray-400 hover:text-white transition-colors cursor-pointer">Hủy</button>
 <button type="submit" className="px-5 py-2 text-sm font-bold bg-violet-600 hover:bg-violet-500 text-white rounded-xl transition-colors cursor-pointer">Lưu cập nhật</button>
 </div>
 </form>
 </div>
 </div>
 )}
 </div>
 );
}
