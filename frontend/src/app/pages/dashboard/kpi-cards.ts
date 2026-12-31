import { Component, computed, input } from '@angular/core';
import { change, inrShort, int, monthLabel, pct } from '../../core/format';
import { Kpis } from '../../core/models';

interface Card {
  label: string;
  value: string;
  definition: string;
  note: string;
  delta: string | null;
  good: boolean | null; // is the change good news?
}

@Component({
  selector: 'app-kpi-cards',
  template: `
    <div class="kpis">
      @for (c of cards(); track c.label) {
        <section class="card kpi" [attr.aria-label]="c.label">
          <h3 class="label" [title]="c.definition">{{ c.label }}</h3>
          <div class="value num">{{ c.value }}</div>
          @if (c.delta) {
            <div class="delta" [class.up]="c.good === true" [class.down]="c.good === false">{{ c.delta }} <span class="muted">vs {{ prevLabel() }}</span></div>
          }
          <p class="note small muted">{{ c.note }}</p>
        </section>
      }
    </div>
  `,
  styles: `
    .kpis { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; }
    @media (max-width: 1100px) { .kpis { grid-template-columns: repeat(3, 1fr); } }
    @media (max-width: 600px) { .kpis { grid-template-columns: 1fr 1fr; } }
    .kpi { padding: 14px 16px; display: flex; flex-direction: column; gap: 4px; }
    .label { font-size: 12px; font-weight: 600; color: var(--muted); cursor: help; }
    .value { font-size: 26px; font-weight: 700; color: var(--navy); letter-spacing: -0.01em; }
    .note { margin-top: 2px; }
  `,
})
export class KpiCards {
  readonly kpis = input.required<Kpis>();
  readonly previous = input<Kpis | null>(null);
  readonly previousMonth = input<string | null>(null);

  protected readonly prevLabel = computed(() => monthLabel(this.previousMonth()));

  protected readonly cards = computed<Card[]>(() => {
    const k = this.kpis();
    const p = this.previous();
    const rel = (cur: number | null, prev: number | null | undefined, higherIsGood = true) => {
      const c = p ? change(cur, prev) : null;
      if (c === null) return { delta: null, good: null };
      return { delta: `${c >= 0 ? '▲' : '▼'} ${Math.abs(c).toFixed(1)}%`, good: c === 0 ? null : (c > 0) === higherIsGood };
    };
    const pts = p && k.gp_pct !== null && p.gp_pct !== null ? k.gp_pct - p.gp_pct : null;
    const cancelledShare = k.jobs ? ((k.cancelled_jobs ?? 0) / (k.jobs + (k.cancelled_jobs ?? 0))) * 100 : 0;
    return [
      {
        label: 'Revenue', value: inrShort(k.revenue),
        definition: 'Sum of billed revenue in INR for all non-cancelled jobs booked in the period. USD/AED converted at the monthly average rate.',
        note: `${inrShort(k.uninvoiced_amount)} of it not yet invoiced`, ...rel(k.revenue, p?.revenue),
      },
      {
        label: 'Gross profit', value: inrShort(k.gp),
        definition: 'Revenue minus cost, non-cancelled jobs, INR.',
        note: `Cost ${inrShort(k.cost)}`, ...rel(k.gp, p?.gp),
      },
      {
        label: 'GP %', value: pct(k.gp_pct),
        definition: 'Total gross profit ÷ total revenue (weighted), not an average of job margins.',
        note: 'Weighted: total GP ÷ total revenue',
        delta: pts === null ? null : `${pts >= 0 ? '▲' : '▼'} ${Math.abs(pts).toFixed(1)} pts`, good: pts === null || pts === 0 ? null : pts > 0,
      },
      {
        label: 'Jobs', value: int(k.jobs),
        definition: 'Non-cancelled jobs booked in the period. Cancelled jobs are counted separately.',
        note: `+${int(k.cancelled_jobs ?? 0)} cancelled (${cancelledShare.toFixed(1)}%)`, ...rel(k.jobs, p?.jobs),
      },
      {
        label: 'Avg days, invoice → payment', value: k.avg_days_to_pay === null ? '–' : `${k.avg_days_to_pay.toFixed(1)} days`,
        definition: 'Mean days from invoice date to payment date, over PAID invoices only. Open invoices are shown separately because they would otherwise be invisible here.',
        note: `${int(k.paid_invoices)} paid · ${inrShort(k.open_amount)} open · ${inrShort(k.overdue_amount)} over 60 days`,
        ...rel(k.avg_days_to_pay, p?.avg_days_to_pay, false),
      },
    ];
  });
}
