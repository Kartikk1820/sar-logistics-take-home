import { Component, computed, input, linkedSignal, output, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { toCsvUrl } from '../../core/format';
import { DayPipe, InrPipe, IntPipe } from '../../core/format.pipes';
import { ExceptionRow, ExceptionsResponse, Filters } from '../../core/models';
import { CellDef, Col, DataTable } from '../../shared/data-table';

@Component({
  selector: 'app-exceptions-panel',
  imports: [InrPipe, IntPipe, DayPipe, DataTable, CellDef],
  template: `
    <div class="card tight">
      @if (data(); as d) {
        <div class="tabs" role="tablist" aria-label="Exception types">
          @for (c of d.categories; track c.key) {
            <button role="tab" [id]="'tab-' + c.key" [attr.aria-selected]="c.key === selectedKey()"
                    [attr.aria-controls]="'panel-' + c.key" [class.watch]="c.watch" (click)="selectedKey.set(c.key)">
              {{ c.title }}
              <span class="pill" [class.bad]="c.tone === 'bad'" [class.warn]="c.tone === 'warn'" [class.neutral]="c.watch">{{ c.count }}</span>
            </button>
          }
        </div>
        @if (selected(); as c) {
          <div class="panel" role="tabpanel" [id]="'panel-' + c.key" [attr.aria-labelledby]="'tab-' + c.key">
            <div class="row head">
              <p class="small muted desc">{{ c.description }}
                @if (d.month_ignored) { <strong>Month filter not applied:</strong> this is the open to-do list as of {{ d.as_of | day }}. }
              </p>
              <span class="spacer"></span>
              <span class="small"><strong class="num">{{ c.count | int }}</strong> jobs · <strong class="num">{{ c.amount | inr }}</strong>
                {{ c.key === 'negative_margin' ? 'GP lost' : c.key === 'stale' ? 'revenue' : 'at stake' }}</span>
              <a class="btn sm" [href]="csvUrl()" download>Download CSV</a>
            </div>
            @if (c.rows.length) {
              <app-data-table [rows]="c.rows" [columns]="columns()" [label]="c.title" [clickable]="true"
                [searchText]="searchText" [searchLabel]="'Search these ' + c.count + ' jobs'"
                searchPlaceholder="Job, customer, branch, salesperson, route…" [pageSize]="25"
                (rowClick)="openJob.emit($event.job_no)">
                <ng-template cell="job_no" let-r><strong>{{ r.job_no }}</strong><div class="small muted">{{ r.booking_date | day: false }}</div></ng-template>
                <ng-template cell="branch" let-r>{{ r.branch }}<div class="small muted">{{ r.salesperson }}</div></ng-template>
                <ng-template cell="route" let-r>{{ r.route }}<div class="small muted">{{ r.mode }} {{ r.direction }}</div></ng-template>
                <ng-template cell="amount" let-r>{{ r.amount | inr: 'full' }}</ng-template>
                <ng-template cell="action" let-r><span class="pill" [class.bad]="r.action.startsWith('Escalate')">{{ r.action }}</span></ng-template>
              </app-data-table>
              <p class="small muted note">The CSV always holds all {{ c.count | int }} jobs, whatever the search box says.</p>
            } @else {
              <div class="state">Nothing here for these filters.</div>
            }
          </div>
        }
      } @else if (res.error()) {
        <div class="state">Could not load exceptions.</div>
      } @else {
        <div class="skeleton" style="margin:16px"></div>
      }
    </div>
  `,
  styles: `
    .panel { padding: 12px 14px; }
    .head { margin-bottom: 10px; }
    .desc { max-width: 640px; }
    .tabs button.watch { color: #7b8794; }
    .note { margin: 6px 0 0; }
  `,
})
export class ExceptionsPanel {
  readonly filters = input.required<Filters>();
  readonly openJob = output<string>();

  protected readonly res = httpResource<ExceptionsResponse>(() => ({ url: '/api/exceptions/', params: { ...this.filters() } as Record<string, string> }));
  protected readonly data = linkedSignal<ExceptionsResponse | undefined, ExceptionsResponse | undefined>({
    source: () => (this.res.hasValue() ? this.res.value() : undefined),
    computation: (next, prev) => next ?? prev?.value,
  });
  protected readonly selectedKey = signal('overdue');
  // No default sort: rows arrive from the API ordered by money at stake until a header is clicked.
  protected readonly selected = computed(() => this.data()?.categories.find((c) => c.key === this.selectedKey()));
  protected readonly searchText = (r: ExceptionRow) =>
    [r.job_no, r.customer, r.branch, r.salesperson, r.route, r.status, r.detail, r.action].join(' ');
  protected readonly columns = computed<Col<ExceptionRow>[]>(() => [
    { key: 'job_no', label: 'Job', cls: 'nowrap', sort: (r) => r.job_no },
    { key: 'customer', label: 'Customer', sort: (r) => r.customer, value: (r) => r.customer },
    { key: 'branch', label: 'Branch · Salesperson', sort: (r) => `${r.branch} ${r.salesperson}` },
    { key: 'route', label: 'Route', cls: 'nowrap', sort: (r) => r.route },
    { key: 'status', label: 'Status', sort: (r) => r.status, value: (r) => r.status },
    { key: 'amount', label: this.selectedKey() === 'negative_margin' ? 'GP' : 'Amount', align: 'right', cls: 'num nowrap', sort: (r) => r.amount },
    { key: 'detail', label: 'Detail', cls: 'small', sort: (r) => r.detail, value: (r) => r.detail },
    { key: 'action', label: 'Next step', sort: (r) => r.action },
  ]);
  protected readonly csvUrl = computed(() => {
    const { month: _ignored, ...rest } = this.filters();
    return toCsvUrl(`/api/exceptions/${this.selectedKey()}.csv`, rest);
  });
}
