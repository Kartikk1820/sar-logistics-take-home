import { Component, ElementRef, effect, model, viewChild } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { DayPipe, InrPipe, PctPipe } from '../../core/format.pipes';
import { JobDetail } from '../../core/models';

/** Shows one job as the branch entered it and as the dashboard uses it, with every rule that fired. */
@Component({
  selector: 'app-job-drawer',
  imports: [InrPipe, PctPipe, DayPipe],
  template: `
    <dialog #dlg class="sheet" aria-labelledby="job-title" (close)="jobNo.set(null)">
      <div class="sheet-head">
        <h2 id="job-title">Job {{ jobNo() }}</h2>
        <button class="btn ghost" (click)="dlg.close()" aria-label="Close">✕</button>
      </div>
      <div class="sheet-body">
        @if (job.hasValue()) {
          @let j = job.value();
          <dl class="kv">
            <dt>Customer</dt><dd>{{ j.customer }}</dd>
            <dt>Branch</dt><dd>{{ j.branch }} ({{ j.zone }}) · {{ j.salesperson }}</dd>
            <dt>Route</dt><dd>{{ j.origin }} → {{ j.destination }} · {{ j.mode }} {{ j.direction }}</dd>
            <dt>Status</dt><dd>{{ j.status }}</dd>
            <dt>Booked</dt><dd>{{ j.booking_date | day }}</dd>
            <dt>Invoiced</dt><dd>{{ j.invoice_date | day }}</dd>
            <dt>Paid</dt><dd>{{ j.payment_date | day }} @if (j.days_to_pay !== null) { <span class="muted">({{ j.days_to_pay }} days)</span> }
              @if (j.days_outstanding !== null) { <span class="pill warn">open {{ j.days_outstanding }} days</span> }</dd>
            <dt>Revenue</dt><dd class="num">{{ j.revenue_inr | inr: 'full' }} @if (j.currency !== 'INR') { <span class="muted">({{ j.currency }} {{ j.revenue_orig }} × {{ j.fx_rate }})</span> }</dd>
            <dt>Cost</dt><dd class="num">{{ j.cost_inr | inr: 'full' }}</dd>
            <dt>Gross profit</dt><dd class="num">{{ j.gp_inr | inr: 'full' }} ({{ j.gp_pct | pct }})</dd>
          </dl>

          <p class="verdict" [class]="'verdict v-' + j.dq_status"><strong>{{ j.dq_label }}.</strong> {{ j.dq_answer }}</p>
          <h3 class="sub">Data quality checks on this job</h3>
          @if (j.issues.length) {
            <ul class="issues">
              @for (i of j.issues; track $index) {
                <li><span class="pill" [class.good]="i.action === 'fixed'" [class.warn]="i.action === 'flagged'" [class.neutral]="i.action === 'excluded'">{{ i.action }}</span>
                  <strong>{{ i.title }}</strong>
                  <div class="small">{{ i.field }}: <code>{{ i.raw_value }}</code> → <code>{{ i.clean_value }}</code></div>
                  @if (i.note) { <div class="small muted">{{ i.note }}</div> }
                </li>
              }
            </ul>
          } @else {
            <p class="muted small">No issues: this row was clean.</p>
          }

          <h3 class="sub">As entered in the sheet (row {{ j.source_row }})</h3>
          <dl class="kv small raw">
            @for (e of rawEntries(j); track e[0]) { <dt>{{ e[0] }}</dt><dd><code>{{ e[1] }}</code></dd> }
          </dl>
        } @else if (job.error()) {
          <p class="state">Could not load this job.</p>
        } @else {
          <div class="skeleton"></div>
        }
      </div>
    </dialog>
  `,
  styles: `
    .sub { margin: 18px 0 8px; }
    .verdict { margin: 12px 0 0; padding: 8px 10px; border-radius: 8px; border-left: 4px solid var(--line); background: #f6f8fa; font-size: 13px; }
    .v-clean { border-left-color: #2e9e6b; } .v-fixed { border-left-color: #2b84a8; }
    .v-ask { border-left-color: #d99a1c; } .v-not_ours { border-left-color: #b4402f; }
    .issues { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 10px; }
    .issues li { border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
    code { background: #f1f4f7; padding: 0 4px; border-radius: 4px; font-size: 12px; }
    .raw { background: #fafbfc; padding: 10px; border-radius: 8px; }
  `,
})
export class JobDrawer {
  readonly jobNo = model<string | null>(null);
  private readonly dlg = viewChild.required<ElementRef<HTMLDialogElement>>('dlg');
  protected readonly job = httpResource<JobDetail>(() => (this.jobNo() ? `/api/jobs/${this.jobNo()}/` : undefined));

  constructor() {
    effect(() => {
      const el = this.dlg().nativeElement;
      if (this.jobNo() && !el.open) el.showModal();
      if (!this.jobNo() && el.open) el.close();
    });
  }

  protected rawEntries(j: JobDetail): [string, string][] {
    return Object.entries(j.raw);
  }
}
