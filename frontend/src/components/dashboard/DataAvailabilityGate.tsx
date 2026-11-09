"use client";

import { ReactNode } from "react";

/**
 * Renders children only when `has` is true. No data → render nothing (the
 * block disappears entirely — no fake zero card). Loading → skeleton.
 */
export function DataAvailabilityGate({
  has,
  loading,
  skeleton,
  children,
}: {
  has: boolean;
  loading?: boolean;
  skeleton?: ReactNode;
  children: ReactNode;
}) {
  if (loading) return <>{skeleton ?? <BlockSkeleton />}</>;
  if (!has) return null;
  return <>{children}</>;
}

export function BlockSkeleton({ height = 160 }: { height?: number }) {
  return <div className="ds-skel" style={{ height }} />;
}
