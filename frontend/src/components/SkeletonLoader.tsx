"use client";

import React from "react";
import { useTheme } from "@/lib/theme";

interface SkeletonProps {
  className?: string;
  variant?: "text" | "circular" | "rectangular" | "card" | "metric";
  lines?: number;
  width?: string;
  height?: string;
}

export const Skeleton: React.FC<SkeletonProps> = ({
  className = "",
  variant = "rectangular",
  lines = 1,
  width,
  height,
}) => {
  const { isDark } = useTheme();

  const baseStyle = `motion-safe:animate-pulse ${
    isDark ? "bg-slate-800/80" : "bg-slate-200/90"
  }`;

  if (variant === "text" && lines > 1) {
    return (
      <div
        role="status"
        aria-busy="true"
        aria-label="Loading content..."
        className={`space-y-2 ${className}`}
      >
        {Array.from({ length: lines }).map((_, i) => (
          <div
            key={i}
            className={`h-4 rounded-md ${baseStyle} ${
              i === lines - 1 && lines > 1 ? "w-3/4" : "w-full"
            }`}
            style={{ width: i === lines - 1 && lines > 1 ? undefined : width, height }}
          />
        ))}
        <span className="sr-only">Loading content...</span>
      </div>
    );
  }

  const variantClasses = {
    text: "h-4 rounded-md",
    circular: "rounded-full aspect-square",
    rectangular: "rounded-xl",
    card: `rounded-2xl border ${
      isDark ? "border-slate-800 bg-slate-900/60" : "border-slate-200 bg-white"
    }`,
    metric: `rounded-2xl border p-5 ${
      isDark ? "border-slate-800 bg-slate-900/60" : "border-slate-200 bg-white"
    }`,
  };

  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading..."
      className={`${baseStyle} ${variantClasses[variant]} ${className}`}
      style={{ width, height }}
    >
      <span className="sr-only">Loading...</span>
    </div>
  );
};

export const SkeletonCard: React.FC<{ className?: string; isDark?: boolean }> = ({
  className = "",
  isDark = true,
}) => (
  <div
    role="status"
    aria-busy="true"
    aria-label="Loading item details..."
    className={`p-6 rounded-2xl border space-y-4 motion-safe:animate-pulse ${
      isDark ? "bg-slate-900/60 border-slate-800" : "bg-white border-slate-200 shadow-xs"
    } ${className}`}
  >
    <div className="flex items-center justify-between gap-4">
      <div className="space-y-2 flex-1">
        <div className={`h-5 w-2/5 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
        <div className={`h-3.5 w-1/4 rounded-md ${isDark ? "bg-slate-800/60" : "bg-slate-200/60"}`} />
      </div>
      <div className={`h-7 w-20 rounded-full ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
    </div>
    <div className="space-y-2 pt-2">
      <div className={`h-3 w-full rounded-md ${isDark ? "bg-slate-800/50" : "bg-slate-200/50"}`} />
      <div className={`h-3 w-4/5 rounded-md ${isDark ? "bg-slate-800/50" : "bg-slate-200/50"}`} />
    </div>
    <div className="flex items-center gap-2 pt-2">
      <div className={`h-6 w-16 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
      <div className={`h-6 w-20 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
      <div className={`h-6 w-14 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
    </div>
    <span className="sr-only">Loading item details...</span>
  </div>
);

export const SkeletonDashboardMetric: React.FC<{ isDark?: boolean }> = ({ isDark = true }) => (
  <div
    role="status"
    aria-busy="true"
    aria-label="Loading metric..."
    className={`p-5 rounded-2xl border motion-safe:animate-pulse ${
      isDark ? "bg-slate-900/60 border-slate-800" : "bg-white border-slate-200 shadow-xs"
    }`}
  >
    <div className="flex items-center justify-between">
      <div className={`h-3 w-24 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
      <div className={`w-8 h-8 rounded-xl ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
    </div>
    <div className={`h-7 w-14 mt-4 rounded-md ${isDark ? "bg-slate-800" : "bg-slate-200"}`} />
    <span className="sr-only">Loading metric...</span>
  </div>
);
