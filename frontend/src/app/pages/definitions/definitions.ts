import { Component } from '@angular/core';
import { CellDef, Col, DataTable } from '../../shared/data-table';

@Component({
  selector: 'app-definitions',
  imports: [DataTable, CellDef],
  template: `
    <div class="page">
      <div class="page-head"><div><h1>Definitions</h1><p class="muted">Exactly how every number on the dashboard is calculated.</p></div></div>
      <div class="card tight">
        <app-data-table [rows]="rows" [columns]="cols" label="Metric definitions" [searchText]="text" searchLabel="Find a metric" searchPlaceholder="e.g. overdue, GP %…">
          <ng-template cell="metric" let-r><strong>{{ r.metric }}</strong></ng-template>
        </app-data-table>
      </div>
    </div>
  `,
  styles: `:host ::ng-deep .mat-mdc-cell { padding-top: 10px; padding-bottom: 10px; }`,
})
export class DefinitionsPage {
  protected readonly cols: Col<{ metric: string; definition: string }>[] = [
    { key: 'metric', label: 'Metric', cls: 'nowrap', sort: (r) => r.metric },
    { key: 'definition', label: 'Definition', value: (r) => r.definition },
  ];
  protected readonly text = (r: { metric: string; definition: string }) => `${r.metric} ${r.definition}`;
  protected readonly defs: [string, string][] = [
    ['Revenue', 'Sum of revenue in INR for all jobs that are not cancelled. USD and AED are converted at the monthly average USD/INR rate for the booking month (AED via the fixed 3.6725 peg). Includes jobs not yet invoiced; the card shows how much of it is uninvoiced.'],
    ['Gross profit (GP)', 'Revenue minus cost, same jobs, INR.'],
    ['GP %', 'Total GP divided by total revenue (weighted). Not an average of individual job margins, which would let small jobs distort it.'],
    ['Jobs', 'Count of unique, non-cancelled jobs. Duplicate rows are removed first. Cancelled jobs are shown separately.'],
    ['Avg days, invoice → payment', 'Mean of (payment date − invoice date) over invoices that have been paid. Unpaid invoices are not in this average, so open and overdue amounts are always shown next to it.'],
    ['Open invoices', 'Invoiced but no payment date.'],
    ['Unpaid > 60 days', 'Open invoices whose invoice date is more than 60 days before the data date.'],
    ['Data date (as of)', 'The latest invoice or payment date in the file (15 Dec 2026). Ages are measured from it, not from today, so payments made after the extract are not counted as overdue.'],
    ['Month', 'The month the job was booked. Every job has a booking date; many have no invoice date yet.'],
    ['Delivered, not invoiced', 'Status Delivered and no invoice date: unbilled revenue.'],
    ['Negative margin', 'Cost above revenue, after 10x entry errors are corrected.'],
    ['Compared with previous month', 'Shown when one month is selected: same filters, the month before.'],
    ['Exceptions and the month filter', 'Exceptions ignore the month filter on purpose: they are the open to-do list as of the data date.'],
  ];
  protected readonly rows = this.defs.map(([metric, definition]) => ({ metric, definition }));
}
