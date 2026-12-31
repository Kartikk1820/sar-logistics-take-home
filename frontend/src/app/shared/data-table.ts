import { NgTemplateOutlet } from '@angular/common';
import { Component, Directive, TemplateRef, computed, contentChildren, effect, inject, input, output, viewChild } from '@angular/core';
import { MatPaginator, MatPaginatorModule } from '@angular/material/paginator';
import { MatSort, MatSortModule } from '@angular/material/sort';
import { MatTableDataSource, MatTableModule } from '@angular/material/table';

/** One column. `sort` makes the header clickable; `value` is the plain-text cell (or give a `cell` template). */
export interface Col<T> {
  key: string;
  label: string;
  align?: 'right';
  cls?: string;
  sort?: (row: T) => string | number | null | undefined;
  value?: (row: T) => string | number | null | undefined;
  /** Shown on hover over the header, for columns whose definition is not obvious. */
  tip?: string;
}

/** `<ng-template cell="key" let-row>…</ng-template>` customises how one column renders. */
@Directive({ selector: 'ng-template[cell]' })
export class CellDef {
  readonly key = input.required<string>({ alias: 'cell' });
  readonly tpl = inject(TemplateRef);
}

/**
 * The one table used everywhere in the app: an Angular Material table with
 * click-to-sort headers, optional search and optional paging.
 */
@Component({
  selector: 'app-data-table',
  imports: [MatTableModule, MatSortModule, MatPaginatorModule, NgTemplateOutlet],
  template: `
    @if (searchText()) {
      <div class="search">
        <label class="small muted" [for]="id">{{ searchLabel() }}</label>
        <input [id]="id" type="search" [placeholder]="searchPlaceholder()" [value]="query" (input)="setQuery($any($event.target).value)" />
        @if (query) { <span class="small muted">{{ ds.filteredData.length }} match</span> }
      </div>
    }
    <div class="table-wrap">
      <table mat-table [dataSource]="ds" matSort [matSortActive]="sortActive()" [matSortDirection]="sortDir()" [attr.aria-label]="label()">
        @for (c of columns(); track c.key) {
          <ng-container [matColumnDef]="c.key">
            <th mat-header-cell *matHeaderCellDef mat-sort-header [disabled]="!c.sort" [class.right]="c.align === 'right'"
                [class.has-tip]="!!c.tip" [attr.title]="c.tip ?? null"
                [arrowPosition]="c.align === 'right' ? 'before' : 'after'">{{ c.label }}</th>
            <td mat-cell *matCellDef="let r" [class.right]="c.align === 'right'" [class]="c.cls ?? ''">
              @if (tpl(c.key); as t) { <ng-container [ngTemplateOutlet]="t" [ngTemplateOutletContext]="{ $implicit: r }" /> }
              @else { {{ c.value ? c.value(r) : '' }} }
            </td>
          </ng-container>
        }
        <tr mat-header-row *matHeaderRowDef="keys()"></tr>
        <tr mat-row *matRowDef="let r; columns: keys()" [class]="rowCls(r)" [attr.tabindex]="clickable() ? 0 : null"
            (click)="rowClick.emit(r)" (keydown.enter)="rowClick.emit(r)"></tr>
        <tr class="mat-row"><td class="mat-cell state" [attr.colspan]="keys().length" *matNoDataRow>{{ query ? 'Nothing matches "' + query + '".' : emptyText() }}</td></tr>
      </table>
    </div>
    @if (pageSize() > 0) {
      <mat-paginator [pageSize]="pageSize()" [pageSizeOptions]="[10, 25, 50, 100]" showFirstLastButtons [hidePageSize]="rows().length <= pageSize()" aria-label="Table pages" />
    }
  `,
  styles: `
    .search { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 8px; }
    .search input { min-width: 280px; }
  `,
})
export class DataTable<T extends object> {
  private static next = 0;
  protected readonly id = `dt-search-${DataTable.next++}`;

  readonly rows = input.required<T[]>();
  readonly columns = input.required<Col<T>[]>();
  readonly label = input.required<string>();
  /** Provide to show a search box; returns the text a row can be found by. */
  readonly searchText = input<((r: T) => string) | null>(null);
  readonly searchLabel = input('Search');
  readonly searchPlaceholder = input('Type to filter…');
  readonly pageSize = input(0);
  readonly sortActive = input('');
  readonly sortDir = input<'asc' | 'desc'>('desc');
  readonly clickable = input(false);
  readonly rowClass = input<((r: T) => string) | null>(null);
  readonly emptyText = input('Nothing here.');
  readonly rowClick = output<T>();

  protected readonly cells = contentChildren(CellDef);
  protected readonly keys = computed(() => this.columns().map((c) => c.key));
  protected readonly ds = new MatTableDataSource<T>([]);
  private readonly sort = viewChild(MatSort);
  private readonly paginator = viewChild(MatPaginator);
  protected query = '';

  constructor() {
    this.ds.filterPredicate = (r, f) => (this.searchText()?.(r) ?? '').toLowerCase().includes(f);
    this.ds.sortingDataAccessor = (r, key) => this.columns().find((c) => c.key === key)?.sort?.(r) ?? '';
    effect(() => { this.ds.data = this.rows(); });
    effect(() => { this.ds.sort = this.sort() ?? null; this.ds.paginator = this.paginator() ?? null; });
  }

  protected tpl(key: string) { return this.cells().find((c) => c.key() === key)?.tpl; }
  protected rowCls(r: T) { return `${this.clickable() ? 'clickable ' : ''}${this.rowClass()?.(r) ?? ''}`; }
  protected setQuery(v: string) { this.query = v; this.ds.filter = v.trim().toLowerCase(); }
}
