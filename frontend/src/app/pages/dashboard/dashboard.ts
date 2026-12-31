import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { httpResource } from '@angular/common/http';
import { ActivatedRoute, Router } from '@angular/router';
import { ChartConfiguration, Plugin } from 'chart.js';
import { dateLabel, monthLabel, inrShort, pct } from '../../core/format';
import { FORMAT_PIPES } from '../../core/format.pipes';
import { MetaStore } from '../../core/meta.store';
import { BranchRow, Dashboard, FILTER_KEYS, Filters, PersonRow } from '../../core/models';
import { ChartComponent } from '../../shared/chart';
import { CellDef, Col, DataTable } from '../../shared/data-table';
import { ExceptionsPanel } from './exceptions-panel';
import { FilterBar } from './filter-bar';
import { JobDrawer } from './job-drawer';
import { KpiCards } from './kpi-cards';

const ZONE_COLORS: Record<string, string> = { West: '#2b84a8', North: '#143a63', South: '#7a5ea8', East: '#c8812a' };

/** Draws the branch name next to each bubble so the quadrant chart reads without hovering. */
const bubbleLabels: Plugin<'bubble'> = {
  id: 'bubbleLabels',
  afterDatasetsDraw(chart) {
    const { ctx } = chart;
    ctx.save();
    ctx.font = '11px sans-serif';
    ctx.fillStyle = '#17222e';
    chart.data.datasets.forEach((ds, i) => {
      if (chart.getDatasetMeta(i).type !== 'bubble') return;
      chart.getDatasetMeta(i).data.forEach((el, j) => {
        const p = ds.data[j] as unknown as { label?: string; r: number };
        if (p?.label) ctx.fillText(p.label, el.x + p.r + 3, el.y + 4);
      });
    });
    ctx.restore();
  },
};

type SortKey = 'revenue' | 'gp';

@Component({
  selector: 'app-dashboard',
  imports: [FilterBar, KpiCards, ExceptionsPanel, JobDrawer, ChartComponent, DataTable, CellDef, ...FORMAT_PIPES],
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.scss',
})
export class DashboardPage {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly meta = inject(MetaStore).meta;

  private readonly query = toSignal(this.route.queryParamMap, { initialValue: this.route.snapshot.queryParamMap });
  /** Filters live in the URL so any view can be bookmarked or sent to a branch head. */
  protected readonly filters = computed<Filters>(() => {
    const q = this.query();
    const f: Filters = {};
    for (const k of FILTER_KEYS) {
      const v = q.get(k);
      if (v) f[k] = v;
    }
    return f;
  });

  protected readonly res = httpResource<Dashboard>(() => ({ url: '/api/dashboard/', params: { ...this.filters() } as Record<string, string> }));
  /** Keep showing the last result while new filters load (no flashing). */
  protected readonly data = linkedSignal<Dashboard | undefined, Dashboard | undefined>({
    source: () => (this.res.hasValue() ? this.res.value() : undefined),
    computation: (next, prev) => next ?? prev?.value,
  });

  protected readonly selectedJob = signal<string | null>(null);
  protected readonly peopleSort = signal<SortKey>('gp');

  protected readonly scopeLabel = computed(() => {
    const f = this.filters();
    const parts = [f.salesperson, f.branch ?? f.zone ?? 'All zones', f.mode, f.direction].filter(Boolean);
    const asOf = this.data()?.as_of;
    // Overdue and ageing are measured to the latest date in the data, so say which date that is.
    return `${parts.join(' · ')} · ${f.month ? monthLabel(f.month) : 'Sep–Nov 2026 bookings'}`
      + (asOf ? ` · data as of ${dateLabel(asOf)}` : '');
  });

  protected readonly people = computed<PersonRow[]>(() => {
    const d = this.data();
    if (!d) return [];
    const key = this.peopleSort();
    return [...d.salespeople].sort((a, b) => b[key] - a[key]);
  });
  protected readonly peopleCols = computed<Col<PersonRow>[]>(() => {
    const gp = this.peopleSort() === 'gp';
    return [
      { key: 'rank', label: '#', cls: 'num', sort: (p) => (gp ? p.rank_gp : p.rank_revenue) },
      { key: 'salesperson', label: 'Salesperson', sort: (p) => p.salesperson },
      { key: 'primary', label: gp ? 'Gross profit' : 'Revenue', cls: 'bar-cell num', sort: (p) => p[this.peopleSort()] },
      { key: 'secondary', label: gp ? 'Revenue' : 'Gross profit', align: 'right', cls: 'num', sort: (p) => (gp ? p.revenue : p.gp) },
      { key: 'gp_pct', label: 'GP %', align: 'right', cls: 'num', sort: (p) => p.gp_pct ?? -1, tip: 'Weighted: total GP ÷ total revenue' },
      { key: 'jobs', label: 'Jobs', align: 'right', cls: 'num', sort: (p) => p.jobs },
      { key: 'avg_job_value', label: 'Avg job', align: 'right', cls: 'num', sort: (p) => p.avg_job_value ?? -1, tip: 'Revenue ÷ jobs' },
      { key: 'overdue_amount', label: 'Overdue >60d', align: 'right', cls: 'num', sort: (p) => p.overdue_amount, tip: 'Invoices still unpaid more than 60 days after the invoice date, measured to the data as-of date' },
      { key: 'other_rank', label: `Rank by ${gp ? 'revenue' : 'GP'}`, align: 'right', cls: 'num muted', sort: (p) => (gp ? p.rank_revenue : p.rank_gp) },
    ];
  });
  protected readonly personText = (p: PersonRow) => `${p.salesperson} ${p.branch}`;
  protected readonly peopleMax = computed(() => Math.max(1, ...this.people().map((p) => p[this.peopleSort()])));

  protected readonly branches = computed<BranchRow[]>(() => this.data()?.branches ?? []);
  protected readonly branchRowClass = (b: BranchRow) => (this.filters().branch === b.branch ? 'sel' : '');
  protected readonly branchCols: Col<BranchRow>[] = [
    { key: 'branch', label: 'Branch', sort: (b) => b.branch },
    { key: 'revenue', label: 'Revenue', cls: 'bar-cell num', sort: (b) => b.revenue },
    { key: 'gp', label: 'GP', align: 'right', cls: 'num', sort: (b) => b.gp },
    { key: 'gp_pct', label: 'GP %', align: 'right', cls: 'num', sort: (b) => b.gp_pct ?? -1, tip: 'Weighted: total GP ÷ total revenue' },
    { key: 'jobs', label: 'Jobs', align: 'right', cls: 'num', sort: (b) => b.jobs },
    { key: 'avg_days_to_pay', label: 'Days to pay', align: 'right', cls: 'num', sort: (b) => b.avg_days_to_pay ?? -1, tip: 'Average days from invoice to payment, paid invoices only' },
    { key: 'overdue_amount', label: 'Overdue >60d', align: 'right', cls: 'num', sort: (b) => b.overdue_amount, tip: 'Invoices still unpaid more than 60 days after the invoice date, measured to the data as-of date' },
  ];
  protected readonly branchMax = computed(() => Math.max(1, ...(this.data()?.branches.map((b) => b.revenue) ?? [1])));

  protected readonly branchChart = computed<ChartConfiguration | null>(() => {
    const d = this.data();
    if (!d || d.branches.length < 2) return null;
    const maxJobs = Math.max(...d.branches.map((b) => b.jobs));
    const zones = [...new Set(d.branches.map((b) => b.zone))];
    const xs = d.branches.map((b) => b.revenue / 1e7);
    const avgX = xs.reduce((a, b) => a + b, 0) / xs.length;
    const overall = d.kpis.gp_pct ?? 0;
    const [minX, maxX] = [Math.min(...xs) * 0.92, Math.max(...xs) * 1.1];
    return {
      type: 'bubble',
      data: {
        datasets: [
          ...zones.map((z) => ({
            type: 'bubble' as const,
            label: z,
            backgroundColor: ZONE_COLORS[z] + 'cc',
            borderColor: ZONE_COLORS[z],
            data: d.branches.filter((b) => b.zone === z).map((b) => ({
              x: b.revenue / 1e7, y: b.gp_pct ?? 0, r: 6 + 10 * (b.jobs / maxJobs), label: b.branch,
            })),
          })),
          { type: 'line' as const, label: `Overall GP% (${pct(overall)})`, data: [{ x: minX, y: overall }, { x: maxX, y: overall }],
            borderColor: '#8796a8', borderDash: [5, 4], borderWidth: 1, pointRadius: 0 },
          { type: 'line' as const, label: 'Average branch revenue', data: [
              { x: avgX, y: Math.min(...d.branches.map((b) => b.gp_pct ?? 0)) - 0.4 },
              { x: avgX, y: Math.max(...d.branches.map((b) => b.gp_pct ?? 0)) + 0.4 }],
            borderColor: '#b5c0cc', borderDash: [2, 3], borderWidth: 1, pointRadius: 0 },
        ],
      },
      options: {
        layout: { padding: { right: 70 } },
        scales: {
          x: { type: 'linear', min: minX, max: maxX, title: { display: true, text: 'Revenue (₹ Cr)' } },
          y: { title: { display: true, text: 'GP %' }, ticks: { callback: (v) => `${v}%` } },
        },
        plugins: {
          legend: { position: 'bottom', labels: { boxWidth: 10, usePointStyle: true } },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const p = ctx.raw as { label?: string; x: number; y: number };
                return p.label ? `${p.label}: ₹${p.x.toFixed(2)} Cr, ${p.y.toFixed(1)}% GP` : (ctx.dataset.label ?? '');
              },
            },
          },
        },
      },
      plugins: [bubbleLabels as Plugin],
    } as ChartConfiguration;
  });

  protected readonly trendChart = computed<ChartConfiguration | null>(() => {
    const d = this.data();
    if (!d || !d.trend.length) return null;
    const selected = this.filters().month;
    return {
      type: 'bar',
      data: {
        labels: d.trend.map((t) => monthLabel(t.booking_month)),
        datasets: [
          { type: 'bar', label: 'Revenue (₹ Cr)', data: d.trend.map((t) => t.revenue / 1e7), yAxisID: 'y',
            backgroundColor: d.trend.map((t) => (!selected || t.booking_month === selected ? '#2b84a8' : '#c6dde8')), borderRadius: 4 },
          { type: 'line', label: 'GP %', data: d.trend.map((t) => t.gp_pct ?? 0), yAxisID: 'y1', borderColor: '#0c2a4b',
            backgroundColor: '#0c2a4b', tension: 0.25 },
        ],
      },
      options: {
        scales: {
          y: { beginAtZero: true, title: { display: true, text: '₹ Cr' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, ticks: { callback: (v) => `${v}%` }, suggestedMin: 10, suggestedMax: 20 },
        },
        plugins: { legend: { position: 'bottom', labels: { boxWidth: 10 } },
          tooltip: { callbacks: { label: (c) => (c.dataset.yAxisID === 'y1' ? `GP ${pct(c.parsed.y as number)}` : `Revenue ${inrShort((c.parsed.y as number) * 1e7)}`) } } },
      },
    } as ChartConfiguration;
  });

  setFilters(f: Filters) {
    const queryParams: Record<string, string | null> = {};
    for (const k of FILTER_KEYS) queryParams[k] = f[k] ?? null;
    this.router.navigate([], { queryParams, replaceUrl: true });
  }

  toggle(key: 'zone' | 'branch', value: string) {
    const f = { ...this.filters() };
    if (f[key] === value) {
      delete f[key];
      if (key === 'zone') { delete f.branch; delete f.salesperson; }
    } else {
      f[key] = value;
      if (key === 'branch') f.zone = this.data()?.branches.find((b) => b.branch === value)?.zone;
      if (key === 'zone') { delete f.branch; delete f.salesperson; }
    }
    this.setFilters(f);
  }

  ptsVs(v: number | null, base: number | null): number | null {
    return v === null || base === null ? null : v - base;
  }
}
