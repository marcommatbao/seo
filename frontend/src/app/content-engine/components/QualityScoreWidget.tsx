"use client";
import React from "react";
import styles from "../ContentEngine.module.css";

export default function QualityScoreWidget({ text = "" }: { text?: string }) {
 const words = text.trim().split(/\s+/).filter(Boolean);
 const sentences = text.split(/[.!?。]+/).filter(value => value.trim());
 const longSentences = sentences.filter(value => value.trim().split(/\s+/).length > 30).length;
 return <section className={styles.qualityWidget} aria-label="Rà soát nội dung">
   <h3 className={styles.qualityHeading}>Rà soát nội dung</h3>
   {words.length ? <p>{words.length.toLocaleString()} đơn vị cách nhau bằng khoảng trắng · {longSentences} câu trên 30 đơn vị.</p> : <p>Chưa có nội dung để kiểm tra.</p>}
   <p className={styles.qualityNote}>Đếm tại máy, chỉ gợi ý rà câu dài; không đánh giá tính đúng sai hay độ tự nhiên của tiếng Việt.</p>
   <p>AI / người viết: Chưa kiểm tra.</p>
   <p>Trùng lặp với nguồn khác: Chưa kiểm tra.</p>
   <p className={styles.qualityNote}>Đối chiếu nguồn và thông tin thực tế trước khi đăng. Các chỉ số này không tự duyệt bài.</p>
 </section>;
}
