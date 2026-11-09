/**
 * Quy điểm SEO 0-100 thành hạng chữ — NGUỒN DUY NHẤT cho cả app.
 *
 * Vì sao phải gom về một chỗ: trước đây có BA thang khác nhau cùng chấm một
 * loại điểm, nên cùng một con số hiện ra hai hạng khác nhau tuỳ trang:
 *
 *   nơi                         A+    A     B     C     D
 *   backend _score_to_grade     ≥95   ≥85   ≥70   ≥50   ≥30
 *   audit/page.tsx (emoji)      ≥90   ≥70    —    ≥50    —
 *   seo-audit/page.tsx (chữ)    ≥90   ≥80   ≥70   ≥50    —
 *
 * Điểm 82 hiện "A" ở SEO Audit nhưng backend gọi là "B"; điểm 70 thì emoji
 * nói 🟡 Good trong khi chữ bên cạnh nói "B".
 *
 * Mốc dưới đây lấy theo BACKEND (`_score_to_grade` trong
 * backend/app/services/technical_auditor.py), vì đó là nơi duy nhất thật sự
 * lưu hạng xuống cơ sở dữ liệu. Đổi mốc ở backend thì phải đổi ở đây.
 */

export type Grade = "A+" | "A" | "B" | "C" | "D" | "F";

/** Điểm 0-100 → hạng chữ, đúng mốc của backend. */
export function scoreToGrade(score: number | null | undefined): Grade {
 const s = score ?? 0;
 if (s >= 95) return "A+";
 if (s >= 85) return "A";
 if (s >= 70) return "B";
 if (s >= 50) return "C";
 if (s >= 30) return "D";
 return "F";
}

/**
 * Emoji đèn giao thông — suy từ HẠNG CHỮ chứ không từ điểm, để cái emoji và
 * cái chữ nằm cạnh nhau không bao giờ mâu thuẫn được nữa.
 */
export function gradeEmoji(grade: string | null | undefined): string {
 const g = (grade || "").toUpperCase();
 if (g.startsWith("A")) return "🟢";
 if (g === "B") return "🟡";
 if (g === "C") return "🟠";
 return "🔴";
}

/** Nhãn tiếng Việt đi kèm hạng. */
export function gradeLabel(grade: string | null | undefined): string {
 const g = (grade || "").toUpperCase();
 if (g === "A+") return "Xuất sắc";
 if (g === "A") return "Tốt";
 if (g === "B") return "Khá";
 if (g === "C") return "Cần cải thiện";
 if (g === "D") return "Yếu";
 return "Nghiêm trọng";
}
