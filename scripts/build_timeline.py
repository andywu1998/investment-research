#!/usr/bin/env python3
"""Build self-contained interactive timeline HTML from 公司/<公司名>/时间轴.json.

Usage:
    python3 scripts/build_timeline.py --company 地平线机器人
    python3 scripts/build_timeline.py --all
"""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
COMPANIES_DIR = ROOT_DIR / "公司"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><rect width='64' height='64' rx='14' fill='%231d4ed8'/><path d='M18 32h28M32 18v28' stroke='white' stroke-width='6' stroke-linecap='round'/></svg>" />
<title>__PAGE_TITLE__</title>
<style>
  :root {
    --bg: #f6f8fb;
    --surface: #ffffff;
    --surface-subtle: #f1f5f9;
    --border: #e2e8f0;
    --border-strong: #cbd5e1;
    --text: #0f172a;
    --text-secondary: #475569;
    --text-muted: #64748b;
    --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
    --shadow-md: 0 6px 20px rgba(15, 23, 42, 0.08);
    --shadow-lg: 0 18px 40px rgba(15, 23, 42, 0.16);

    --red: #dc2626;
    --red-bg: #fef2f2;
    --red-border: #fecaca;
    --red-text: #991b1b;

    --amber: #d97706;
    --amber-bg: #fffbeb;
    --amber-border: #fde68a;
    --amber-text: #92400e;

    --green: #059669;
    --green-bg: #ecfdf5;
    --green-border: #a7f3d0;
    --green-text: #065f46;

    --blue: #2563eb;
    --blue-bg: #eff6ff;
    --blue-border: #bfdbfe;
    --blue-text: #1e40af;

    --slate: #475569;
    --slate-bg: #f1f5f9;
    --slate-border: #cbd5e1;
    --slate-text: #334155;

    --accent: #1d4ed8;
    --radius: 12px;
  }

  [data-theme="dark"] {
    --bg: #0b1120;
    --surface: #111827;
    --surface-subtle: #1e293b;
    --border: #1f2937;
    --border-strong: #334155;
    --text: #f1f5f9;
    --text-secondary: #cbd5e1;
    --text-muted: #94a3b8;
    --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.3);
    --shadow-md: 0 6px 20px rgba(0, 0, 0, 0.4);
    --shadow-lg: 0 18px 40px rgba(0, 0, 0, 0.6);

    --red: #f87171;
    --red-bg: rgba(220, 38, 38, 0.14);
    --red-border: rgba(248, 113, 113, 0.35);
    --red-text: #fca5a5;

    --amber: #fbbf24;
    --amber-bg: rgba(217, 119, 6, 0.14);
    --amber-border: rgba(251, 191, 36, 0.35);
    --amber-text: #fde68a;

    --green: #34d399;
    --green-bg: rgba(5, 150, 105, 0.14);
    --green-border: rgba(52, 211, 153, 0.35);
    --green-text: #6ee7b7;

    --blue: #60a5fa;
    --blue-bg: rgba(37, 99, 235, 0.15);
    --blue-border: rgba(96, 165, 250, 0.35);
    --blue-text: #93c5fd;

    --slate: #94a3b8;
    --slate-bg: rgba(148, 163, 184, 0.12);
    --slate-border: rgba(148, 163, 184, 0.25);
    --slate-text: #cbd5e1;

    --accent: #60a5fa;
  }

  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }

  .container {
    max-width: 1120px;
    margin: 0 auto;
    padding: 24px 20px 80px;
  }

  /* Header */
  .header {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    margin-bottom: 22px;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--border);
  }
  .header-left h1 {
    margin: 0 0 6px;
    font-size: 26px;
    font-weight: 700;
    letter-spacing: -0.02em;
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .code-pill {
    font-size: 13px;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: 999px;
    background: var(--blue-bg);
    color: var(--blue-text);
    border: 1px solid var(--blue-border);
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }
  .subtitle {
    margin: 0;
    color: var(--text-secondary);
    font-size: 14px;
  }
  .header-controls {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 7px 12px;
    border-radius: 8px;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    text-decoration: none;
    transition: all 0.15s ease;
  }
  .btn:hover {
    border-color: var(--accent);
    color: var(--accent);
  }
  .date-control {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 10px;
    border-radius: 8px;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    font-size: 13px;
    color: var(--text-secondary);
  }
  .date-control input {
    border: none;
    background: transparent;
    color: var(--text);
    font-size: 13px;
    font-weight: 600;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    outline: none;
  }

  /* KPI Grid */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 20px;
  }
  @media (max-width: 900px) {
    .kpi-grid {
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 8px;
      margin-bottom: 14px;
    }
    .kpi-card { grid-column: span 2; padding: 10px 10px; }
    .kpi-card.danger,
    .kpi-card.warning { grid-column: span 3; order: -1; padding: 11px 12px; }
    .kpi-value { font-size: 21px; }
    .kpi-sub { font-size: 11px; line-height: 1.35; }
  }
  .kpi-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    box-shadow: var(--shadow-sm);
    cursor: pointer;
    transition: transform 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
    position: relative;
  }
  .kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-md);
    border-color: var(--border-strong);
  }
  .kpi-card.active {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }
  .kpi-card.danger {
    background: var(--red-bg);
    border-color: var(--red-border);
  }
  .kpi-card.warning {
    background: var(--amber-bg);
    border-color: var(--amber-border);
  }
  .kpi-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .kpi-card.danger .kpi-label { color: var(--red-text); }
  .kpi-card.warning .kpi-label { color: var(--amber-text); }
  .kpi-value {
    font-size: 26px;
    font-weight: 800;
    line-height: 1.15;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }
  .kpi-card.danger .kpi-value { color: var(--red); }
  .kpi-card.warning .kpi-value { color: var(--amber); }
  .kpi-sub {
    font-size: 12px;
    color: var(--text-muted);
    margin-top: 4px;
  }

  /* Alert Spotlight */
  .alert-panel {
    background: var(--surface);
    border: 1px solid var(--red-border);
    border-left: 4px solid var(--red);
    border-radius: var(--radius);
    padding: 16px 18px;
    margin-bottom: 20px;
    box-shadow: var(--shadow-sm);
  }
  .alert-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
    cursor: pointer;
    user-select: none;
  }
  .alert-title {
    font-size: 15px;
    font-weight: 700;
    color: var(--red-text);
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .alert-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(300px, 100%), 1fr));
    gap: 10px;
  }
  .alert-item {
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 11px 13px;
    background: var(--bg);
    cursor: pointer;
    transition: border-color 0.15s ease, transform 0.15s ease;
  }
  .alert-item:hover {
    border-color: var(--red);
    transform: translateY(-1px);
  }
  .alert-item.is-missed, .alert-item.is-delayed {
    background: var(--red-bg);
    border-color: var(--red-border);
  }
  .alert-item.is-due-soon {
    background: var(--amber-bg);
    border-color: var(--amber-border);
  }
  .alert-item-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 5px;
  }
  .alert-item-title {
    font-size: 14px;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 4px;
  }
  .alert-item-meta {
    font-size: 12px;
    color: var(--text-secondary);
  }

  /* Filter Toolbar */
  .toolbar {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    margin-bottom: 22px;
    box-shadow: var(--shadow-sm);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .toolbar-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .pill-group {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .pill-label {
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    margin-right: 4px;
  }
  .pill {
    border: 1px solid var(--border);
    background: var(--surface-subtle);
    color: var(--text-secondary);
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .pill:hover {
    border-color: var(--accent);
    color: var(--accent);
  }
  .pill.active {
    background: var(--accent);
    border-color: var(--accent);
    color: #ffffff;
  }
  .pill.danger-pill.active {
    background: var(--red);
    border-color: var(--red);
    color: #ffffff;
  }
  .view-switch {
    display: inline-flex;
    background: var(--surface-subtle);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 3px;
    gap: 3px;
  }
  .view-btn {
    border: none;
    background: transparent;
    color: var(--text-secondary);
    padding: 5px 12px;
    border-radius: 7px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
  }
  .view-btn.active {
    background: var(--surface);
    color: var(--text);
    box-shadow: var(--shadow-sm);
  }
  .search-input {
    min-width: 220px;
    flex: 1;
    max-width: 320px;
    padding: 6px 12px;
    border-radius: 8px;
    border: 1px solid var(--border-strong);
    background: var(--bg);
    color: var(--text);
    font-size: 13px;
    outline: none;
  }
  .search-input:focus {
    border-color: var(--accent);
  }

  /* Badges */
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    white-space: nowrap;
  }
  .badge-missed { background: var(--red); color: #fff; }
  .badge-delayed { background: var(--red-bg); color: var(--red-text); border: 1px solid var(--red-border); }
  .badge-due_soon { background: var(--amber-bg); color: var(--amber-text); border: 1px solid var(--amber-border); }
  .badge-pending { background: var(--blue-bg); color: var(--blue-text); border: 1px solid var(--blue-border); }
  .badge-met { background: var(--green-bg); color: var(--green-text); border: 1px solid var(--green-border); }
  .badge-beat { background: var(--green); color: #fff; }
  .badge-fact { background: var(--slate-bg); color: var(--slate-text); border: 1px solid var(--slate-border); }

  .tag {
    display: inline-flex;
    align-items: center;
    padding: 2px 7px;
    border-radius: 6px;
    font-size: 11.5px;
    font-weight: 500;
    background: var(--surface-subtle);
    color: var(--text-secondary);
    border: 1px solid var(--border);
  }
  .trust-official { background: rgba(37,99,235,0.08); color: var(--blue-text); border-color: var(--blue-border); }
  .trust-management { background: rgba(124,58,237,0.09); color: #6d28d9; border-color: rgba(124,58,237,0.28); }
  [data-theme="dark"] .trust-management { color: #c4b5fd; }
  .trust-broker { background: rgba(217,119,6,0.09); color: var(--amber-text); border-color: var(--amber-border); }
  .trust-third_party { background: var(--slate-bg); color: var(--slate-text); border-color: var(--slate-border); }

  /* Timeline View */
  .timeline-wrap {
    position: relative;
    padding-left: 144px;
  }
  .timeline-wrap::before {
    content: "";
    position: absolute;
    left: 124px;
    top: 10px;
    bottom: 10px;
    width: 2px;
    background: var(--border-strong);
  }
  @media (max-width: 720px) {
    .timeline-wrap { padding-left: 24px; }
    .timeline-wrap::before { left: 8px; }
  }

  .section-banner {
    position: relative;
    margin: 6px 0 14px;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .section-banner::after {
    content: "";
    flex: 1;
    height: 1px;
    background: var(--border);
  }

  .today-divider {
    position: relative;
    margin: 26px 0;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .today-divider::before {
    content: "";
    position: absolute;
    left: -26px;
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 0 5px var(--blue-bg);
  }
  @media (max-width: 720px) {
    .today-divider::before { left: -22px; }
  }
  .today-pill {
    background: var(--accent);
    color: #fff;
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
    box-shadow: var(--shadow-sm);
    white-space: nowrap;
  }
  .today-line {
    flex: 1;
    height: 2px;
    background: linear-gradient(90deg, var(--accent), transparent);
  }

  .tl-item {
    position: relative;
    margin-bottom: 14px;
  }
  .tl-dot {
    position: absolute;
    left: -25px;
    top: 20px;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    border: 2px solid var(--surface);
    background: var(--slate);
    box-shadow: 0 0 0 2px var(--border-strong);
  }
  @media (max-width: 720px) {
    .tl-dot { left: -21px; }
  }
  .tl-item.status-missed .tl-dot,
  .tl-item.status-delayed .tl-dot {
    background: var(--red);
    box-shadow: 0 0 0 3px var(--red-border);
  }
  .tl-item.status-due_soon .tl-dot {
    background: var(--amber);
    box-shadow: 0 0 0 3px var(--amber-border);
  }
  .tl-item.status-pending .tl-dot {
    background: var(--blue);
    box-shadow: 0 0 0 3px var(--blue-border);
  }
  .tl-item.status-met .tl-dot,
  .tl-item.status-beat .tl-dot {
    background: var(--green);
    box-shadow: 0 0 0 3px var(--green-border);
  }

  .tl-date {
    position: absolute;
    left: -144px;
    top: 14px;
    width: 108px;
    text-align: right;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }
  .tl-date-main {
    font-size: 13.5px;
    font-weight: 700;
    color: var(--text);
  }
  .tl-date-sub {
    font-size: 11px;
    color: var(--text-muted);
    margin-top: 2px;
  }
  .tl-date-sub.overdue { color: var(--red); font-weight: 700; }
  .tl-date-sub.soon { color: var(--amber); font-weight: 700; }
  @media (max-width: 720px) {
    .tl-date {
      position: static;
      width: auto;
      text-align: left;
      margin-bottom: 4px;
      display: flex;
      align-items: center;
      gap: 8px;
    }
  }

  .tl-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 15px 18px;
    box-shadow: var(--shadow-sm);
    cursor: pointer;
    transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
  }
  .tl-card:hover {
    border-color: var(--accent);
    box-shadow: var(--shadow-md);
    transform: translateY(-1px);
  }
  .tl-item.status-missed .tl-card {
    border-color: var(--red-border);
    border-left: 4px solid var(--red);
    background: linear-gradient(90deg, var(--red-bg) 0%, var(--surface) 24%);
  }
  .tl-item.status-delayed .tl-card {
    border-color: var(--red-border);
    border-left: 4px solid var(--red);
  }
  .tl-item.status-due_soon .tl-card {
    border-color: var(--amber-border);
    border-left: 4px solid var(--amber);
  }
  .tl-item.status-beat .tl-card,
  .tl-item.status-met .tl-card {
    border-left: 4px solid var(--green);
  }
  .tl-item.status-pending .tl-card {
    border-left: 4px solid var(--blue);
  }

  .card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 6px;
  }
  .card-badges {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }
  .card-title {
    font-size: 15.5px;
    font-weight: 700;
    color: var(--text);
    margin: 4px 0 6px;
  }
  .card-summary {
    font-size: 13.5px;
    color: var(--text-secondary);
    margin: 0;
  }
  .track-strip {
    margin-top: 10px;
    padding: 8px 11px;
    border-radius: 8px;
    background: var(--surface-subtle);
    border: 1px dashed var(--border-strong);
    font-size: 12.5px;
    color: var(--text-secondary);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .track-strip del {
    color: var(--red);
    opacity: 0.85;
  }
  .card-foot {
    margin-top: 10px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }

  /* Reconciliation Table View */
  .table-wrap {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    overflow-x: auto;
    box-shadow: var(--shadow-sm);
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }
  th, td {
    padding: 12px 14px;
    text-align: left;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }
  th {
    background: var(--surface-subtle);
    font-weight: 700;
    color: var(--text-secondary);
    white-space: nowrap;
  }
  tbody tr {
    cursor: pointer;
    transition: background 0.12s ease;
  }
  tbody tr:hover {
    background: var(--surface-subtle);
  }
  tbody tr.row-missed, tbody tr.row-delayed {
    background: var(--red-bg);
  }
  tbody tr.row-due_soon {
    background: var(--amber-bg);
  }

  /* Drawer Modal */
  .drawer-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.45);
    z-index: 90;
    display: none;
    justify-content: flex-end;
  }
  .drawer-backdrop.open { display: flex; }
  .drawer {
    width: min(560px, 100vw);
    height: 100vh;
    background: var(--surface);
    box-shadow: var(--shadow-lg);
    padding: 24px 24px 40px;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .drawer-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--border);
  }
  .drawer-close {
    border: 1px solid var(--border);
    background: var(--surface-subtle);
    color: var(--text);
    width: 32px;
    height: 32px;
    border-radius: 8px;
    font-size: 18px;
    cursor: pointer;
    flex-shrink: 0;
  }
  .drawer-section-title {
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
    margin: 0 0 6px;
  }
  .quote-box {
    margin: 0;
    padding: 12px 14px;
    border-left: 3px solid var(--accent);
    background: var(--surface-subtle);
    border-radius: 0 8px 8px 0;
    font-size: 13.5px;
    color: var(--text);
  }
  .rev-list {
    list-style: none;
    padding: 0;
    margin: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .rev-item {
    padding: 9px 12px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--bg);
    font-size: 13px;
  }
  .empty-state {
    text-align: center;
    padding: 48px 20px;
    color: var(--text-muted);
    background: var(--surface);
    border: 1px dashed var(--border-strong);
    border-radius: var(--radius);
  }
  .footer-note {
    margin-top: 32px;
    text-align: center;
    font-size: 12px;
    color: var(--text-muted);
  }

  /* Mobile Reconciliation Cards (hidden on desktop) */
  .mobile-table-cards { display: none; }
  .drawer-handle {
    display: none;
    width: 40px;
    height: 4px;
    border-radius: 999px;
    background: var(--border-strong);
    margin: -8px auto 6px;
    flex-shrink: 0;
  }

  @media (max-width: 680px) {
    .container {
      padding: 14px 12px calc(56px + env(safe-area-inset-bottom));
    }
    .header {
      gap: 10px;
      margin-bottom: 14px;
      padding-bottom: 12px;
    }
    .header-left h1 {
      font-size: 20px;
      gap: 8px;
    }
    .subtitle {
      font-size: 12.5px;
      line-height: 1.45;
    }
    .header-controls {
      width: 100%;
      gap: 6px;
    }
    .btn, .date-control {
      padding: 6px 9px;
      font-size: 12px;
    }
    .alert-panel {
      padding: 12px 13px;
      margin-bottom: 14px;
    }
    .alert-title {
      font-size: 13.5px;
    }
    .alert-item {
      padding: 10px 11px;
    }
    .alert-item-title {
      font-size: 13.5px;
    }
    .toolbar {
      padding: 11px 12px;
      gap: 9px;
      margin-bottom: 16px;
    }
    .toolbar-row {
      gap: 8px;
    }
    .pill-group {
      flex-wrap: nowrap;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: none;
      width: 100%;
      padding-bottom: 2px;
    }
    .pill-group::-webkit-scrollbar { display: none; }
    .pill, .pill-label { flex-shrink: 0; }
    .view-switch {
      width: 100%;
      display: grid;
      grid-template-columns: 1fr 1fr;
    }
    .view-btn { text-align: center; padding: 7px 10px; }
    .search-input {
      max-width: none;
      width: 100%;
      min-width: 0;
      padding: 8px 11px;
      font-size: 14px; /* prevent iOS auto-zoom */
    }
    .tl-card {
      padding: 12px 13px;
    }
    .card-title {
      font-size: 14.5px;
    }
    .card-summary {
      font-size: 13px;
    }
    .track-strip {
      padding: 7px 9px;
      font-size: 12px;
      gap: 5px;
    }
    .today-divider {
      margin: 18px 0;
    }
    .today-pill {
      font-size: 12px;
      padding: 4px 11px;
    }
    /* Switch desktop table to stacked mobile cards */
    .table-wrap { display: none; }
    .mobile-table-cards {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .m-rec-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 13px;
      box-shadow: var(--shadow-sm);
      cursor: pointer;
    }
    .m-rec-card.row-missed,
    .m-rec-card.row-delayed {
      border-color: var(--red-border);
      border-left: 4px solid var(--red);
      background: linear-gradient(180deg, var(--red-bg) 0%, var(--surface) 42%);
    }
    .m-rec-card.row-due_soon {
      border-color: var(--amber-border);
      border-left: 4px solid var(--amber);
      background: linear-gradient(180deg, var(--amber-bg) 0%, var(--surface) 42%);
    }
    .m-rec-card.row-beat,
    .m-rec-card.row-met {
      border-left: 4px solid var(--green);
    }
    .m-rec-card.row-pending {
      border-left: 4px solid var(--blue);
    }
    .m-rec-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 6px;
      margin-top: 9px;
      padding: 8px 9px;
      border-radius: 8px;
      background: var(--surface-subtle);
      font-size: 11.5px;
    }
    .m-rec-k {
      color: var(--text-muted);
      font-size: 10.5px;
      margin-bottom: 2px;
    }
    .m-rec-v {
      font-weight: 700;
      color: var(--text);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      word-break: break-word;
    }
    /* Bottom sheet drawer on mobile */
    .drawer-backdrop {
      align-items: flex-end;
    }
    .drawer {
      width: 100vw;
      height: 84vh;
      border-radius: 16px 16px 0 0;
      padding: 18px 16px calc(28px + env(safe-area-inset-bottom));
      overscroll-behavior: contain;
    }
    .drawer-handle {
      display: block;
    }
  }
</style>
</head>
<body>
<div class="container">
  <header class="header">
    <div class="header-left">
      <h1>
        <span id="companyName"></span>
        <span class="code-pill" id="companyCode"></span>
      </h1>
      <p class="subtitle" id="companySubtitle"></p>
    </div>
    <div class="header-controls">
      <a class="btn" id="backLink" href="./README.html" style="display:none;">← 返回公司总览</a>
      <label class="date-control" title="修改基准日可模拟未来某天哪些 DDL 会自动转红为 MISS">
        <span>基准日</span>
        <input type="date" id="asOfDate" />
      </label>
      <button class="btn" id="themeToggle" type="button">🌙 深色</button>
    </div>
  </header>

  <section class="kpi-grid" id="kpiGrid"></section>

  <section class="alert-panel" id="alertPanel" style="display:none;">
    <div class="alert-header" id="alertToggle">
      <div class="alert-title">
        <span>🚨 重点警示看板（已 MISS / 延期展期 / 临近 DDL）</span>
      </div>
      <span style="font-size:12px;color:var(--text-muted);" id="alertToggleHint">点击收起</span>
    </div>
    <div class="alert-list" id="alertList"></div>
  </section>

  <section class="toolbar">
    <div class="toolbar-row">
      <div class="pill-group" id="categoryPills"></div>
      <div class="view-switch">
        <button class="view-btn active" data-view="timeline" type="button">纵轴时间线</button>
        <button class="view-btn" data-view="table" type="button">承诺对账表</button>
      </div>
    </div>
    <div class="toolbar-row">
      <div class="pill-group" id="typePills"></div>
      <div class="pill-group" id="trustPills"></div>
      <input class="search-input" id="searchInput" type="search" placeholder="搜索事件、原话、车型、公告ID..." />
    </div>
  </section>

  <main id="mainContent"></main>

  <footer class="footer-note" id="footerNote"></footer>
</div>

<div class="drawer-backdrop" id="drawerBackdrop">
  <aside class="drawer" id="drawerContent"></aside>
</div>

<script id="timeline-data" type="application/json">__TIMELINE_JSON__</script>
<script>
(() => {
  const RAW = JSON.parse(document.getElementById("timeline-data").textContent);

  const STATUS_META = {
    missed:   { label: "🔴 MISS · 已逾期", short: "MISS", cls: "badge-missed", order: 1 },
    delayed:  { label: "🔴 已延期 / 展期", short: "延期", cls: "badge-delayed", order: 2 },
    due_soon: { label: "🟠 临近 DDL", short: "临近DDL", cls: "badge-due_soon", order: 3 },
    pending:  { label: "🔵 进行中 · 待验证", short: "进行中", cls: "badge-pending", order: 4 },
    beat:     { label: "🟢 提前兑现 · BEAT", short: "提前兑现", cls: "badge-beat", order: 5 },
    met:      { label: "🟢 按期兑现 · MET", short: "按期兑现", cls: "badge-met", order: 6 },
    fact:     { label: "⚪ 客观事实", short: "事实", cls: "badge-fact", order: 7 }
  };

  const TRUST_META = {
    official:    { label: "🏛️ 官方公告/财报", cls: "trust-official" },
    management:  { label: "🎙️ 管理层公开表态", cls: "trust-management" },
    broker:      { label: "📊 券商研报/纪要", cls: "trust-broker" },
    third_party: { label: "📈 三方/行业数据", cls: "trust-third_party" }
  };

  const CATEGORIES = ["全部", "产品与量产", "客户与订单", "资本与股本", "业绩与指引", "治理与关联", "竞争与外部"];

  const state = {
    asOf: new Date().toISOString().slice(0, 10),
    view: "timeline",
    category: "全部",
    typeFilter: "all", // all | commitments | alerts | facts | due_soon | pending
    trust: "all",
    search: "",
    alertCollapsed: false
  };

  // Show back link when served over http(s)
  if (location.protocol.startsWith("http")) {
    const back = document.getElementById("backLink");
    back.href = "./README";
    back.style.display = "inline-flex";
  }

  const asOfInput = document.getElementById("asOfDate");
  asOfInput.value = state.asOf;
  asOfInput.addEventListener("change", () => {
    if (asOfInput.value) {
      state.asOf = asOfInput.value;
      renderAll();
    }
  });

  // Theme toggle
  const themeBtn = document.getElementById("themeToggle");
  const savedTheme = localStorage.getItem("timeline-theme");
  if (savedTheme === "dark") {
    document.documentElement.setAttribute("data-theme", "dark");
    themeBtn.textContent = "☀️ 浅色";
  }
  themeBtn.addEventListener("click", () => {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    if (isDark) {
      document.documentElement.removeAttribute("data-theme");
      localStorage.setItem("timeline-theme", "light");
      themeBtn.textContent = "🌙 深色";
    } else {
      document.documentElement.setAttribute("data-theme", "dark");
      localStorage.setItem("timeline-theme", "dark");
      themeBtn.textContent = "☀️ 浅色";
    }
  });

  function parseLooseDate(str, endOfPeriod = false) {
    if (!str) return null;
    const s = String(str).trim();
    let m;
    if ((m = s.match(/^(\d{4})-(\d{2})-(\d{2})$/))) {
      return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    }
    if ((m = s.match(/^(\d{4})-(\d{2})$/))) {
      const y = Number(m[1]), mo = Number(m[2]);
      return endOfPeriod ? new Date(y, mo, 0) : new Date(y, mo - 1, 1);
    }
    if ((m = s.match(/^(\d{4})Q([1-4])$/i))) {
      const y = Number(m[1]), q = Number(m[2]);
      return endOfPeriod ? new Date(y, q * 3, 0) : new Date(y, (q - 1) * 3, 1);
    }
    if ((m = s.match(/^(\d{4})H([12])$/i))) {
      const y = Number(m[1]), h = Number(m[2]);
      return endOfPeriod ? new Date(y, h * 6, 0) : new Date(y, (h - 1) * 6, 1);
    }
    if ((m = s.match(/^(\d{4})$/))) {
      const y = Number(m[1]);
      return endOfPeriod ? new Date(y, 11, 31) : new Date(y, 0, 1);
    }
    return null;
  }

  function diffDays(a, b) {
    const ms = 24 * 60 * 60 * 1000;
    const ua = Date.UTC(a.getFullYear(), a.getMonth(), a.getDate());
    const ub = Date.UTC(b.getFullYear(), b.getMonth(), b.getDate());
    return Math.round((ua - ub) / ms);
  }

  function fmtDate(d) {
    if (!d) return "";
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function enrichItems() {
    const asOfDate = parseLooseDate(state.asOf, false) || new Date();
    return RAW.events.map((ev) => {
      const isCommitment = ev.type === "commitment";
      let computedStatus = ev.type === "fact" ? "fact" : (ev.status || "pending");
      let ddlDate = isCommitment ? parseLooseDate(ev.ddl, true) : null;
      let daysToDdl = ddlDate ? diffDays(ddlDate, asOfDate) : null;
      let autoUpgraded = false;

      if (isCommitment && computedStatus === "pending" && ddlDate) {
        if (daysToDdl < 0) {
          computedStatus = "missed";
          autoUpgraded = true;
        } else if (daysToDdl <= 45) {
          computedStatus = "due_soon";
          autoUpgraded = true;
        }
      } else if (isCommitment && computedStatus === "delayed" && ddlDate && daysToDdl < 0) {
        // Delayed item whose new DDL ALSO passed
        computedStatus = "missed";
        autoUpgraded = true;
      }

      // Determine timeline placement & sort date
      let anchorStr = ev.event_date || ev.actual_date || ev.ddl || ev.announced_date;
      let anchorDate = null;
      let isFutureSlot = false;

      if (isCommitment && (computedStatus === "pending" || computedStatus === "due_soon")) {
        anchorStr = ev.ddl;
        anchorDate = ddlDate;
        isFutureSlot = true;
      } else if (isCommitment && computedStatus === "missed") {
        anchorStr = ev.ddl;
        anchorDate = ddlDate;
        isFutureSlot = false;
      } else if (isCommitment && computedStatus === "delayed") {
        anchorStr = ev.event_date || ev.announced_date;
        anchorDate = parseLooseDate(anchorStr, false);
        isFutureSlot = false;
      } else if (isCommitment && (computedStatus === "met" || computedStatus === "beat")) {
        anchorStr = ev.actual_date || ev.event_date || ev.ddl;
        anchorDate = parseLooseDate(anchorStr, false);
        isFutureSlot = false;
      } else {
        anchorDate = parseLooseDate(anchorStr, false);
        isFutureSlot = anchorDate ? diffDays(anchorDate, asOfDate) > 0 : false;
      }

      return {
        ...ev,
        computedStatus,
        ddlDate,
        daysToDdl,
        autoUpgraded,
        anchorStr,
        anchorDate: anchorDate || new Date(2000, 0, 1),
        isFutureSlot
      };
    });
  }

  function renderHeader() {
    document.getElementById("companyName").textContent = `${RAW.company.name} · 公司时间轴`;
    document.getElementById("companyCode").textContent = RAW.company.code;
    document.getElementById("companySubtitle").textContent =
      `${RAW.company.industry || ""} ｜ 事实记录 × 承诺与 DDL 对账 ｜ 数据更新至 ${RAW.updated_at}`;
    document.getElementById("footerNote").textContent =
      `数据源：公司/${RAW.company.name}/时间轴.json ｜ 基准日 ${state.asOf}（超期未落地承诺由前端自动标红为 MISS）`;
  }

  function renderKpis(items) {
    const commitments = items.filter((i) => i.type === "commitment");
    const resolved = commitments.filter((i) => ["met", "beat", "missed", "delayed"].includes(i.computedStatus));
    const metOrBeat = commitments.filter((i) => ["met", "beat"].includes(i.computedStatus));
    const alerts = commitments.filter((i) => ["missed", "delayed"].includes(i.computedStatus));
    const dueSoon = commitments.filter((i) => i.computedStatus === "due_soon");
    const pending = commitments.filter((i) => i.computedStatus === "pending");
    const rate = resolved.length ? `${Math.round((metOrBeat.length / resolved.length) * 100)}%` : "—";

    const cards = [
      {
        key: "all",
        label: "全部时间轴节点",
        value: items.length,
        sub: `事实 ${items.length - commitments.length} · 承诺/节点 ${commitments.length}`,
        cls: ""
      },
      {
        key: "commitments",
        label: "已考核承诺兑现率",
        value: rate,
        sub: `兑现 ${metOrBeat.length} / 已考核 ${resolved.length}（含提前 ${commitments.filter(i=>i.computedStatus==='beat').length}）`,
        cls: ""
      },
      {
        key: "alerts",
        label: "🔴 MISS / 已延期",
        value: alerts.length,
        sub: alerts.length ? "点击聚焦全部逾期与展期项" : "暂无逾期或延期",
        cls: "danger"
      },
      {
        key: "due_soon",
        label: "🟠 临近 DDL（≤45天）",
        value: dueSoon.length,
        sub: dueSoon.length ? "即将迎来验证窗口" : "近期无到期节点",
        cls: "warning"
      },
      {
        key: "pending",
        label: "🔵 远期未到期 DDL",
        value: pending.length,
        sub: "未来催化、解禁与到期日",
        cls: ""
      }
    ];

    const grid = document.getElementById("kpiGrid");
    grid.innerHTML = cards.map((c) => `
      <div class="kpi-card ${c.cls} ${state.typeFilter === c.key ? "active" : ""}" data-kpi="${c.key}">
        <div class="kpi-label">${c.label}</div>
        <div class="kpi-value">${c.value}</div>
        <div class="kpi-sub">${c.sub}</div>
      </div>
    `).join("");

    grid.querySelectorAll(".kpi-card").forEach((el) => {
      el.addEventListener("click", () => {
        const k = el.getAttribute("data-kpi");
        state.typeFilter = state.typeFilter === k && k !== "all" ? "all" : k;
        renderAll();
      });
    });
  }

  function renderAlertPanel(items) {
    const panel = document.getElementById("alertPanel");
    const list = document.getElementById("alertList");
    const focus = items
      .filter((i) => ["missed", "delayed", "due_soon"].includes(i.computedStatus))
      .sort((a, b) => STATUS_META[a.computedStatus].order - STATUS_META[b.computedStatus].order);

    if (!focus.length) {
      panel.style.display = "none";
      return;
    }
    panel.style.display = "block";
    list.style.display = state.alertCollapsed ? "none" : "grid";
    document.getElementById("alertToggleHint").textContent = state.alertCollapsed
      ? `展开 ${focus.length} 条警示`
      : "点击收起";

    list.innerHTML = focus.map((item) => {
      const st = STATUS_META[item.computedStatus];
      const trust = TRUST_META[item.source_trust] || TRUST_META.official;
      let timing = "";
      if (item.computedStatus === "missed" && item.daysToDdl !== null) {
        timing = `DDL ${esc(item.ddl)} · 已逾期 ${Math.abs(item.daysToDdl)} 天`;
      } else if (item.computedStatus === "delayed") {
        timing = `原DDL ${esc(item.original_ddl || "—")} → 新DDL ${esc(item.ddl)}`;
      } else if (item.computedStatus === "due_soon" && item.daysToDdl !== null) {
        timing = `DDL ${esc(item.ddl)} · 剩余 ${item.daysToDdl} 天`;
      }
      return `
        <div class="alert-item is-${item.computedStatus.replace("_", "-")}" data-id="${esc(item.id)}">
          <div class="alert-item-top">
            <span class="badge ${st.cls}">${st.label}</span>
            <span class="tag ${trust.cls}">${trust.label}</span>
          </div>
          <div class="alert-item-title">${esc(item.title)}</div>
          <div class="alert-item-meta">${timing}</div>
        </div>
      `;
    }).join("");

    list.querySelectorAll(".alert-item").forEach((el) => {
      el.addEventListener("click", () => openDrawer(el.getAttribute("data-id"), items));
    });
  }

  document.getElementById("alertToggle").addEventListener("click", () => {
    state.alertCollapsed = !state.alertCollapsed;
    renderAll();
  });

  function renderToolbar() {
    const catEl = document.getElementById("categoryPills");
    catEl.innerHTML = `<span class="pill-label">维度</span>` + CATEGORIES.map((cat) => `
      <button class="pill ${state.category === cat ? "active" : ""}" data-cat="${cat}" type="button">${cat}</button>
    `).join("");
    catEl.querySelectorAll(".pill").forEach((b) => {
      b.addEventListener("click", () => {
        state.category = b.getAttribute("data-cat");
        renderAll();
      });
    });

    const typeOpts = [
      { k: "all", l: "全部类型" },
      { k: "commitments", l: "仅承诺/DDL" },
      { k: "alerts", l: "🔴 仅MISS/延期", danger: true },
      { k: "due_soon", l: "🟠 临近DDL" },
      { k: "facts", l: "仅客观事实" }
    ];
    const typeEl = document.getElementById("typePills");
    typeEl.innerHTML = `<span class="pill-label">状态</span>` + typeOpts.map((o) => `
      <button class="pill ${o.danger ? "danger-pill" : ""} ${state.typeFilter === o.k ? "active" : ""}" data-type="${o.k}" type="button">${o.l}</button>
    `).join("");
    typeEl.querySelectorAll(".pill").forEach((b) => {
      b.addEventListener("click", () => {
        state.typeFilter = b.getAttribute("data-type");
        renderAll();
      });
    });

    const trustOpts = [
      { k: "all", l: "全部来源" },
      { k: "official", l: "官方公告" },
      { k: "management", l: "管理层表态" },
      { k: "broker", l: "券商研报" },
      { k: "third_party", l: "三方数据" }
    ];
    const trustEl = document.getElementById("trustPills");
    trustEl.innerHTML = `<span class="pill-label">来源</span>` + trustOpts.map((o) => `
      <button class="pill ${state.trust === o.k ? "active" : ""}" data-trust="${o.k}" type="button">${o.l}</button>
    `).join("");
    trustEl.querySelectorAll(".pill").forEach((b) => {
      b.addEventListener("click", () => {
        state.trust = b.getAttribute("data-trust");
        renderAll();
      });
    });

    document.querySelectorAll(".view-btn").forEach((b) => {
      b.classList.toggle("active", b.getAttribute("data-view") === state.view);
    });
  }

  document.querySelectorAll(".view-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.view = b.getAttribute("data-view");
      renderAll();
    });
  });

  document.getElementById("searchInput").addEventListener("input", (e) => {
    state.search = e.target.value.trim().toLowerCase();
    renderAll();
  });

  function filterItems(items) {
    return items.filter((item) => {
      if (state.category !== "全部" && item.category !== state.category) return false;
      if (state.trust !== "all" && item.source_trust !== state.trust) return false;
      if (state.typeFilter === "commitments" && item.type !== "commitment") return false;
      if (state.typeFilter === "facts" && item.type !== "fact") return false;
      if (state.typeFilter === "alerts" && !["missed", "delayed"].includes(item.computedStatus)) return false;
      if (state.typeFilter === "due_soon" && item.computedStatus !== "due_soon") return false;
      if (state.typeFilter === "pending" && item.computedStatus !== "pending") return false;
      if (state.search) {
        const hay = [
          item.title, item.summary, item.quote, item.impact,
          item.category, item.source?.doc, item.source?.ref, item.ddl, item.announced_date
        ].join(" ").toLowerCase();
        if (!hay.includes(state.search)) return false;
      }
      return true;
    });
  }

  function renderTrackStrip(item) {
    if (item.type !== "commitment") return "";
    const parts = [];
    if (item.announced_date) parts.push(`<strong>发声</strong> ${esc(item.announced_date)}`);
    if (item.original_ddl && item.original_ddl !== item.ddl) {
      parts.push(`<strong>原DDL</strong> <del>${esc(item.original_ddl)}</del> → <strong>现DDL</strong> ${esc(item.ddl)}`);
    } else if (item.ddl) {
      parts.push(`<strong>DDL</strong> ${esc(item.ddl)}`);
    }
    if (item.actual_date) {
      parts.push(`<strong>实际落地</strong> ${esc(item.actual_date)}`);
    } else if (item.computedStatus === "missed" && item.daysToDdl !== null) {
      parts.push(`<strong style="color:var(--red);">已逾期 ${Math.abs(item.daysToDdl)} 天未见落地</strong>`);
    } else if (item.computedStatus === "due_soon" && item.daysToDdl !== null) {
      parts.push(`<strong style="color:var(--amber);">距DDL仅剩 ${item.daysToDdl} 天</strong>`);
    }
    return `<div class="track-strip">${parts.join(" <span>·</span> ")}</div>`;
  }

  function buildViewerUrl(cite, item, citeIdx) {
    if (!cite || !cite.file) return cite?.pdf || "";
    const isGhPages = location.pathname.startsWith("/investment-research/");
    const viewerBase = isGhPages ? "/investment-research/viewer.html" : "/viewer.html";
    const qs = new URLSearchParams({
      file: cite.file,
      company: RAW.company.name || "",
      eventId: item.id || "",
      eventTitle: item.title || "",
      citeIdx: String(citeIdx),
      back: location.pathname + location.search
    });
    if (cite.pdf) qs.set("pdf", cite.pdf);
    if (cite.start) qs.set("hlStart", cite.start);
    if (cite.end) qs.set("hlEnd", cite.end);
    if (cite.distance !== undefined && cite.distance !== null && cite.distance !== "") {
      qs.set("hlDist", String(cite.distance));
    }
    return `${viewerBase}?${qs.toString()}`;
  }

  function shortCiteLabel(cite, idx, total) {
    if (cite.short_label) return cite.short_label;
    const lbl = String(cite.label || "").replace(/（[^）]*）/g, "").replace(/\([^)]*\)/g, "").trim();
    if (total <= 1) return "原文划线";
    return lbl.length > 10 ? lbl.slice(0, 10) + "…" : (lbl || `出处${idx + 1}`);
  }

  function renderCitePills(item) {
    const cites = (Array.isArray(item.citations) ? item.citations : []).filter((c) => c && c.file);
    if (!cites.length) return "";
    return cites.map((c, idx) => `
      <a class="cite-jump-link" href="${esc(buildViewerUrl(c, item, idx))}" onclick="event.stopPropagation()" title="${esc(c.label || '')}" style="display:inline-flex;align-items:center;gap:2px;padding:2px 7px;border-radius:999px;background:rgba(234,88,12,0.09);border:1px solid rgba(234,88,12,0.28);color:#ea580c;font-size:11.5px;font-weight:700;text-decoration:none;white-space:nowrap;">📌 ${esc(shortCiteLabel(c, idx, cites.length))} ↗</a>
    `).join("");
  }

  function renderTimelineCard(item) {
    const st = STATUS_META[item.computedStatus];
    const trust = TRUST_META[item.source_trust] || TRUST_META.official;
    let dateSub = "";
    let dateSubCls = "";
    if (item.type === "commitment") {
      if (item.computedStatus === "missed" && item.daysToDdl !== null) {
        dateSub = `逾期 ${Math.abs(item.daysToDdl)} 天`;
        dateSubCls = "overdue";
      } else if (item.computedStatus === "due_soon" && item.daysToDdl !== null) {
        dateSub = `剩 ${item.daysToDdl} 天`;
        dateSubCls = "soon";
      } else if (item.computedStatus === "pending" && item.daysToDdl !== null) {
        dateSub = `DDL · 剩 ${item.daysToDdl} 天`;
      } else if (item.computedStatus === "delayed") {
        dateSub = `延至 ${item.ddl}`;
        dateSubCls = "overdue";
      } else if (item.computedStatus === "beat") {
        dateSub = "提前落地";
      } else if (item.computedStatus === "met") {
        dateSub = "如期落地";
      }
    }

    return `
      <article class="tl-item status-${item.computedStatus}" data-id="${esc(item.id)}">
        <div class="tl-dot"></div>
        <div class="tl-date">
          <div class="tl-date-main">${esc(item.anchorStr)}</div>
          ${dateSub ? `<div class="tl-date-sub ${dateSubCls}">${esc(dateSub)}</div>` : ""}
        </div>
        <div class="tl-card">
          <div class="card-head">
            <div class="card-badges">
              <span class="badge ${st.cls}">${st.label}</span>
              <span class="tag">${esc(item.category)}</span>
              <span class="tag ${trust.cls}">${trust.label}</span>
            </div>
          </div>
          <div class="card-title">${esc(item.title)}</div>
          <p class="card-summary">${esc(item.summary)}</p>
          ${renderTrackStrip(item)}
          <div class="card-foot">
            <span>出处：${esc(item.source?.doc || "")}${item.source?.ref ? " · " + esc(item.source.ref) : ""}</span>
            <span style="display:inline-flex;flex-wrap:wrap;align-items:center;gap:6px;">
              ${renderCitePills(item)}
              <span style="color:var(--accent);font-weight:600;">详情 →</span>
            </span>
          </div>
        </div>
      </article>
    `;
  }

  function renderTimeline(filtered, allItems) {
    const main = document.getElementById("mainContent");
    if (!filtered.length) {
      main.innerHTML = `<div class="empty-state">当前筛选条件下没有匹配的时间轴记录，试试清空关键词或切换筛选。</div>`;
      return;
    }

    const future = filtered
      .filter((i) => i.isFutureSlot)
      .sort((a, b) => b.anchorDate - a.anchorDate);
    const past = filtered
      .filter((i) => !i.isFutureSlot)
      .sort((a, b) => b.anchorDate - a.anchorDate);

    let htmlStr = `<div class="timeline-wrap">`;
    if (future.length) {
      htmlStr += `<div class="section-banner">未来 DDL 与待验证催化（${future.length} 项）</div>`;
      htmlStr += future.map(renderTimelineCard).join("");
    }
    htmlStr += `
      <div class="today-divider">
        <span class="today-pill">📍 今天 · 基准日 ${esc(state.asOf)}</span>
        <div class="today-line"></div>
      </div>
    `;
    if (past.length) {
      htmlStr += `<div class="section-banner">历史事实、已兑现与已逾期/延期记录（${past.length} 项）</div>`;
      htmlStr += past.map(renderTimelineCard).join("");
    }
    htmlStr += `</div>`;

    main.innerHTML = htmlStr;
    main.querySelectorAll(".tl-item").forEach((el) => {
      el.addEventListener("click", () => openDrawer(el.getAttribute("data-id"), allItems));
    });
  }

  function renderTable(filtered, allItems) {
    const main = document.getElementById("mainContent");
    const rows = filtered
      .filter((i) => i.type === "commitment")
      .sort((a, b) => {
        const diff = STATUS_META[a.computedStatus].order - STATUS_META[b.computedStatus].order;
        return diff !== 0 ? diff : b.anchorDate - a.anchorDate;
      });

    if (!rows.length) {
      main.innerHTML = `<div class="empty-state">当前筛选下没有「承诺/DDL」条目。切换到「全部类型」或「仅承诺/DDL」查看对账表。</div>`;
      return;
    }

    main.innerHTML = `
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>状态</th>
              <th>承诺 / 关键节点</th>
              <th>发声日</th>
              <th>原 DDL</th>
              <th>现 DDL / 实际落地</th>
              <th>来源等级与出处</th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((item) => {
              const st = STATUS_META[item.computedStatus];
              const trust = TRUST_META[item.source_trust] || TRUST_META.official;
              let actualCol = item.actual_date || item.ddl || "—";
              if (item.computedStatus === "missed" && item.daysToDdl !== null) {
                actualCol = `<strong style="color:var(--red);">已逾期 ${Math.abs(item.daysToDdl)} 天</strong>`;
              } else if (item.computedStatus === "due_soon" && item.daysToDdl !== null) {
                actualCol = `${esc(item.ddl)} <strong style="color:var(--amber);">(剩${item.daysToDdl}天)</strong>`;
              } else if (item.computedStatus === "delayed") {
                actualCol = `<strong style="color:var(--red);">延至 ${esc(item.ddl)}</strong>`;
              }
              return `
                <tr class="row-${item.computedStatus}" data-id="${esc(item.id)}">
                  <td><span class="badge ${st.cls}">${st.short}</span></td>
                  <td>
                    <div style="font-weight:700;margin-bottom:3px;">${esc(item.title)}</div>
                    <div style="font-size:12px;color:var(--text-secondary);">${esc(item.summary)}</div>
                  </td>
                  <td style="white-space:nowrap;font-family:monospace;">${esc(item.announced_date || "—")}</td>
                  <td style="white-space:nowrap;font-family:monospace;">${esc(item.original_ddl || item.ddl || "—")}</td>
                  <td style="white-space:nowrap;">${actualCol}</td>
                  <td>
                    <span class="tag ${trust.cls}" style="margin-bottom:4px;">${trust.label}</span>
                    <div style="font-size:12px;color:var(--text-muted);margin-bottom:5px;">${esc(item.source?.doc || "")} ${esc(item.source?.ref || "")}</div>
                    <div style="display:flex;flex-wrap:wrap;gap:5px;">${renderCitePills(item)}</div>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
      <div class="mobile-table-cards">
        ${rows.map((item) => {
          const st = STATUS_META[item.computedStatus];
          const trust = TRUST_META[item.source_trust] || TRUST_META.official;
          let actualCol = esc(item.actual_date || item.ddl || "—");
          if (item.computedStatus === "missed" && item.daysToDdl !== null) {
            actualCol = `<span style="color:var(--red);">逾期 ${Math.abs(item.daysToDdl)}天</span>`;
          } else if (item.computedStatus === "due_soon" && item.daysToDdl !== null) {
            actualCol = `<span style="color:var(--amber);">剩 ${item.daysToDdl}天</span>`;
          } else if (item.computedStatus === "delayed") {
            actualCol = `<span style="color:var(--red);">延至 ${esc(item.ddl)}</span>`;
          }
          return `
            <article class="m-rec-card row-${item.computedStatus}" data-id="${esc(item.id)}">
              <div class="card-head">
                <div class="card-badges">
                  <span class="badge ${st.cls}">${st.label}</span>
                  <span class="tag ${trust.cls}">${trust.label}</span>
                </div>
              </div>
              <div class="card-title">${esc(item.title)}</div>
              <p class="card-summary">${esc(item.summary)}</p>
              <div class="m-rec-grid">
                <div><div class="m-rec-k">发声日</div><div class="m-rec-v">${esc(item.announced_date || "—")}</div></div>
                <div><div class="m-rec-k">原 DDL</div><div class="m-rec-v">${esc(item.original_ddl || item.ddl || "—")}</div></div>
                <div><div class="m-rec-k">现状 / 落地</div><div class="m-rec-v">${actualCol}</div></div>
              </div>
              <div class="card-foot">
                <span style="display:inline-flex;flex-wrap:wrap;gap:5px;">${renderCitePills(item) || esc(item.source?.doc || "")}</span>
                <span style="color:var(--accent);font-weight:600;">详情 →</span>
              </div>
            </article>
          `;
        }).join("")}
      </div>
    `;

    main.querySelectorAll("tbody tr, .m-rec-card").forEach((el) => {
      el.addEventListener("click", () => openDrawer(el.getAttribute("data-id"), allItems));
    });
  }

  function openDrawer(id, allItems) {
    const item = allItems.find((i) => i.id === id);
    if (!item) return;
    const st = STATUS_META[item.computedStatus];
    const trust = TRUST_META[item.source_trust] || TRUST_META.official;

    const revHtml = Array.isArray(item.revisions) && item.revisions.length
      ? `
        <div>
          <h4 class="drawer-section-title">变更与兑现追踪链（防静默改口）</h4>
          <ul class="rev-list">
            ${item.revisions.map((r) => `
              <li class="rev-item">
                <strong style="font-family:monospace;">${esc(r.date)}</strong> · ${esc(r.note)}
              </li>
            `).join("")}
          </ul>
        </div>
      `
      : "";

    const citations = Array.isArray(item.citations) ? item.citations : [];
    const citeLinksHtml = citations.length
      ? `
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:8px;">
          ${citations.map((c, idx) => {
            const vUrl = buildViewerUrl(c, item, idx);
            const hasAnchor = Boolean(c.start);
            return `
              <div style="padding:10px 12px;border:1px solid var(--border);border-radius:9px;background:var(--bg);display:flex;flex-direction:column;gap:6px;">
                <div style="font-size:13px;font-weight:700;color:var(--text);">${esc(c.label || c.file || "关联原文")}</div>
                ${hasAnchor ? `<div style="font-size:11.5px;color:var(--text-muted);font-family:ui-monospace,SFMono-Regular,Menlo,monospace;">锚点：${esc(c.start)}${c.end ? " … " + esc(c.end) + `（距${c.distance ?? "?"}字）` : ""}</div>` : ""}
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                  ${c.file ? `<a class="btn" href="${esc(vUrl)}" style="border-color:#ea580c;color:#ea580c;font-weight:600;">📌 直达原文并划线 ↗</a>` : ""}
                  ${c.pdf ? `<a class="btn" href="${esc(c.pdf)}" target="_blank" rel="noopener">官方 PDF ↗</a>` : ""}
                </div>
              </div>
            `;
          }).join("")}
        </div>
      `
      : (item.source?.url ? `<a class="btn" href="${esc(item.source.url)}" target="_blank" rel="noopener">打开原文链接 ↗</a>` : "");

    document.getElementById("drawerContent").innerHTML = `
      <div class="drawer-handle"></div>
      <div class="drawer-head">
        <div>
          <div class="card-badges" style="margin-bottom:8px;">
            <span class="badge ${st.cls}">${st.label}</span>
            <span class="tag">${esc(item.category)}</span>
            <span class="tag ${trust.cls}">${trust.label}</span>
          </div>
          <h2 style="margin:0;font-size:19px;line-height:1.35;">${esc(item.title)}</h2>
        </div>
        <button class="drawer-close" id="drawerCloseBtn" type="button">×</button>
      </div>
      ${renderTrackStrip(item)}
      <div>
        <h4 class="drawer-section-title">事件摘要</h4>
        <p style="margin:0;font-size:14px;">${esc(item.summary)}</p>
      </div>
      ${item.quote ? `
        <div>
          <h4 class="drawer-section-title">原文 / 管理层原话摘录</h4>
          <blockquote class="quote-box">${esc(item.quote)}</blockquote>
        </div>
      ` : ""}
      ${item.impact ? `
        <div>
          <h4 class="drawer-section-title">投资含义与跟踪要点</h4>
          <p style="margin:0;font-size:14px;color:var(--text-secondary);">${esc(item.impact)}</p>
        </div>
      ` : ""}
      ${revHtml}
      <div>
        <h4 class="drawer-section-title">出处核验与原文划线</h4>
        <p style="margin:0 0 8px;font-size:13.5px;color:var(--text-secondary);">
          ${esc(item.source?.doc || "未标注")}${item.source?.ref ? " · " + esc(item.source.ref) : ""}
        </p>
        ${citeLinksHtml}
      </div>
    `;

    const backdrop = document.getElementById("drawerBackdrop");
    backdrop.classList.add("open");
    document.getElementById("drawerCloseBtn").addEventListener("click", closeDrawer);
  }

  function closeDrawer() {
    document.getElementById("drawerBackdrop").classList.remove("open");
  }
  document.getElementById("drawerBackdrop").addEventListener("click", (e) => {
    if (e.target.id === "drawerBackdrop") closeDrawer();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });

  function renderAll() {
    const items = enrichItems();
    renderHeader();
    renderKpis(items);
    renderAlertPanel(items);
    renderToolbar();
    const filtered = filterItems(items);
    if (state.view === "timeline") {
      renderTimeline(filtered, items);
    } else {
      renderTable(filtered, items);
    }
  }

  renderAll();
})();
</script>
</body>
</html>
"""


def _load_manifest_map(company_dir: Path) -> dict[str, dict[str, str]]:
    manifest = company_dir / "公告" / "manifest.jsonl"
    result: dict[str, dict[str, str]] = {}
    if not manifest.exists():
        return result
    for line in manifest.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        ann_id = str(rec.get("id", "")).strip()
        if not ann_id:
            continue
        md_rel = (rec.get("markdown") or {}).get("path", "")
        pdf_url = rec.get("url_zh") or rec.get("url_en") or (rec.get("local") or {}).get("source_url", "")
        result[ann_id] = {
            "file": f"公司/{company_dir.name}/公告/{md_rel}" if md_rel else "",
            "pdf": pdf_url or "",
        }
    return result


def _strip_md_for_match(text: str) -> str:
    # Strip YAML frontmatter
    if text.startswith("---\n"):
        end_fm = text.find("\n---\n", 4)
        if end_fm != -1:
            text = text[end_fm + 5 :]
    # Strip HTML comments & simple inline tags/markdown markers so matching mirrors viewer.html DOM text
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"^\s*#{1,6}\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\|?[\s:-]+\|[\s|:-]*$", "", text, flags=re.M)
    text = text.replace("|", "").replace("`", "")
    return text


def _norm_text(s: str) -> str:
    return "".join(s.split()).lower()


def _verify_anchor(md_path: Path, start: str, end: str, distance: int | None) -> tuple[int, int | None]:
    if not md_path.exists() or not start:
        return (0, None)
    raw = md_path.read_text(encoding="utf-8", errors="ignore")
    norm = _norm_text(_strip_md_for_match(raw))
    n_start = _norm_text(start)
    n_end = _norm_text(end)
    if not n_start:
        return (0, None)

    starts: list[int] = []
    pos = 0
    while True:
        idx = norm.find(n_start, pos)
        if idx == -1:
            break
        starts.append(idx)
        pos = idx + 1
    if not starts:
        return (0, None)
    if not n_end:
        return (len(starts), 0)

    tol = max(40, round(distance * 0.45)) if distance is not None else 800
    best_gap: int | None = None
    best_err: int | None = None
    matches = 0
    for sp in starts:
        after = sp + len(n_start)
        min_e = max(after, after + distance - tol) if distance is not None else after
        max_e = after + distance + tol if distance is not None else after + 800
        ep = norm.find(n_end, min_e)
        while ep != -1 and ep <= max_e:
            matches += 1
            gap = ep - after
            err = abs(gap - distance) if distance is not None else gap
            if best_err is None or err < best_err:
                best_err = err
                best_gap = gap
            ep = norm.find(n_end, ep + 1)
    return (matches, best_gap)


def build_company_timeline(company_dir: Path, verify: bool = True) -> Path:
    json_path = company_dir / "时间轴.json"
    if not json_path.exists():
        raise FileNotFoundError(f"未找到数据文件: {json_path}")

    data = json.loads(json_path.read_text(encoding="utf-8"))
    manifest_map = _load_manifest_map(company_dir)

    # Resolve announcement_id -> file/pdf and optionally verify anchor uniqueness
    warn_count = 0
    ok_count = 0
    for ev in data.get("events", []):
        for ci, cite in enumerate(ev.get("citations") or []):
            ann_id = str(cite.get("announcement_id", "")).strip()
            if ann_id and ann_id in manifest_map:
                if not cite.get("file"):
                    cite["file"] = manifest_map[ann_id]["file"]
                if not cite.get("pdf"):
                    cite["pdf"] = manifest_map[ann_id]["pdf"]
            if verify and cite.get("file") and cite.get("start"):
                md_abs = ROOT_DIR / cite["file"]
                matches, gap = _verify_anchor(
                    md_abs,
                    cite.get("start", ""),
                    cite.get("end", ""),
                    cite.get("distance"),
                )
                if matches == 1:
                    ok_count += 1
                elif matches > 1:
                    ok_count += 1
                    print(f"  [WARN] {ev['id']}[{ci}] 命中 {matches} 处（取最近 gap={gap}）: {cite.get('label')}")
                else:
                    warn_count += 1
                    print(f"  [MISS] {ev['id']}[{ci}] 未命中: {cite.get('label')} -> {cite.get('file')}")

    if verify and (ok_count or warn_count):
        print(f"  锚点校验: 命中 {ok_count} 条，未命中 {warn_count} 条")

    company = data.get("company", {})
    title = f"{company.get('name', company_dir.name)} ({company.get('code', '')}) · 公司时间轴与承诺对账"
    safe_json = json.dumps(data, ensure_ascii=False, indent=2).replace("</script>", "<\\/script>")

    out_html = (
        HTML_TEMPLATE.replace("__PAGE_TITLE__", html.escape(title))
        .replace("__TIMELINE_JSON__", safe_json)
    )
    out_path = company_dir / "时间轴.html"
    out_path.write_text(out_html, encoding="utf-8")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build company timeline HTML from 时间轴.json")
    parser.add_argument("--company", help="公司目录名（如 地平线机器人）")
    parser.add_argument("--all", action="store_true", help="构建所有包含 时间轴.json 的公司")
    args = parser.parse_args()

    targets: list[Path] = []
    if args.all:
        for p in sorted(COMPANIES_DIR.iterdir()):
            if p.is_dir() and (p / "时间轴.json").exists():
                targets.append(p)
    elif args.company:
        targets.append(COMPANIES_DIR / args.company)
    else:
        parser.error("请指定 --company <公司名> 或 --all")

    for target in targets:
        out = build_company_timeline(target)
        print(f"OK: {out}")


if __name__ == "__main__":
    main()
