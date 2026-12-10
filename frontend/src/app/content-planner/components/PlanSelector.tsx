"use client";
import React from "react";
import { ContentPlan } from "../page";
import styles from "../ContentPlanner.module.css";

interface Props {
 plans: ContentPlan[];
 currentPlanId: string | null;
 onSelect: (id: string | null) => void;
}

export default function PlanSelector({
 plans, currentPlanId, onSelect
}: Props) {
 return (
 <select
 aria-label="Kế hoạch nội dung"
 className={styles.planSelector}
 value={currentPlanId ?? ""}
 onChange={e =>
 onSelect(e.target.value || null)
 }
 >
 <option value="">Tất cả plans</option>
 {plans.map(p => (
 <option key={p.id} value={p.id}>
 {p.name} ({p.month})
 </option>
 ))}
 </select>
 );
}
