import { Component, computed } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { ChartConfiguration } from 'chart.js';
import { inrShort } from '../../core/format';
import { FORMAT_PIPES } from '../../core/format.pipes';
import { DataQuality, DqRule, DqTier } from '../../core/models';
import { ChartComponent } from '../../shared/chart';
import { CellDef, Col, DataTable } from '../../shared/data-table';

@Component({
  selector: 'app-data-quality',
  imports: [ChartComponent, DataTable, CellDef, ...FORMAT_PIPES],
  templateUrl: './data-quality.html',
  styleUrl: './data-quality.scss',
})
export class DataQualityPage {
  protected readonly res = httpResource<DataQuality>(() => '/api/data-quality/');

  protected readonly branchRules = computed(() => this.res.value()?.rules.filter((r) => r.branch_scope) ?? []);
  protected readonly sendBack = computed(() => this.res.value()?.rules.filter((r) => r.send_back) ?? []);
  protected tierRules(t: DqTier) { return t.rules.filter((r) => r.count > 0); }
  protected readonly fxRows = computed(() => {
    const fx = this.res.value()?.summary.fx;
    return Object.entries(fx?.usd_inr ?? {}).map(([month, usd]) => ({ month, usd, aed: (+usd / +(fx?.aed_per_usd_peg ?? 1)).toFixed(4) }));
  });
  protected readonly fxCols: Col<{ month: string; usd: string; aed: string }>[] = [
    { key: 'month', label: 'Booking month' },
    { key: 'usd', label: 'INR per USD', align: 'right', cls: 'num', value: (r) => r.usd },
    { key: 'aed', label: 'INR per AED', align: 'right', cls: 'num', value: (r) => r.aed },
  ];

  protected readonly beforeAfter = computed(() => {
    const d = this.res.value();
    if (!d) return [];
    const { headline: h, summary: s } = d;
    return [
      { metric: 'Revenue', kind: 'inr', before: h.before.revenue, after: h.after.revenue, change: h.revenue_change },
      { metric: 'Gross profit', kind: 'inr', before: h.before.gp, after: h.after.gp, change: h.gp_change },
      { metric: 'GP %', kind: 'pct', before: h.before.gp_pct, after: h.after.gp_pct, change: h.gp_pct_change },
      { metric: 'Rows / jobs', kind: 'jobs', before: h.before.rows, after: h.after.rows, change: 0,
        note: `+${s.cancelled_jobs} cancelled, ${s.rows_read - s.unique_jobs} duplicates` },
    ];
  });
  protected readonly beforeAfterCols: Col<{ metric: string }>[] = [
    { key: 'metric', label: '', cls: 'metric-cell' },
    { key: 'before', label: 'Raw sheet, summed as-is', align: 'right', cls: 'num' },
    { key: 'after', label: 'After cleaning', align: 'right', cls: 'num' },
    { key: 'change', label: 'Change', align: 'right', cls: 'num' },
  ];

  protected readonly exampleCols: Col<DqRule['examples'][number]>[] = [
    { key: 'job_no', label: 'Job', cls: 'nowrap' },
    { key: 'field', label: 'Field', value: (e) => e.field },
    { key: 'raw', label: 'In the sheet' },
    { key: 'used', label: 'Used' },
  ];

  protected readonly scoreCols: Col<DataQuality['scorecard'][number]>[] = [
    { key: 'branch', label: 'Branch', sort: (b) => b.branch },
    { key: 'jobs', label: 'Jobs', align: 'right', cls: 'num', sort: (b) => b.jobs, value: (b) => b.jobs },
    { key: 'issues', label: 'Issues', align: 'right', cls: 'num', sort: (b) => b.issues, value: (b) => b.issues },
    { key: 'per100', label: 'Per 100 jobs', align: 'right', cls: 'num', sort: (b) => b.per_100_jobs },
    { key: 'send', label: 'Send back' },
  ];

  protected readonly waterfall = computed<ChartConfiguration | null>(() => {
    const d = this.res.value();
    if (!d) return null;
    const steps = d.summary.waterfall;
    const cr = (v: number) => v / 1e7;
    const bars: [number, number][] = steps.map((s, i) =>
      i === 0 ? [0, cr(s.revenue)] : [cr(steps[i - 1].revenue), cr(s.revenue)],
    );
    bars.push([0, cr(steps[steps.length - 1].revenue)]);
    const short: Record<string, string> = { raw: 'Raw sheet', dedupe: '− Duplicates', fx: '+ USD/AED → ₹', decimal_shift: '10× fixes', cancelled: '− Cancelled' };
    const labels = [...steps.map((s) => short[s.step] ?? s.label), 'Clean'];
    const colors = bars.map(([a, b], i) =>
      i === 0 ? '#8796a8' : i === bars.length - 1 ? '#0c2a4b' : b >= a ? '#1b7a4b' : '#b42d23',
    );
    return {
      type: 'bar',
      data: { labels, datasets: [{ label: 'Revenue (₹ Cr)', data: bars, backgroundColor: colors, borderRadius: 3 }] },
      options: {
        indexAxis: 'x',
        scales: {
          y: { min: Math.floor(Math.min(...bars.flat().filter((v) => v > 0)) - 1), title: { display: true, text: '₹ Cr' } },
          x: { ticks: { autoSkip: false, maxRotation: 0 } },
        },
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (c) => {
            const [a, b] = c.raw as [number, number];
            const i = c.dataIndex;
            return i === 0 || i === bars.length - 1 ? inrShort(b * 1e7) : `${b >= a ? '+' : '−'}${inrShort(Math.abs(b - a) * 1e7)} → ${inrShort(b * 1e7)}`;
          } } },
        },
      },
    } as ChartConfiguration;
  });

  protected byBranch(r: { by_branch: Record<string, number> }): string {
    return Object.entries(r.by_branch).map(([b, n]) => `${b} ${n}`).join(' · ');
  }

  protected csv(branch?: string): string {
    return branch ? `/api/data-quality/send-back.csv?branch=${encodeURIComponent(branch)}` : '/api/data-quality/send-back.csv';
  }
}
